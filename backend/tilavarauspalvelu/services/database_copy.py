import dataclasses
import secrets

from auditlog.context import disable_auditlog
from auditlog.models import LogEntry
from django.contrib.admin.models import LogEntry as AdminLogEntry
from django.contrib.auth.hashers import make_password
from django.db import models, transaction
from django.db.models.functions import MD5, Cast, Concat, TruncYear
from social_django.models import UserSocialAuth

from tilavarauspalvelu.constants import (
    ANONYMIZED,
    ANONYMIZED_FIRST_NAME,
    ANONYMIZED_LAST_NAME,
    ANONYMIZED_USER_USERNAME,
    SENSITIVE_APPLICATION,
    SENSITIVE_RESERVATION,
)
from tilavarauspalvelu.models import (
    Application,
    ApplicationSection,
    GeneralRole,
    PaymentOrder,
    PersonalInfoViewLog,
    ProfileUser,
    Reservation,
    ReservationSeries,
    ReservationStatistic,
    UnitRole,
    User,
)
from tilavarauspalvelu.services.personal_data import SHORT_LIVED_MODELS

__all__ = [
    "COPY_FIRST_NAME",
    "COPY_USERNAME_PREFIX",
    "EMPTIED_MODELS",
    "KEPT_USER_MODELS",
    "KEPT_USER_RELATION_MODELS",
    "CopyFields",
    "scrub_database_copy",
]


# Not the names of `UserActions.anonymize`, because `reanonymize_users` and the inactivity rules look for those.
COPY_USERNAME_PREFIX = "copy-user-"
COPY_FIRST_NAME = "User"


EMPTIED_MODELS: frozenset[type[models.Model]] = frozenset({
    AdminLogEntry,
    LogEntry,
    PersonalInfoViewLog,
    UserSocialAuth,
    *SHORT_LIVED_MODELS,
})
"""Models whose rows are all deleted from the copy."""


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class CopyFields:
    scrubbed_fields: frozenset[str]
    """Fields that `scrub_database_copy` replaces or clears."""

    kept_fields: frozenset[str]
    """Fields that the copy keeps as they are, including the relations to users."""


# The copy keeps the users and their roles, so that the data keeps the shape of production.
# The rows of one person stay linked through their user, so the copy is pseudonymous, not anonymous.
KEPT_USER_MODELS: dict[type[models.Model], CopyFields] = {
    User: CopyFields(
        scrubbed_fields=frozenset({
            "date_of_birth",
            "department_name",
            "email",
            "first_name",
            "last_name",
            "password",
            "profile_id",
            "tvp_uuid",
            "username",
            # Kept for staff users, so that they can log in to the copy with their roles.
            "uuid",
        }),
        kept_fields=frozenset({
            "date_joined",
            "id",
            "is_active",
            "is_staff",
            "is_superuser",
            "last_api_use",
            "last_login",
            "preferred_language",
            "reservation_notification",
            "sent_email_about_anonymization",
            "sent_email_about_deactivating_permissions",
        }),
    ),
    UnitRole: CopyFields(
        scrubbed_fields=frozenset(),
        kept_fields=frozenset({
            "assigner",
            "created_at",
            "id",
            "is_from_ad_group",
            "is_role_active",
            "role",
            "updated_at",
            "user",
        }),
    ),
    GeneralRole: CopyFields(
        scrubbed_fields=frozenset(),
        kept_fields=frozenset({
            "assigner",
            "created_at",
            "id",
            "is_role_active",
            "role",
            "updated_at",
            "user",
        }),
    ),
}
"""Models that `UserActions.anonymize` deletes with the user, but the copy keeps."""


KEPT_USER_RELATION_MODELS: frozenset[type[models.Model]] = frozenset({
    ProfileUser,
    UnitRole.unit_groups.through,
    UnitRole.units.through,
    User.ad_groups.through,
    User.groups.through,
    User.user_permissions.through,
})
"""Proxy and many-to-many models of the kept user models. They have no fields other than the relations."""


def scrub_database_copy() -> dict[str, int]:
    """
    Remove the personal data from a restored copy of the production database.
    Returns the number of changed or deleted rows for each model.
    See "Anonymized database copy" in `README.md`.
    """
    # The secret makes the new IDs consistent between tables. It is not stored, so the old IDs cannot be computed back.
    secret = secrets.token_hex(32)
    changed_rows: dict[str, int] = {}

    with transaction.atomic(), disable_auditlog():
        for model in sorted(EMPTIED_MODELS, key=lambda model: model._meta.label):
            deleted_count, _ = model._default_manager.all().delete()  # noqa: SLF001
            changed_rows[model._meta.label] = deleted_count

        changed_rows[User._meta.label] = _scrub_users(secret=secret)
        changed_rows[Reservation._meta.label] = _scrub_reservations(secret=secret)
        changed_rows[ReservationSeries._meta.label] = _scrub_reservation_series(secret=secret)
        changed_rows[Application._meta.label] = _scrub_applications()
        changed_rows[ApplicationSection._meta.label] = _scrub_application_sections(secret=secret)
        changed_rows[PaymentOrder._meta.label] = _scrub_payment_orders(secret=secret)
        changed_rows[ReservationStatistic._meta.label] = _scrub_reservation_statistics(secret=secret)

    return changed_rows


# Internals


def _scrub_users(*, secret: str) -> int:
    users = User.objects.exclude(username=ANONYMIZED_USER_USERNAME)

    has_role = models.Q(
        models.Exists(UnitRole.objects.filter(user=models.OuterRef("pk")))
        | models.Exists(GeneralRole.objects.filter(user=models.OuterRef("pk"))),
    )
    staff_users = users.filter(has_role | models.Q(is_staff=True) | models.Q(is_superuser=True))
    customer_users = users.exclude(pk__in=staff_users.values("pk"))
    customer_users.update(uuid=_pseudonymized_uuid(field_name="uuid", secret=secret))

    user_pk = Cast("pk", output_field=models.CharField())

    return users.update(
        username=Concat(models.Value(COPY_USERNAME_PREFIX), user_pk, output_field=models.CharField()),
        first_name=COPY_FIRST_NAME,
        last_name=user_pk,
        email="",
        password=make_password(None),
        department_name=None,
        date_of_birth=TruncYear("date_of_birth"),
        # A profile user has a non-empty profile ID. Statistics and the login read that.
        profile_id=models.Case(
            models.When(profile_id="", then=models.Value("")),
            default=MD5(Concat("profile_id", models.Value(secret))),
        ),
        tvp_uuid=_pseudonymized_uuid(field_name="tvp_uuid", secret=secret),
    )


def _scrub_reservations(*, secret: str) -> int:
    # Every reservation type is scrubbed. Staff write personal data into staff and blocked reservations too.
    return Reservation.objects.update(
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
        ext_uuid=_pseudonymized_uuid(field_name="ext_uuid", secret=secret),
    )


def _scrub_reservation_series(*, secret: str) -> int:
    return ReservationSeries.objects.update(
        name=ANONYMIZED,
        description=ANONYMIZED,
        ext_uuid=_pseudonymized_uuid(field_name="ext_uuid", secret=secret),
    )


def _scrub_applications() -> int:
    return Application.objects.update(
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


def _scrub_application_sections(*, secret: str) -> int:
    return ApplicationSection.objects.update(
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
        ext_uuid=_pseudonymized_uuid(field_name="ext_uuid", secret=secret),
    )


def _scrub_payment_orders(*, secret: str) -> int:
    # The Verkkokauppa IDs and URLs link an order to the customer data in Verkkokauppa.
    return PaymentOrder.objects.update(
        reservation_user_uuid=None,
        remote_id=models.Case(
            models.When(remote_id=None, then=models.Value(None)),
            default=_pseudonymized_uuid(field_name="remote_id", secret=secret),
        ),
        refund_id=models.Case(
            models.When(refund_id=None, then=models.Value(None)),
            default=_pseudonymized_uuid(field_name="refund_id", secret=secret),
        ),
        payment_id=models.Case(
            models.When(payment_id="", then=models.Value("")),
            default=MD5(Concat("payment_id", models.Value(secret))),
        ),
        checkout_url="",
        receipt_url="",
    )


def _scrub_reservation_statistics(*, secret: str) -> int:
    # The new UUIDs match the new `User.tvp_uuid`, `Reservation.ext_uuid` and `ReservationSeries.ext_uuid`.
    return ReservationStatistic.objects.update(
        reservee_uuid=_pseudonymized_uuid_text(field_name="reservee_uuid", secret=secret),
        reservation_uuid=_pseudonymized_uuid_text(field_name="reservation_uuid", secret=secret),
        recurrence_uuid=_pseudonymized_uuid_text(field_name="recurrence_uuid", secret=secret),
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


def _pseudonymized_uuid(*, field_name: str, secret: str) -> Cast:
    """A new UUID that is the same for the same old UUID in every table. The field must not be null."""
    old_uuid_text = Cast(field_name, output_field=models.TextField())
    return Cast(MD5(Concat(old_uuid_text, models.Value(secret))), output_field=models.UUIDField())


def _pseudonymized_uuid_text(*, field_name: str, secret: str) -> models.Case:
    """`_pseudonymized_uuid` for a UUID that is stored as text. An empty value stays empty."""
    new_uuid = Cast(MD5(Concat(field_name, models.Value(secret))), output_field=models.UUIDField())
    return models.Case(
        models.When(models.Q((field_name, "")), then=models.Value("")),
        default=Cast(new_uuid, output_field=models.CharField()),
    )
