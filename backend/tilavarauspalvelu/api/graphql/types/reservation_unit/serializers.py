from decimal import Decimal
from typing import TYPE_CHECKING, Any

from auditlog.models import LogEntry
from django.conf import settings
from django.db import transaction
from graphene.utils.str_converters import to_camel_case
from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.fields import EnumFriendlyChoiceField
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.api.graphql.types.application_round_time_slot.serializers import (
    ApplicationRoundTimeSlotSerializer,
)
from tilavarauspalvelu.api.graphql.types.reservation_unit_access_type.serializers import (
    ReservationUnitAccessTypeSerializer,
)
from tilavarauspalvelu.api.graphql.types.reservation_unit_image.serializers import ReservationUnitImageFieldSerializer
from tilavarauspalvelu.enums import AccessType, PriceUnit, ReservationStartInterval, Weekday
from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraNotFoundError
from tilavarauspalvelu.integrations.opening_hours.hauki_resource_hash_updater import HaukiResourceHashUpdater
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import (
    PricingGroup,
    ReservationUnit,
    ReservationUnitAccessType,
    Resource,
    SalesItem,
    Space,
    TaxLevel,
)
from tilavarauspalvelu.services.pricing.own_pricing import OwnPricing, save_own_pricings
from tilavarauspalvelu.services.pricing.sales_items import validate_sales_items_for_payment_type
from tilavarauspalvelu.services.pricing.schedule import ScheduledPricingGroup, save_pricing_group_schedule
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date, local_datetime
from utils.external_service.errors import ExternalServiceError

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.models import Unit

__all__ = [
    "OwnPricingInputSerializer",
    "ReservationUnitArchiveSerializer",
    "ReservationUnitPricingScheduleSerializer",
    "ReservationUnitSerializer",
    "ScheduledPricingGroupInputSerializer",
]


class OwnPricingInputSerializer(serializers.Serializer):
    """
    One pricing of a reservation unit's own pricing group. It lasts until the next pricing begins.
    The pricings must include the active pricing and all future pricings.
    """

    pk = serializers.IntegerField(required=False, allow_null=True)
    begins = serializers.DateField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal(0))
    price_unit = EnumFriendlyChoiceField(choices=PriceUnit.choices, enum=PriceUnit)
    tax_level = serializers.PrimaryKeyRelatedField(queryset=TaxLevel.objects.all())
    sales_item = serializers.PrimaryKeyRelatedField(queryset=SalesItem.objects.all(), required=False, allow_null=True)
    can_apply_for_discount = serializers.BooleanField()
    material_price_description_fi = serializers.CharField(allow_blank=True)
    material_price_description_en = serializers.CharField(allow_blank=True)
    material_price_description_sv = serializers.CharField(allow_blank=True)


class ReservationUnitSerializer(NestingModelSerializer[ReservationUnit]):
    instance: ReservationUnit | None

    images = ReservationUnitImageFieldSerializer(many=True, required=False)
    own_pricings = OwnPricingInputSerializer(many=True, required=False, write_only=True)
    application_round_time_slots = ApplicationRoundTimeSlotSerializer(many=True, required=False)
    access_types = ReservationUnitAccessTypeSerializer(many=True, required=False)
    hauki_export_failed = serializers.BooleanField(read_only=True)

    class Meta:
        model = ReservationUnit
        fields = [
            #
            # IDs
            "pk",
            "ext_uuid",
            #
            # Strings
            "name",
            "description",
            "notes_when_applying",
            "contact_information",
            "reservation_pending_instructions",
            "reservation_confirmed_instructions",
            "reservation_cancelled_instructions",
            #
            # Integers
            "surface_area",
            "min_persons",
            "max_persons",
            "max_reservations_per_user",
            "reservations_min_days_before",
            "reservations_max_days_before",
            #
            # Datetime
            "reservation_begins_at",
            "reservation_ends_at",
            "publish_begins_at",
            "publish_ends_at",
            "min_reservation_duration",
            "max_reservation_duration",
            "buffer_time_before",
            "buffer_time_after",
            #
            # Booleans
            "is_draft",
            "require_adult_reservee",
            "require_reservation_handling",
            "reservation_block_whole_day",
            #
            # Enums
            "authentication",
            "reservation_start_interval",
            "reservation_kind",
            "reservation_form",
            "payment_type",
            "publishing_state",
            #
            # List fields
            "search_terms",
            #
            # Forward many-to-one related
            "unit",
            "reservation_unit_type",
            "cancellation_rule",
            "cancellation_terms",
            "service_specific_terms",
            "pricing_terms",
            "payment_terms",
            #
            # Forward many-to-many related
            "spaces",
            "resources",
            "intended_uses",
            "equipments",
            #
            # Reverse one-to-many related
            "images",
            "access_types",
            "application_round_time_slots",
            #
            # Input only
            "own_pricings",
            #
            # Output only
            "hauki_export_failed",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        is_draft = self.get_or_default("is_draft", data)

        self._validate_spaces_and_resources_in_unit(data)
        self._validate_reservation_duration_fields(data)
        self._validate_access_types(access_types=data.get("access_types", []), is_draft=is_draft)

        if self.instance is not None and "payment_type" in data:
            validate_sales_items_for_payment_type(reservation_unit=self.instance, payment_type=data["payment_type"])

        if self.instance is not None:
            reservation_kind = self.get_or_default("reservation_kind", data)
            self.instance.validators.validate_not_removed_from_pending_application_rounds(
                is_draft=is_draft,
                is_archived=self.instance.is_archived,
                reservation_kind=reservation_kind,
            )

        if not is_draft:
            self._validate_for_publish(data)

        return data

    def validate_unit(self, unit: Unit) -> Unit:
        if self.instance is not None and unit.pk != self.instance.unit_id:
            msg = "Reservation unit cannot be moved to another unit."
            raise ValidationError(msg)

        return unit

    def _validate_spaces_and_resources_in_unit(self, data: dict[str, Any]) -> None:
        unit: Unit = self.get_or_default("unit", data)

        current_space_pks: set[int] = set()
        current_resource_pks: set[int] = set()
        if self.instance is not None:
            current_space_pks = set(self.instance.spaces.values_list("pk", flat=True))
            current_resource_pks = set(self.instance.resources.values_list("pk", flat=True))

        # Only new links are checked, so that reservation units that already use
        # spaces or resources of another unit can still be saved.
        new_space_pks = [space.pk for space in data.get("spaces", []) if space.pk not in current_space_pks]
        new_resource_pks = [
            resource.pk for resource in data.get("resources", []) if resource.pk not in current_resource_pks
        ]

        spaces_in_other_unit = Space.objects.filter(pk__in=new_space_pks).exclude(unit=unit)
        if spaces_in_other_unit.exists():
            msg = "Reservation unit can only have spaces of its own unit."
            raise ValidationError({"spaces": msg})

        resources_outside_unit = Resource.objects.filter(pk__in=new_resource_pks).exclude(space__unit=unit)
        if resources_outside_unit.exists():
            msg = "Reservation unit can only have resources in spaces of its own unit."
            raise ValidationError({"resources": msg})

    def _validate_reservation_duration_fields(self, data: dict[str, Any]) -> None:
        """
        Validates:
        - min_reservation_duration
        - max_reservation_duration
        - reservation_start_interval
        """
        min_duration: datetime.timedelta | None = self.get_or_default("min_reservation_duration", data)
        max_duration: datetime.timedelta | None = self.get_or_default("max_reservation_duration", data)
        start_interval: str | None = self.get_or_default("reservation_start_interval", data)

        if min_duration and max_duration and min_duration > max_duration:
            msg = "minReservationDuration can't be greater than maxReservationDuration"
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MIN_MAX_RESERVATION_DURATIONS_INVALID)

        if start_interval is None:
            return

        interval_minutes = ReservationStartInterval(start_interval).as_number
        if min_duration:
            min_duration_minutes = min_duration.total_seconds() // 60
            if min_duration_minutes < interval_minutes:
                msg = "minReservationDuration must be at least the reservation start interval"
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MIN_RESERVATION_DURATION_INVALID)
            if min_duration_minutes % interval_minutes != 0:
                msg = "minReservationDuration must be a multiple of the reservation start interval"
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MIN_RESERVATION_DURATION_INVALID)

        if max_duration:
            max_duration_minutes = max_duration.total_seconds() // 60
            if max_duration_minutes < interval_minutes:
                msg = "maxReservationDuration must be at least the reservation start interval"
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MAX_RESERVATION_DURATION_INVALID)
            if max_duration_minutes % interval_minutes != 0:
                msg = "maxReservationDuration must be a multiple of the reservation start interval"
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MAX_RESERVATION_DURATION_INVALID)

    def _validate_for_publish(self, data: dict[str, Any]) -> None:
        required_translations: list[str] = [
            "name_fi",
            "name_sv",
            "name_en",
            "description_fi",
            "description_sv",
            "description_en",
        ]

        for field in required_translations:
            value = self.get_or_default(field, data)
            if not value or value.isspace():
                msg = (
                    f"Not draft state reservation units must have a translations. "
                    f"Missing translation for {to_camel_case(field)}."
                )
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_TRANSLATIONS)

        spaces = self.get_or_default("spaces", data)
        resources = self.get_or_default("resources", data)
        if not (spaces or resources):
            msg = "Not draft state reservation unit must have one or more space or resource defined"
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_SPACES_OR_RESOURCES)

        reservation_unit_type = self.get_or_default("reservation_unit_type", data)
        if not reservation_unit_type:
            msg = "Not draft reservation unit must have a reservation unit type."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_RESERVATION_UNIT_TYPE)

        min_persons = self.get_or_default("min_persons", data)
        max_persons = self.get_or_default("max_persons", data)
        if min_persons is not None and max_persons is not None and min_persons > max_persons:
            msg = "minPersons can't be more than maxPersons"
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MIN_PERSONS_GREATER_THAN_MAX_PERSONS)

        self._validate_price_for_publish(data)

    def _validate_price_for_publish(self, data: dict[str, Any]) -> None:
        # The given pricings are saved after validation, so an active one is checked here instead of the saved prices.
        # The coverage check of the save does not allow gaps. Pricings that begin later need a saved price today.
        own_pricings: list[dict[str, Any]] | None = data.get("own_pricings")
        if own_pricings:
            today = local_date()
            if any(pricing["begins"] <= today for pricing in own_pricings):
                return

        if self.instance is None:
            msg = "Not draft reservation unit must have a price in effect today."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PRICE)

        self.instance.validators.validate_has_price_today()

    def _validate_access_types(self, *, access_types: list[dict[str, Any]], is_draft: bool) -> None:  # noqa: PLR0912, PLR0915
        existing_reservation_unit: ReservationUnit | None = None
        if self.instance is not None and self.instance.pk is not None:
            existing_reservation_unit = self.instance

        today = local_date()
        has_active: bool = False
        if existing_reservation_unit is not None:
            has_active = existing_reservation_unit.access_types.filter(begin_date__lte=today).exists()

        if not access_types:
            if is_draft:
                return

            if not has_active:
                msg = "At least one active access type is required."
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_ACTIVE_ACCESS_TYPE)

            return

        need_to_check_pindora: bool = False

        existing: dict[int, ReservationUnitAccessType] = {}
        if existing_reservation_unit is not None:
            pks: set[int] = {int(at["pk"]) for at in access_types if "pk" in at}
            existing_access_types = existing_reservation_unit.access_types.filter(pk__in=pks).order_by("begin_date")
            existing = {at.pk: at for at in existing_access_types}

        for access_type in access_types:
            existing_access_type: ReservationUnitAccessType | None = None

            pk: int | None = access_type.get("pk")
            if pk is not None:
                existing_access_type = existing.get(pk)
                if existing_access_type is None:
                    msg = "Access type with this primary key doesn't belong to this reservation unit"
                    raise ValidationError(msg)

            new_access_type: str = access_type["access_type"]
            begin_date: datetime.date = access_type["begin_date"]

            if existing_reservation_unit is None:
                ReservationUnitAccessType.validators.validate_not_access_code(new_access_type)

            if not need_to_check_pindora:
                # Check from Pindora even if changed access type begin date is in the past since
                # it could be the currently active one. For more precision, we would need to calculate
                # the end dates for the new access types, but that would add a lot of complexity.
                need_to_check_pindora = new_access_type == AccessType.ACCESS_CODE and (
                    existing_access_type is None
                    or (existing_access_type is not None and existing_access_type.access_type != AccessType.ACCESS_CODE)
                )

            if existing_access_type is not None:
                existing_access_type.validators.validate_not_past(begin_date)
                existing_access_type.validators.validate_not_moved_to_past(begin_date)
            else:
                ReservationUnitAccessType.validators.validate_new_not_in_past(begin_date)

            has_active = has_active or begin_date <= today

        if not has_active:
            msg = "At least one active access type is required."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_ACTIVE_ACCESS_TYPE)

        if need_to_check_pindora:
            if existing_reservation_unit is None:
                msg = "Only an existing reservation unit can get the access code access type."
                raise MissingValueError(msg)
            try:
                PindoraClient.get_reservation_unit(existing_reservation_unit)
            except PindoraNotFoundError as error:
                raise ValidationError(str(error), code=error_codes.RESERVATION_UNIT_NOT_FOUND_IN_PINDORA) from error
            except ExternalServiceError as error:
                raise ValidationError(str(error)) from error

    @staticmethod
    def validate_application_round_time_slots(timeslots: list[dict[str, Any]]) -> list[dict[str, Any]]:
        errors: list[str] = []
        weekdays_seen: set[int] = set()

        for timeslot in timeslots:
            weekday = timeslot["weekday"]
            closed = timeslot.get("is_closed", False)
            reservable_times = timeslot.get("reservable_times", [])

            if closed and len(reservable_times) > 0:
                errors.append("Closed timeslots cannot have reservable times.")
            elif not closed and len(reservable_times) == 0:
                errors.append("Open timeslots must have reservable times.")

            if weekday in weekdays_seen:
                day = Weekday(weekday).name.capitalize()
                errors.append(f"Got multiple timeslots for {day}.")

            weekdays_seen.add(weekday)

        if errors:
            raise ValidationError(errors)

        return timeslots

    def save(self, **kwargs: Any) -> ReservationUnit:
        instance = super().save(**kwargs)
        self.update_hauki(instance)
        return instance

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> ReservationUnit:
        own_pricings = validated_data.pop("own_pricings", [])
        access_types = validated_data.pop("access_types", [])
        reservation_unit = super().create(validated_data)
        self.handle_own_pricings(own_pricings, reservation_unit)
        self.handle_access_types(access_types, reservation_unit)
        return reservation_unit

    @transaction.atomic
    def update(self, instance: ReservationUnit, validated_data: dict[str, Any]) -> ReservationUnit:
        own_pricings = validated_data.pop("own_pricings", [])
        access_types = validated_data.pop("access_types", [])
        self.handle_own_pricings(own_pricings, instance)
        self.handle_access_types(access_types, instance)
        # Reservation Unit needs to be updated last, due to post_save signals.
        # Verkkokauppa payment product update is triggered by the post_save signal of the ReservationUnit,
        # and requires a paid pricing to already be present in the database.
        super().update(instance, validated_data)
        return instance

    @staticmethod
    def update_hauki(instance: ReservationUnit) -> None:
        """
        After mutating the instance, check if the reservation unit
        was published and thus should be sent to HAUKI and do it here.
        """
        # The changes are already saved here, so a failed Hauki call must not fail the mutation.
        # The periodic opening hours task updates the resource when its hash in Hauki changes.
        if instance.origin_hauki_resource is not None:
            try:
                HaukiResourceHashUpdater([instance.origin_hauki_resource.id]).run(force_refetch=True)
            except ExternalServiceError as error:
                SentryLogger.log_exception(error, details=f"Reservation unit: {instance.pk}")

        # Nothing sends the reservation unit to Hauki again, so the staff UI asks the user to save again later.
        if settings.HAUKI_EXPORTS_ENABLED:
            try:
                instance.actions.send_reservation_unit_to_hauki()
            except ExternalServiceError as error:
                SentryLogger.log_exception(error, details=f"Reservation unit: {instance.pk}")
                instance.hauki_export_failed = True

    @staticmethod
    def handle_own_pricings(own_pricings: list[dict[str, Any]], reservation_unit: ReservationUnit) -> None:
        pricings = [
            OwnPricing(
                pk=pricing.get("pk"),
                begins=pricing["begins"],
                amount=pricing["amount"],
                price_unit=pricing["price_unit"],
                tax_level=pricing["tax_level"],
                sales_item=pricing.get("sales_item"),
                can_apply_for_discount=pricing["can_apply_for_discount"],
                material_price_description_fi=pricing["material_price_description_fi"],
                material_price_description_en=pricing["material_price_description_en"],
                material_price_description_sv=pricing["material_price_description_sv"],
            )
            for pricing in own_pricings
        ]
        save_own_pricings(reservation_unit=reservation_unit, pricings=pricings)

    @staticmethod
    def handle_access_types(access_types: list[dict[Any, Any]], reservation_unit: ReservationUnit) -> None:
        """Update access types for a reservation unit."""
        today = local_date()

        with transaction.atomic():
            # The access types are committed before the Hauki export, which can still fail the mutation.
            # The client then sends the saved access types again without a pk, so match them by begin date.
            payload_pks = [access_type["pk"] for access_type in access_types if access_type.get("pk") is not None]
            new_access_types = [access_type for access_type in access_types if access_type.get("pk") is None]

            existing_access_types = (
                ReservationUnitAccessType.objects
                .filter(
                    reservation_unit=reservation_unit,
                    begin_date__in=[access_type["begin_date"] for access_type in new_access_types],
                )
                .exclude(pk__in=payload_pks)
                .values_list("begin_date", "pk")
            )
            existing_pks_by_begin_date: dict[datetime.date, int] = dict(existing_access_types)

            for access_type in new_access_types:
                existing_pk = existing_pks_by_begin_date.get(access_type["begin_date"])
                if existing_pk is not None:
                    access_type["pk"] = existing_pk

            access_type_pks = [access_type["pk"] for access_type in access_types if access_type.get("pk") is not None]

            # Delete future access types that are not in the payload.
            # Past or active access types should not be deleted.
            ReservationUnitAccessType.objects.filter(
                reservation_unit=reservation_unit,
                begin_date__gt=today,
            ).exclude(pk__in=access_type_pks).delete()

            ReservationUnitAccessType.objects.bulk_create(
                objs=[
                    ReservationUnitAccessType(**access_type, reservation_unit=reservation_unit)
                    for access_type in access_types
                ],
                update_conflicts=True,
                update_fields=["access_type", "begin_date"],
                unique_fields=["pk"],
            )

        reservation_unit.actions.update_access_types_for_reservations()


class ReservationUnitArchiveSerializer(NestingModelSerializer[ReservationUnit]):
    instance: ReservationUnit

    class Meta:
        model = ReservationUnit
        fields = [
            "pk",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if self.instance.is_archived:
            return data

        future_reservations = self.instance.reservations.all().going_to_occur().filter(ends_at__gt=local_datetime())
        if future_reservations.exists():
            msg = "Reservation unit can't be archived if it has any reservations in the future"
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_HAS_FUTURE_RESERVATIONS)

        self.instance.validators.validate_not_removed_from_pending_application_rounds(
            is_draft=True,
            is_archived=True,
            reservation_kind=self.instance.reservation_kind,
        )

        data["is_archived"] = True

        # Remove PII
        data["contact_information"] = ""
        data["is_draft"] = True

        return data

    def save(self, **kwargs: Any) -> ReservationUnit:
        if self.instance.is_archived:
            return self.instance

        instance = super().save(**kwargs)

        # Remove all logs related to the reservation unit
        LogEntry.objects.get_for_object(instance).delete()

        return instance


class ScheduledPricingGroupInputSerializer(serializers.Serializer):
    """
    The pricing group that a reservation unit uses from the `begins` date onward.
    `ReservationUnitPricingScheduleSerializer` loads the pricing groups of all rows in one query.
    """

    pricing_group = serializers.IntegerField()
    begins = serializers.DateField()


class ReservationUnitPricingScheduleSerializer(NestingModelSerializer[ReservationUnit]):
    """
    Replace the future pricing groups of a reservation unit.
    The pricing group that the reservation unit uses today does not change.
    """

    instance: ReservationUnit

    scheduled_pricing_groups = ScheduledPricingGroupInputSerializer(many=True, write_only=True)

    class Meta:
        model = ReservationUnit
        fields = [
            "pk",
            "scheduled_pricing_groups",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        rows: list[dict[str, Any]] = data["scheduled_pricing_groups"]
        pricing_group_pks = {row["pricing_group"] for row in rows}
        pricing_groups = PricingGroup.objects.in_bulk(pricing_group_pks)

        # Keyed by the index of the row, so that the error has the same field as the error of a related field.
        row_errors: dict[str, dict[str, list[ErrorDetail]]] = {}
        for index, row in enumerate(rows):
            pk = row["pricing_group"]
            if pk not in pricing_groups:
                msg = f'Invalid pk "{pk}" - object does not exist.'
                row_errors[str(index)] = {"pricing_group": [ErrorDetail(msg, code="does_not_exist")]}

        if row_errors:
            raise ValidationError({"scheduled_pricing_groups": row_errors})

        data["scheduled_pricing_groups"] = [
            {"pricing_group": pricing_groups[row["pricing_group"]], "begins": row["begins"]} for row in rows
        ]
        return data

    def update(self, instance: ReservationUnit, validated_data: dict[str, Any]) -> ReservationUnit:
        scheduled_pricing_groups = [
            ScheduledPricingGroup(pricing_group=data["pricing_group"], begins=data["begins"])
            for data in validated_data["scheduled_pricing_groups"]
        ]
        save_pricing_group_schedule(reservation_unit=instance, scheduled_pricing_groups=scheduled_pricing_groups)
        return instance
