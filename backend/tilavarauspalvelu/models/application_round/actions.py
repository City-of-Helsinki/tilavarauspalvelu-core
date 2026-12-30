import dataclasses
import datetime
from contextlib import suppress
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from lookup_property import L
from whenever import Instant

from tilavarauspalvelu.enums import (
    ApplicationRoundStatusChoice,
    HaukiResourceState,
    ReservationStateChoice,
    ReservationTypeChoice,
    ReserveeType,
)
from tilavarauspalvelu.exceptions import ApplicationRoundResetError, MissingValueError
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraNotFoundError
from tilavarauspalvelu.integrations.opening_hours.hauki_api_client import HaukiAPIClient
from tilavarauspalvelu.integrations.opening_hours.time_span_element import TimeSpanElement
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    Application,
    ApplicationSection,
    Reservation,
    ReservationPriceLine,
    ReservationSeries,
    ReservationStatistic,
    ReservationUnitOption,
)
from tilavarauspalvelu.services.pricing.application_round_prices import load_application_round_pricing
from tilavarauspalvelu.services.pricing.price_lines import build_price_lines_with_data
from tilavarauspalvelu.tasks import create_statistics_for_reservations_task
from tilavarauspalvelu.translation import translate_for_user
from tilavarauspalvelu.typing import ReservationDetails
from utils.date_utils import local_next_start_of_day, local_start_of_day

if TYPE_CHECKING:
    from collections.abc import Iterable

    from tilavarauspalvelu.models import ApplicationRound


__all__ = [
    "ApplicationRoundActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationRoundActions:
    application_round: ApplicationRound

    def reset_application_round_allocation(self) -> None:
        """
        Remove application round allocations, and unlock locked reservation unit options.
        Rejected options stay rejected.
        """
        match self.application_round.status:
            case ApplicationRoundStatusChoice.IN_ALLOCATION:
                # Unlock all reservation unit options, and remove all allocated time slots
                ReservationUnitOption.objects.all().for_application_round(self.application_round).update(
                    is_locked=False
                )
                AllocatedTimeSlot.objects.all().for_application_round(self.application_round).delete()

            case ApplicationRoundStatusChoice.HANDLED:
                # Check if there are any Pindora access codes and delete them before deleting the reservations
                sections = ApplicationSection.objects.filter(
                    L(should_have_active_access_code=True),
                    application__application_round=self.application_round,
                )

                for section in sections:
                    with suppress(PindoraNotFoundError):
                        PindoraService.delete_access_code(obj=section)

                # Remove all reservation series, and set application round back to HANDLED
                # NOTE: This triggers _a lot_ of `post_delete` signals fo reservations.
                reservations = Reservation.objects.all().for_application_round(self.application_round)

                # Statistics are kept when a reservation is deleted, but these reservations are created again
                # when the round is handled again, which would leave duplicate statistics.
                ReservationStatistic.objects.filter(reservation__in=reservations).delete()
                reservations.delete()
                ReservationSeries.objects.all().for_application_round(self.application_round).delete()

                self.application_round.handled_at = None
                self.application_round.save(update_fields=["handled_at"])

            case ApplicationRoundStatusChoice.RESULTS_SENT:
                # Reset handling email dates and round sent date
                Application.objects.filter(application_round=self.application_round).update(
                    results_ready_notification_sent_at=None,
                )

                self.application_round.sent_at = None
                self.application_round.save(update_fields=["sent_at"])

            case _:
                msg = f"Application round in status {self.application_round.status.value!r} cannot be reset"
                raise ApplicationRoundResetError(msg)

    def generate_reservations_from_allocations(self) -> None:
        """
        Make a reservation series for each allocation of the round.

        If the allocated reservation units have pricing groups, each reservation gets the price option
        of its application section, price lines, and a price from them.

        :raises PriceCalculationError: If a price cannot be calculated. Nothing is saved then.
        """
        allocations = list(
            AllocatedTimeSlot.objects.filter(
                reservation_unit_option__application_section__application__application_round=self.application_round.pk,
            ).select_related(
                "reservation_unit_option__reservation_unit__origin_hauki_resource",
                "reservation_unit_option__application_section__application__application_round",
                "reservation_unit_option__application_section__price_option",
            )
        )

        reservation_units = {
            allocation.reservation_unit_option.reservation_unit.pk: allocation.reservation_unit_option.reservation_unit
            for allocation in allocations
        }
        pricing_data = load_application_round_pricing(reservation_units=list(reservation_units.values()))

        closed_time_spans: dict[int, list[TimeSpanElement]] = self._get_series_override_closed_time_spans(allocations)

        reservation_series: list[ReservationSeries] = [
            ReservationSeries(
                name=allocation.reservation_unit_option.application_section.name,
                description=translate_for_user(
                    _("Seasonal Booking"),
                    allocation.reservation_unit_option.application_section.application.user,
                ),
                begin_date=allocation.reservation_unit_option.application_section.reservations_begin_date,
                begin_time=allocation.begin_time,
                end_date=allocation.reservation_unit_option.application_section.reservations_end_date,
                end_time=allocation.end_time,
                recurrence_in_days=7,
                weekdays=[allocation.day_of_the_week],
                reservation_unit=allocation.reservation_unit_option.reservation_unit,
                user=allocation.reservation_unit_option.application_section.application.user,
                allocated_time_slot=allocation,
                age_group=allocation.reservation_unit_option.application_section.age_group,
            )
            for allocation in allocations
        ]

        reservation_pks: set[int] = set()
        price_lines: list[ReservationPriceLine] = []

        with transaction.atomic():
            reservation_series = ReservationSeries.objects.bulk_create(reservation_series)

            for series in reservation_series:
                reservation_details = self._get_reservation_series_details(series)

                allocated_time_slot = series.allocated_time_slot
                if allocated_time_slot is None:
                    msg = "The series is created from an allocated time slot."
                    raise MissingValueError(msg)
                price_option = allocated_time_slot.reservation_unit_option.application_section.price_option
                if pricing_data is not None:
                    reservation_details["price_option"] = price_option

                hauki_resource = series.reservation_unit.origin_hauki_resource
                closed_hours = closed_time_spans.get(hauki_resource.id, []) if hauki_resource is not None else []
                slots = series.actions.pre_calculate_slots(
                    check_start_interval=True,
                    closed_hours=closed_hours,
                )

                reservations = series.actions.build_reservations_for_periods(
                    periods=slots.possible,
                    reservation_details=reservation_details,
                )

                if pricing_data is not None:
                    for reservation in reservations:
                        reservation_price_lines = build_price_lines_with_data(
                            pricing_data=pricing_data,
                            reservation_unit=series.reservation_unit,
                            price_option=price_option,
                            begin=Instant(reservation.begins_at),
                            end=Instant(reservation.ends_at),
                        )
                        for line in reservation_price_lines.lines:
                            line.reservation = reservation
                            price_lines.append(line)

                reservations = Reservation.objects.bulk_create(reservations)
                reservation_pks.update(reservation.pk for reservation in reservations)

                series.actions.bulk_create_rejected_occurrences_for_periods(
                    overlapping=slots.overlapping,
                    not_reservable=slots.not_reservable,
                    invalid_start_interval=slots.invalid_start_interval,
                )

            ReservationPriceLine.objects.bulk_create(price_lines)

        # Must refresh the materialized view after the reservation is created.
        # TODO: Disabled for now, since it might contribute to timeouts in production.
        #  Refresh still happens on a background task every 2 minutes.
        #  if settings.UPDATE_AFFECTING_TIME_SPANS:
        #      update_affecting_time_spans_task.delay()  # noqa: ERA001

        if settings.SAVE_RESERVATION_STATISTICS:
            create_statistics_for_reservations_task.delay(reservation_pks=list(reservation_pks))

    def _get_series_override_closed_time_spans(
        self, allocations: Iterable[AllocatedTimeSlot]
    ) -> dict[int, list[TimeSpanElement]]:
        """
        Find all closed opening hours for all reservation units where allocations were made.
        Check against these and not fully normalized opening hours since allocations can be made
        outside opening hours (as this system defines them), but should not be on explicitly
        closed hours, like holidays.
        """
        closed_time_spans: dict[int, list[TimeSpanElement]] = {}
        for allocation in allocations:
            resource = allocation.reservation_unit_option.reservation_unit.origin_hauki_resource
            if resource is None or resource.id in closed_time_spans:
                continue  # Skip if already fetched

            application_round = allocation.reservation_unit_option.application_section.application.application_round

            # Fetch periods from Hauki API
            date_periods = HaukiAPIClient.get_date_periods(
                hauki_resource_id=resource.id,
                start_date_lte=application_round.reservation_period_end_date.isoformat(),  # Starts before period ends
                end_date_gte=application_round.reservation_period_begin_date.isoformat(),  # Ends after period begins
            )

            closed_time_spans[resource.id] = []

            for period in date_periods:
                # Overriding closed date periods are exceptions to the normal opening hours
                if not period["override"] or period["resource_state"] != HaukiResourceState.CLOSED.value:
                    continue

                # Hauki gives no start or end date for an open-ended period.
                start_date = application_round.reservation_period_begin_date
                if period["start_date"] is not None:
                    start_date = datetime.date.fromisoformat(period["start_date"])

                end_date = application_round.reservation_period_end_date
                if period["end_date"] is not None:
                    end_date = datetime.date.fromisoformat(period["end_date"])

                closed_from = local_start_of_day(start_date)
                closed_until = local_next_start_of_day(end_date)
                time_span = TimeSpanElement(
                    start_datetime=Instant(closed_from),
                    end_datetime=Instant(closed_until),
                    is_reservable=False,
                )
                closed_time_spans[resource.id].append(time_span)

        return closed_time_spans

    def _get_reservation_series_details(self, series: ReservationSeries) -> ReservationDetails:
        allocated_time_slot = series.allocated_time_slot
        if allocated_time_slot is None:
            msg = "The series is created from an allocated time slot."
            raise MissingValueError(msg)
        application_section = allocated_time_slot.reservation_unit_option.application_section
        application = application_section.application

        # Sending the application requires an applicant type.
        if application.applicant_type is None:
            msg = "A sent application has an applicant type."
            raise MissingValueError(msg)

        # Setting the round handled sets the handled time before it starts this task.
        handled_at = application.application_round.handled_at
        if handled_at is None:
            msg = "A handled application round has a handled time."
            raise MissingValueError(msg)

        reservee_type = ReserveeType(application.applicant_type)

        reservation_details = ReservationDetails(
            name=series.name,
            type=ReservationTypeChoice.SEASONAL,
            reservee_type=reservee_type,
            state=ReservationStateChoice.CONFIRMED,
            user=series.user,
            handled_at=handled_at,
            num_persons=application_section.num_persons,
            buffer_time_before=datetime.timedelta(0),
            buffer_time_after=datetime.timedelta(0),
            reservee_first_name=application.contact_person_first_name,
            reservee_last_name=application.contact_person_last_name,
            reservee_email=application.contact_person_email,
            reservee_phone=application.contact_person_phone_number,
            purpose=application_section.purpose,
            municipality=application.municipality,
        )

        if reservee_type == ReserveeType.INDIVIDUAL:
            reservation_details["description"] = application.additional_information
        else:
            reservation_details["description"] = application.organisation_core_business
            reservation_details["reservee_organisation_name"] = application.organisation_name
            reservation_details["reservee_identifier"] = application.organisation_identifier
            reservation_details["reservee_address_zip"] = application.organisation_post_code

        return reservation_details
