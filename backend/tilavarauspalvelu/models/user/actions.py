import dataclasses
import operator
from functools import reduce

from auditlog.context import disable_auditlog
from auditlog.models import LogEntry
from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.contrib.admin.models import LogEntry as AdminLogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.db.models.functions import Upper
from helusers.models import OIDCBackChannelLogoutEvent
from lookup_property import L

from tilavarauspalvelu.constants import (
    ANONYMIZED,
    ANONYMIZED_FIRST_NAME,
    ANONYMIZED_LAST_NAME,
    ANONYMIZED_USER_USERNAME,
    SENSITIVE_APPLICATION,
    SENSITIVE_RESERVATION,
)
from tilavarauspalvelu.enums import (
    ApplicationStatusChoice,
    OrderStatus,
    ReservationStateChoice,
    ReservationTypeChoice,
    UserRoleChoice,
)
from tilavarauspalvelu.exceptions import AnonymizedUserError
from tilavarauspalvelu.models import (
    Application,
    ApplicationSection,
    GeneralRole,
    PaymentOrder,
    PersonalInfoViewLog,
    Reservation,
    ReservationSeries,
    ReservationStatistic,
    Unit,
    UnitRole,
    User,
)
from tilavarauspalvelu.services.personal_data import ANONYMIZED_MODELS
from tilavarauspalvelu.typing import UserAnonymizationInfo
from utils.date_utils import local_date, local_datetime

__all__ = [
    "UserActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class UserActions:
    user: User

    def anonymize(self) -> None:
        """Remove the personal data of the user. See `.agents/docs/backend-gdpr.md`."""
        if self.user.username == ANONYMIZED_USER_USERNAME:
            msg = "The shared anonymized user cannot be anonymized."
            raise AnonymizedUserError(msg)

        with transaction.atomic():
            anonymized_user = User.objects.get_anonymized_user()

            self.anonymize_user_audit_logs(anonymized_user=anonymized_user)
            self.log_anonymization()
            self.anonymize_user_applications()
            self.anonymize_user_reservations()
            self.anonymize_user_payment_orders()
            self.anonymize_user_personal_info_view_logs()
            self.move_user_rows_to_anonymized_user(anonymized_user=anonymized_user)
            self.anonymize_user_statistics()
            self.delete_user()

    def anonymize_user_audit_logs(self, *, anonymized_user: User) -> None:
        reservations = Reservation.objects.filter(user=self.user)
        anonymized_reservations = reservations.exclude(type__in=ReservationTypeChoice.should_not_anonymize)
        staff_reservations = reservations.filter(type__in=ReservationTypeChoice.should_not_anonymize)
        reservation_series = ReservationSeries.objects.filter(user=self.user)
        anonymized_reservation_series = reservation_series.filter(
            pk__in=anonymized_reservations.values("reservation_series"),
        )
        staff_reservation_series = reservation_series.exclude(pk__in=anonymized_reservation_series)
        applications = Application.objects.filter(user=self.user)
        application_sections = ApplicationSection.objects.filter(application__user=self.user)
        payment_orders = PaymentOrder.objects.filter(reservation__user=self.user)

        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(anonymized_reservations),
            personal_fields=ANONYMIZED_MODELS[Reservation].personal_fields,
        )
        # Staff and blocked reservations keep their content, so only the link to the user is removed from their logs.
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(staff_reservations),
            personal_fields=frozenset({"user"}),
        )
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(anonymized_reservation_series),
            personal_fields=ANONYMIZED_MODELS[ReservationSeries].personal_fields,
        )
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(staff_reservation_series),
            personal_fields=frozenset({"user"}),
        )
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(applications),
            personal_fields=ANONYMIZED_MODELS[Application].personal_fields,
        )
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(application_sections),
            personal_fields=ANONYMIZED_MODELS[ApplicationSection].personal_fields,
        )
        _remove_personal_data_from_log_entries(
            log_entries=LogEntry.objects.get_for_objects(payment_orders),
            personal_fields=ANONYMIZED_MODELS[PaymentOrder].personal_fields,
        )

        # A role can be deleted already, and the resilient logger deletes sent log rows, such as creation rows.
        # So find the roles both from the current rows and from the creation logs.
        unit_role_log_entries = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(UnitRole))
        unit_role_creation_log_entries = unit_role_log_entries.filter(changes__user__contains=[str(self.user.pk)])
        unit_role_pks = {
            *UnitRole.objects.filter(user=self.user).values_list("pk", flat=True),
            *unit_role_creation_log_entries.values_list("object_id", flat=True),
        }
        _remove_personal_data_from_log_entries(
            log_entries=unit_role_log_entries.filter(object_id__in=unit_role_pks),
            personal_fields=frozenset({"user"}),
        )

        general_role_log_entries = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(GeneralRole))
        general_role_creation_log_entries = general_role_log_entries.filter(
            changes__user__contains=[str(self.user.pk)],
        )
        general_role_pks = {
            *GeneralRole.objects.filter(user=self.user).values_list("pk", flat=True),
            *general_role_creation_log_entries.values_list("object_id", flat=True),
        }
        _remove_personal_data_from_log_entries(
            log_entries=general_role_log_entries.filter(object_id__in=general_role_pks),
            personal_fields=frozenset({"user"}),
        )

        # The roles of other users keep their content. Only the link to this user as the assigner is removed.
        _remove_assigner_from_log_entries(
            log_entries=unit_role_log_entries.filter(changes__assigner__contains=[str(self.user.pk)]),
        )
        _remove_assigner_from_log_entries(
            log_entries=general_role_log_entries.filter(changes__assigner__contains=[str(self.user.pk)]),
        )

        LogEntry.objects.filter(actor=self.user).update(
            actor=anonymized_user,
            actor_email="",
            remote_addr=None,
            remote_port=None,
        )

        _remove_personal_data_from_admin_log_entries(model=User, object_pks={self.user.pk})
        _remove_personal_data_from_admin_log_entries(
            model=Reservation,
            object_pks=set(anonymized_reservations.values_list("pk", flat=True)),
        )
        _remove_personal_data_from_admin_log_entries(
            model=ReservationSeries,
            object_pks=set(anonymized_reservation_series.values_list("pk", flat=True)),
        )
        _remove_personal_data_from_admin_log_entries(
            model=Application,
            object_pks=set(applications.values_list("pk", flat=True)),
        )
        _remove_personal_data_from_admin_log_entries(model=UnitRole, object_pks=unit_role_pks)
        _remove_personal_data_from_admin_log_entries(model=GeneralRole, object_pks=general_role_pks)
        AdminLogEntry.objects.filter(user=self.user).update(user=anonymized_user)

    def log_anonymization(self) -> None:
        """Write an audit log entry for each changed or deleted object. The entries name the fields, not the values."""
        reservations = Reservation.objects.filter(user=self.user)
        anonymized_reservations = reservations.exclude(type__in=ReservationTypeChoice.should_not_anonymize)
        staff_reservations = reservations.filter(type__in=ReservationTypeChoice.should_not_anonymize)
        reservation_series = ReservationSeries.objects.filter(user=self.user)
        anonymized_reservation_series = reservation_series.filter(
            pk__in=anonymized_reservations.values("reservation_series"),
        )
        staff_reservation_series = reservation_series.exclude(pk__in=anonymized_reservation_series)
        applications = Application.objects.filter(user=self.user)
        application_sections = ApplicationSection.objects.filter(application__user=self.user)
        payment_orders = PaymentOrder.objects.filter(reservation__user=self.user)
        unit_roles = UnitRole.objects.filter(user=self.user)
        general_roles = GeneralRole.objects.filter(user=self.user)

        log_entries = [
            *_build_anonymization_log_entries(
                queryset=anonymized_reservations,
                action=LogEntry.Action.UPDATE,
                fields=ANONYMIZED_MODELS[Reservation].personal_fields,
            ),
            *_build_anonymization_log_entries(
                queryset=staff_reservations,
                action=LogEntry.Action.UPDATE,
                fields=frozenset({"user"}),
            ),
            *_build_anonymization_log_entries(
                queryset=anonymized_reservation_series,
                action=LogEntry.Action.UPDATE,
                fields=ANONYMIZED_MODELS[ReservationSeries].personal_fields,
            ),
            *_build_anonymization_log_entries(
                queryset=staff_reservation_series,
                action=LogEntry.Action.UPDATE,
                fields=frozenset({"user"}),
            ),
            *_build_anonymization_log_entries(
                queryset=applications,
                action=LogEntry.Action.UPDATE,
                fields=ANONYMIZED_MODELS[Application].personal_fields,
            ),
            *_build_anonymization_log_entries(
                queryset=application_sections,
                action=LogEntry.Action.UPDATE,
                fields=ANONYMIZED_MODELS[ApplicationSection].personal_fields,
            ),
            *_build_anonymization_log_entries(
                queryset=payment_orders,
                action=LogEntry.Action.UPDATE,
                fields=ANONYMIZED_MODELS[PaymentOrder].personal_fields,
            ),
            *_build_anonymization_log_entries(
                queryset=unit_roles,
                action=LogEntry.Action.DELETE,
                fields=frozenset(),
            ),
            *_build_anonymization_log_entries(
                queryset=general_roles,
                action=LogEntry.Action.DELETE,
                fields=frozenset(),
            ),
        ]

        LogEntry.objects.bulk_create(log_entries, batch_size=1000)

    def anonymize_user_applications(self) -> None:
        applications = Application.objects.filter(user=self.user)
        application_sections = ApplicationSection.objects.filter(application__user=self.user)

        application_sections.update(
            name=SENSITIVE_APPLICATION,
            multiple_reservations_per_day_wish=SENSITIVE_APPLICATION,
            sport_other=models.Case(
                models.When(sport_other="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
            league_level=models.Case(
                models.When(league_level="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
        )

        applications.update(
            updated_at=local_datetime(),
            additional_information=SENSITIVE_APPLICATION,
            working_memo=SENSITIVE_APPLICATION,
            contact_person_first_name=ANONYMIZED_FIRST_NAME,
            contact_person_last_name=ANONYMIZED_LAST_NAME,
            contact_person_email=None,
            contact_person_phone_number="",
            billing_street_address=ANONYMIZED,
            billing_post_code="99999",
            billing_city=ANONYMIZED,
            organisation_name=ANONYMIZED,
            organisation_email=None,
            # Keep an empty identifier empty. Reports use it to tell unregistered associations apart.
            organisation_identifier=models.Case(
                models.When(organisation_identifier="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
            organisation_core_business=SENSITIVE_APPLICATION,
            organisation_street_address=ANONYMIZED,
            organisation_post_code="99999",
            organisation_city=ANONYMIZED,
        )

    def anonymize_user_reservations(self) -> None:
        reservations = Reservation.objects.filter(user=self.user).exclude(
            type__in=ReservationTypeChoice.should_not_anonymize,
        )
        reservation_series = ReservationSeries.objects.filter(pk__in=reservations.values("reservation_series"))

        reservations.update(
            name=ANONYMIZED,
            description=ANONYMIZED,
            reservee_first_name=ANONYMIZED_FIRST_NAME,
            reservee_last_name=ANONYMIZED_LAST_NAME,
            reservee_email=None,
            reservee_phone="",
            reservee_address_zip="99999",
            reservee_organisation_name=ANONYMIZED,
            # Keep an empty identifier empty. Statistics use it to tell unregistered associations apart.
            reservee_identifier=models.Case(
                models.When(reservee_identifier="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
            working_memo="",
            free_of_charge_reason=SENSITIVE_RESERVATION,
            cancel_details=SENSITIVE_RESERVATION,
            handling_details=SENSITIVE_RESERVATION,
        )

        reservation_series.update(
            name=ANONYMIZED,
            description=ANONYMIZED,
        )

    def anonymize_user_payment_orders(self) -> None:
        PaymentOrder.objects.filter(reservation__user=self.user).update(
            reservation_user_uuid=None,
            checkout_url="",
            receipt_url="",
        )

    def anonymize_user_personal_info_view_logs(self) -> None:
        PersonalInfoViewLog.objects.filter(viewer_user=self.user).update(
            viewer_username=ANONYMIZED,
            viewer_user_email="",
            viewer_user_full_name=ANONYMIZED,
        )

    def move_user_rows_to_anonymized_user(self, *, anonymized_user: User) -> None:
        Reservation.objects.filter(user=self.user).update(user=anonymized_user)
        ReservationSeries.objects.filter(user=self.user).update(user=anonymized_user)
        Application.objects.filter(user=self.user).update(user=anonymized_user)

    def anonymize_user_statistics(self) -> None:
        statistics = ReservationStatistic.objects.filter(reservee_uuid=str(self.user.tvp_uuid))
        reservation_pks = list(statistics.exclude(reservation=None).values_list("reservation", flat=True))

        # Statistics of deleted reservations are kept too, so they cannot be built again from a reservation.
        # The statistics API filters on `updated_at`, so its clients find the anonymized rows.
        statistics.update(
            updated_at=local_datetime(),
            reservee_uuid="",
            reservee_language="",
            reservee_address_zip="",
            reservee_id=models.Case(
                models.When(reservee_id="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
            reservee_organisation_name=models.Case(
                models.When(reservee_organisation_name="", then=models.Value("")),
                default=models.Value(ANONYMIZED),
            ),
        )

        Reservation.objects.filter(pk__in=reservation_pks).upsert_statistics()

    def delete_user(self) -> None:
        OIDCBackChannelLogoutEvent.objects.filter(sub=str(self.user.uuid)).delete()

        # `log_anonymization` already logged the role deletions without personal data.
        with disable_auditlog():
            self.user.delete()

    def can_anonymize(self) -> UserAnonymizationInfo:
        month_ago = local_datetime() - relativedelta(months=1)

        has_open_reservations = (
            self.user.reservations
            .filter(ends_at__gte=month_ago)
            .exclude(state__in=ReservationStateChoice.doesnt_block_anonymization)
            .exists()
        )

        has_open_applications = (  #
            self.user.applications.filter(L(status__in=ApplicationStatusChoice.blocks_anonymization)).exists()
        )

        has_open_payments = self.user.reservations.filter(
            payment_order__isnull=False,
            payment_order__remote_id__isnull=False,
            payment_order__status=OrderStatus.DRAFT,
        ).exists()

        return UserAnonymizationInfo(
            has_open_reservations=has_open_reservations,
            has_open_applications=has_open_applications,
            has_open_payments=has_open_payments,
        )

    @property
    def is_ad_user(self) -> bool:
        id_token = self.user.id_token
        return id_token is not None and id_token.is_ad_login

    @property
    def is_profile_user(self) -> bool:
        id_token = self.user.id_token
        return id_token is not None and id_token.is_profile_login

    @property
    def user_age(self) -> int | None:
        birthday = self.user.date_of_birth
        if birthday is None:
            return None
        return relativedelta(local_date(), birthday).years

    @property
    def is_of_age(self) -> bool:
        user_age = self.user_age
        if user_age is None:
            return False
        return user_age >= settings.USER_IS_ADULT_AT_AGE

    @property
    def is_internal_user(self) -> bool:
        return self.user.email.endswith("@edu.hel.fi") or self.user.email.endswith("@hel.fi")

    def get_ad_group_roles(self) -> dict[UserRoleChoice, set[int]]:
        """
        Parse information from user's AD groups for creating unit roles.

        AD groups that give role should be of format `<prefix>__varaamo__<roles>__<tprek_id>` where:
         - '<prefix>': can be anything (usually identifies the unit)
         - '<roles>': roles matching `UserRoleChoice` the user should have (separated by "__")
         - '<tprek_id>': `Unit.tprek_id` for the unit the role is for.
        """
        identifier = "__VARAAMO__"
        ad_group_names: set[str] = set(
            self.user.ad_groups
            .filter(name__icontains=identifier)
            .annotate(upper_name=Upper("name"))
            .values_list("upper_name", flat=True)
        )

        if self.user.is_superuser and settings.FAKE_SUPERUSER_AD_GROUPS:
            ad_group_names.update(name.upper() for name in settings.FAKE_SUPERUSER_AD_GROUPS)

        units_by_role: dict[UserRoleChoice, set[int]] = {}

        for ad_group_name in ad_group_names:
            parts = ad_group_name.split(identifier, maxsplit=1)
            if len(parts) != 2:  # noqa: PLR2004
                continue

            info_parts = parts[1].split("__")
            if len(info_parts) < 2:  # noqa: PLR2004
                continue

            tprek_id = info_parts[-1]
            unit = Unit.objects.filter(tprek_id=tprek_id).first()
            if unit is None:
                continue

            if not unit.allow_permissions_from_ad_groups:
                continue

            for role in info_parts[:-1]:
                if role not in UserRoleChoice.allowed_roles_for_ad_permissions():
                    continue

                user_role = UserRoleChoice(role)
                units_by_role.setdefault(user_role, set()).add(unit.id)

        return units_by_role

    def update_unit_roles_from_ad_groups(self) -> None:
        current_ad_roles = self.get_ad_group_roles()
        # Assume here that we have one UnitRole per AD group role.
        # This assertion is backed up by a unique constraint on UnitRole.
        existing_ad_roles = {
            UserRoleChoice(role.role): role  #
            for role in self.user.unit_roles.filter(is_from_ad_group=True).prefetch_related("units")
        }

        UnitRoleUnit = UnitRole.units.through  # noqa: N806

        roles_to_add: list[UnitRole] = []
        role_units_to_add: list[models.Model] = []
        role_unit_remove_conditions: list[models.Q] = []

        for user_role, current_unit_ids in current_ad_roles.items():
            # Pop role from existing roles to indicate that it shouldn't be removed.
            role = existing_ad_roles.pop(user_role, None)

            # If current role is not defined in existing roles, add a new role.
            if role is None:
                new_role = UnitRole(user=self.user, role=user_role, is_from_ad_group=True)
                roles_to_add.append(new_role)
                role_units_to_add.extend(  #
                    UnitRoleUnit(unitrole=new_role, unit_id=unit_id) for unit_id in current_unit_ids
                )
                continue

            existing_unit_ids: set[int] = {unit.id for unit in role.units.all()}

            # If current role has been added to new units, add them to the role.
            new_unit_ids = current_unit_ids - existing_unit_ids
            if new_unit_ids:
                role_units_to_add.extend(  #
                    UnitRoleUnit(unitrole=role, unit_id=unit_id) for unit_id in new_unit_ids
                )

            # If current role no longer includes some units, remove those units from the role.
            old_unit_ids = existing_unit_ids - current_unit_ids
            if old_unit_ids:
                condition = models.Q(unit_id__in=list(old_unit_ids), unitrole_id=role.id)
                role_unit_remove_conditions.append(condition)

        if role_unit_remove_conditions:
            remove_condition = reduce(operator.or_, role_unit_remove_conditions, models.Q())
            UnitRoleUnit.objects.filter(remove_condition).delete()

        if existing_ad_roles:
            remove_ids = [role.id for role in existing_ad_roles.values()]
            UnitRole.objects.filter(id__in=remove_ids).delete()

        if roles_to_add:
            UnitRole.objects.bulk_create(roles_to_add)

        if role_units_to_add:
            UnitRoleUnit.objects.bulk_create(role_units_to_add)


# Internals


def _remove_personal_data_from_log_entries(
    *,
    log_entries: models.QuerySet[LogEntry],
    personal_fields: frozenset[str],
) -> None:
    entries_to_update: list[LogEntry] = []

    for log_entry in log_entries:
        if isinstance(log_entry.changes, dict):
            log_entry.changes = {
                field_name: change
                for field_name, change in log_entry.changes.items()
                if field_name not in personal_fields
            }

        log_entry.object_repr = ANONYMIZED
        log_entry.changes_text = ""
        log_entry.serialized_data = None
        entries_to_update.append(log_entry)

    LogEntry.objects.bulk_update(
        entries_to_update,
        fields=["changes", "object_repr", "changes_text", "serialized_data"],
        batch_size=1000,
    )


def _remove_personal_data_from_admin_log_entries(*, model: type[models.Model], object_pks: set[int]) -> None:
    content_type = ContentType.objects.get_for_model(model)
    object_ids = [str(pk) for pk in object_pks]

    AdminLogEntry.objects.filter(content_type=content_type, object_id__in=object_ids).update(
        object_repr=ANONYMIZED,
        change_message="",
    )


def _remove_assigner_from_log_entries(*, log_entries: models.QuerySet[LogEntry]) -> None:
    entries_to_update: list[LogEntry] = []

    for log_entry in log_entries:
        if isinstance(log_entry.changes, dict):
            log_entry.changes.pop("assigner", None)
            entries_to_update.append(log_entry)

    LogEntry.objects.bulk_update(entries_to_update, fields=["changes"], batch_size=1000)


def _build_anonymization_log_entries(
    *,
    queryset: models.QuerySet,
    action: int,
    fields: frozenset[str],
) -> list[LogEntry]:
    content_type = ContentType.objects.get_for_model(queryset.model)

    return [
        LogEntry(
            content_type=content_type,
            object_pk=str(pk),
            object_id=pk,
            object_repr=ANONYMIZED,
            action=action,
            additional_data={"reason": "gdpr_anonymization", "anonymized_fields": sorted(fields)},
        )
        for pk in queryset.values_list("pk", flat=True)
    ]
