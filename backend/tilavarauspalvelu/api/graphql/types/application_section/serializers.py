import operator
from typing import TYPE_CHECKING, Any, TypedDict

from django.db import models, transaction
from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.fields import EnumFriendlyChoiceField
from graphene_django_extensions.serializers import NotProvidedType
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.api.graphql.types.reservation_unit_option.serializers import (
    ReservationUnitOptionApplicantSerializer,
)
from tilavarauspalvelu.api.graphql.types.suitable_time_range.serializers import SuitableTimeRangeSerializer
from tilavarauspalvelu.enums import (
    ApplicationFormType,
    ApplicationRoundStatusChoice,
    ReservationCancelReasonChoice,
    ReservationStateChoice,
)
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.models import AllocatedTimeSlot, Application, ApplicationRound, ApplicationSection, Reservation
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options
from tilavarauspalvelu.typing import error_codes
from utils.utils import comma_sep_str

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.models import ParticipantGender, PriceOption, Sport
    from tilavarauspalvelu.typing import AnyUser


__all__ = [
    "ApplicationSectionSerializer",
]


class ApplicationSectionSerializer(NestingModelSerializer[ApplicationSection]):
    instance: ApplicationSection | None

    reservation_unit_options = ReservationUnitOptionApplicantSerializer(many=True)
    suitable_time_ranges = SuitableTimeRangeSerializer(many=True)

    class Meta:
        model = ApplicationSection
        fields = [
            "pk",
            "name",
            "num_persons",
            "reservations_begin_date",
            "reservations_end_date",
            "reservation_min_duration",
            "reservation_max_duration",
            "applied_reservations_per_week",
            "application",
            "purpose",
            "age_group",
            "price_option",
            "sport",
            "sport_other",
            "participant_gender",
            "league_level",
            "multiple_reservations_per_day_wish",
            "reservation_unit_options",
            "suitable_time_ranges",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        errors: list[str | ErrorDetail] = []

        # The parent is the list serializer of the sections. DRF validates every item of the list
        # with this same serializer, so the instance must be loaded again for each item.
        if self.parent is not None:
            self.instance = None

            if "pk" in data:
                # The parent of the list serializer is the application serializer.
                parent_application = self.parent.parent.instance
                self.instance = ApplicationSection.objects.filter(pk=data["pk"], application=parent_application).first()
                if self.instance is None:
                    msg = f"Application section {data['pk']} does not belong to this application."
                    raise ValidationError(msg)

        application: Application | None = data.get("application")
        if self.instance is not None and application is not None and application.pk != self.instance.application_id:
            msg = "Application section cannot be moved to another application."
            raise ValidationError(msg)

        if application is None and self.instance is not None:
            application = self.instance.application

        # Sections created through an application are validated by the application serializer.
        if application is not None:
            application.application_round.validators.validate_open_for_applications()

            if self.instance is None:
                section_count = application.application_sections.count() + 1
                Application.validators.validate_not_too_many_sections(section_count)

        self.validate_nested_items_belong_to_section(data, errors)

        if "reservation_unit_options" in data:
            self.validate_option_preferred_ordering(data["reservation_unit_options"], errors)

        self.validate_reservation_period(data, errors)

        if errors:
            raise ValidationError(errors)

        self.validate_price_option_is_offered(data)
        self.validate_sports_data(data)

        return data

    def create(self, validated_data: dict[str, Any]) -> ApplicationSection:
        user: AnyUser = self.context["request"].user

        with transaction.atomic():
            instance = super().create(validated_data)
            instance.application.actions.reset_sent_at_if_changed_by_applicant(user=user)

        return instance

    def update(self, instance: ApplicationSection, validated_data: dict[str, Any]) -> ApplicationSection:
        user: AnyUser = self.context["request"].user

        with transaction.atomic():
            super().update(instance, validated_data)
            instance.application.actions.reset_sent_at_if_changed_by_applicant(user=user)

        return instance

    def validate_nested_items_belong_to_section(self, data: dict[str, Any], errors: list[str | ErrorDetail]) -> None:
        option_pks = {option["pk"] for option in data.get("reservation_unit_options", []) if "pk" in option}
        time_range_pks = {time_range["pk"] for time_range in data.get("suitable_time_ranges", []) if "pk" in time_range}

        own_option_pks: set[int] = set()
        own_time_range_pks: set[int] = set()
        if self.instance is not None:
            own_option_pks = set(self.instance.reservation_unit_options.values_list("pk", flat=True))
            own_time_range_pks = set(self.instance.suitable_time_ranges.values_list("pk", flat=True))

        other_option_pks = sorted(option_pks - own_option_pks)
        errors.extend(
            f"Reservation unit option {pk} does not belong to this application section." for pk in other_option_pks
        )

        other_time_range_pks = sorted(time_range_pks - own_time_range_pks)
        errors.extend(
            f"Suitable time range {pk} does not belong to this application section." for pk in other_time_range_pks
        )

    def validate_option_preferred_ordering(
        self,
        data: list[dict[str, Any]],
        errors: list[str | ErrorDetail],
    ) -> None:
        from tilavarauspalvelu.models import ReservationUnitOption

        option_errors: list[str] = []

        # Fetch current ordering for existing event reservation units
        current_ordering: dict[int, int] = {}
        if self.instance is not None:
            current_ordering = {
                option["pk"]: option["preferred_order"]
                for option in ReservationUnitOption.objects.filter(application_section=self.instance).values(
                    "preferred_order", "pk"
                )
            }

        # Check if there are duplicates in the new ordering.
        tracked_ordering: dict[int, list[str]] = {}
        for number, item in enumerate(data, start=1):
            # Use #1, #2, ... in error messages for new reservation units
            pk_or_order = item.get("pk", f"#{number}")

            order: int | None = item.get("preferred_order", current_ordering.get(pk_or_order))
            if order is None:
                option_errors.append("Field 'preferred_order' is required")
                continue

            if order in tracked_ordering:
                option_errors.append(
                    f"Reservation Unit Option {pk_or_order} has duplicate 'preferred_order' "
                    f"{order} with these Reservation Unit Options: {comma_sep_str(tracked_ordering[order])}",
                )

            tracked_ordering.setdefault(order, [])
            tracked_ordering[order].append(pk_or_order)

        # Return early since the sequential check would always fail if there are duplicates
        if option_errors:
            errors.extend(option_errors)
            return

        # Check preferred_order is sequential, starting from zero
        sorted_ordering = sorted(tracked_ordering.items(), key=operator.itemgetter(0))
        for index, (tracked, pks) in enumerate(sorted_ordering):
            if index != tracked:
                # There should be only one pk in the list, since we raised errors early
                option_errors.append(
                    f"Reservation Unit Option {pks[0]} has 'preferred_order' {tracked} but should be {index}",
                )

        errors.extend(option_errors)

    def validate_reservation_period(self, data: dict[str, Any], errors: list[str | ErrorDetail]) -> None:
        reservations_begin_date: datetime.date = self.get_or_default("reservations_begin_date", data)
        reservations_end_date: datetime.date = self.get_or_default("reservations_end_date", data)

        application: Application | NotProvidedType = self.get_or_default("application", data)

        # Creating/updating application with application section
        if isinstance(application, NotProvidedType):
            # The parent of the list serializer is the application serializer.
            parent_serializer: NestingModelSerializer = self.parent.parent  # type: ignore[assignment]
            application_round = parent_serializer.get_or_default("application_round", parent_serializer.initial_data)
            if isinstance(application_round, ApplicationRound):
                application_round = application_round.pk

            reservation_period = (
                ApplicationRound.objects
                .filter(pk=application_round)
                .values("reservation_period_begin_date", "reservation_period_end_date")
                .first()
            )

        else:
            reservation_period = (
                Application.objects
                .select_related("application_round")
                .filter(pk=application.pk)
                .annotate(
                    reservation_period_begin_date=models.F("application_round__reservation_period_begin_date"),
                    reservation_period_end_date=models.F("application_round__reservation_period_end_date"),
                )
                .values("reservation_period_begin_date", "reservation_period_end_date")
                .first()
            )

        # The application round field reports the error, if the round does not exist.
        if reservation_period is None:
            return

        if reservation_period["reservation_period_begin_date"] > reservations_begin_date:
            msg = "Reservations begin date cannot be before the application round's reservation period begin date."
            error = ErrorDetail(msg, code=error_codes.APPLICATION_SECTION_RESERVATIONS_BEGIN_DATE_BEFORE_ROUND)
            errors.append(error)

        if reservation_period["reservation_period_end_date"] < reservations_end_date:
            msg = "Reservations end date cannot be after the application round's reservation period end date."
            error = ErrorDetail(msg, code=error_codes.APPLICATION_SECTION_RESERVATIONS_END_DATE_AFTER_ROUND)
            errors.append(error)

    def validate_price_option_is_offered(self, data: dict[str, Any]) -> None:
        price_option: PriceOption | None = data.get("price_option")
        if price_option is None:
            return

        application_round = self.find_application_round(data)
        offered_options = application_round_price_options(application_round)
        if price_option not in offered_options:
            msg = f"Price option {price_option.pk} is not offered by the application round."
            raise ValidationError(msg, code=error_codes.APPLICATION_SECTION_PRICE_OPTION_NOT_OFFERED)

    def validate_sports_data(self, data: dict[str, Any]) -> None:
        sport: Sport | None = self.get_or_default("sport", data)
        sport_other: str = self.get_or_default("sport_other", data)
        participant_gender: ParticipantGender | None = self.get_or_default("participant_gender", data)
        league_level: str = self.get_or_default("league_level", data)
        multiple_reservations_per_day_wish: str = self.get_or_default("multiple_reservations_per_day_wish", data)

        has_sport = bool(sport)
        has_sport_other = bool(sport_other.strip())

        has_sports_data = (
            has_sport
            or has_sport_other
            or bool(participant_gender)
            or bool(league_level.strip())
            or bool(multiple_reservations_per_day_wish.strip())
        )
        if not has_sports_data:
            return

        application_round = self.find_application_round(data)
        if application_round.application_form != ApplicationFormType.SPORTS_FORM:
            msg = "Sports data can only be given when the application round uses the sports application form."
            raise ValidationError(msg, code=error_codes.APPLICATION_SECTION_SPORTS_DATA_NOT_ALLOWED)

        if has_sport and has_sport_other:
            msg = "Application section cannot have both a sport and an other sport set."
            raise ValidationError(msg, code=error_codes.APPLICATION_SECTION_SPORT_AND_SPORT_OTHER_BOTH_SET)

    def find_application_round(self, data: dict[str, Any]) -> ApplicationRound:
        application: Application | NotProvidedType = self.get_or_default("application", data)
        if not isinstance(application, NotProvidedType):
            return application.application_round

        # Creating/updating application with application section.
        # The parent of the list serializer is the application serializer.
        parent_serializer: NestingModelSerializer = self.parent.parent  # type: ignore[assignment]
        application_round = parent_serializer.get_or_default("application_round", parent_serializer.initial_data)
        if isinstance(application_round, ApplicationRound):
            return application_round

        return ApplicationRound.objects.get(pk=application_round)


class ApplicationSectionForApplicationSerializer(ApplicationSectionSerializer):
    class Meta:
        model = ApplicationSection
        fields = [item for item in ApplicationSectionSerializer.Meta.fields if item != "application"]


class RejectAllSectionOptionsSerializer(NestingModelSerializer[ApplicationSection]):
    instance: ApplicationSection

    class Meta:
        model = ApplicationSection
        fields = [
            "pk",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        application_round = self.instance.application.application_round
        application_round.validators.validate_in_allocation()

        slots_exist = AllocatedTimeSlot.objects.filter(
            reservation_unit_option__application_section=self.instance,
        ).exists()

        if slots_exist:
            msg = "Application section has allocated time slots and cannot be rejected."
            raise ValidationError(msg, code=error_codes.CANNOT_REJECT_SECTION_OPTIONS)

        return data

    def save(self, **kwargs: Any) -> ApplicationSection:
        self.instance.reservation_unit_options.all().update(is_rejected=True)
        return self.instance


class RestoreAllSectionOptionsSerializer(NestingModelSerializer[ApplicationSection]):
    instance: ApplicationSection

    class Meta:
        model = ApplicationSection
        fields = [
            "pk",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        application_round = self.instance.application.application_round
        application_round.validators.validate_in_allocation()

        return data

    def save(self, **kwargs: Any) -> ApplicationSection:
        self.instance.reservation_unit_options.all().update(is_rejected=False)
        return self.instance


class CancellationOutput(TypedDict):
    expected_cancellations: int
    actual_cancellations: int


class ApplicationSectionReservationCancellationInputSerializer(NestingModelSerializer[ApplicationSection]):
    instance: ApplicationSection

    cancel_reason = EnumFriendlyChoiceField(
        choices=ReservationCancelReasonChoice.user_selectable,
        enum=ReservationCancelReasonChoice,
        required=True,
    )
    cancel_details = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = ApplicationSection
        fields = [
            "pk",
            "cancel_reason",
            "cancel_details",
        ]
        extra_kwargs = {
            "cancel_reason": {"required": True},
            "cancel_details": {"required": False},
        }

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if self.instance.application.application_round.status != ApplicationRoundStatusChoice.RESULTS_SENT:
            msg = "Application sections application round is not in 'RESULTS_SENT' state."
            raise ValidationError(msg, code=error_codes.APPLICATION_ROUND_NOT_IN_RESULTS_SENT_STATE)

        return data

    def save(self, **kwargs: Any) -> CancellationOutput:  # type: ignore[override]
        # The cancellation returns its output and not the saved instance.
        future_reservations = Reservation.objects.future_reservations_in_section(self.instance).filter(
            user=self.instance.application.user,
        )

        cancellable_reservations = Reservation.objects.cancellable_reservations_in_section(self.instance).filter(
            user=self.instance.application.user,
        )

        future_reservations_count = future_reservations.count()

        with transaction.atomic():
            # Staff can change a reservation at the same time.
            # The state filter is repeated here, since the lock checks only the filters of its own query again.
            reservations_to_cancel = list(
                Reservation.objects.filter(
                    pk__in=cancellable_reservations.values("pk"),
                    state=ReservationStateChoice.CONFIRMED,
                ).select_for_update()
            )

            # Evaluate before the cancellations, since cancelled reservations no longer match the filter.
            has_access_code = cancellable_reservations.requires_active_access_code().exists()

            # Save each reservation separately, so that the cancellations are in the audit log.
            for reservation in reservations_to_cancel:
                reservation.state = ReservationStateChoice.CANCELLED
                reservation.cancel_reason = self.validated_data["cancel_reason"]
                reservation.cancel_details = self.validated_data.get("cancel_details", "")
                reservation.save(update_fields=["state", "cancel_reason", "cancel_details"])

        cancellable_reservations_count = len(reservations_to_cancel)

        data = CancellationOutput(
            expected_cancellations=future_reservations_count,
            actual_cancellations=cancellable_reservations_count,
        )

        if cancellable_reservations_count:
            EmailService.send_seasonal_booking_cancelled_all_email(application_section=self.instance)
            EmailService.send_seasonal_booking_cancelled_all_staff_notification_email(application_section=self.instance)

            if has_access_code:
                # Reschedule the seasonal booking to remove all cancelled reservations.
                # This might leave behind empty series', which is fine.
                PindoraService.reschedule_access_code(self.instance)

        return data


class ApplicationSectionReservationCancellationOutputSerializer(NestingModelSerializer[ApplicationSection]):
    future = serializers.IntegerField(required=True)
    cancelled = serializers.IntegerField(required=True)

    class Meta:
        model = ApplicationSection
        fields = [
            "future",
            "cancelled",
        ]
        extra_kwargs = {
            "future": {"required": True},
            "cancelled": {"required": True},
        }
