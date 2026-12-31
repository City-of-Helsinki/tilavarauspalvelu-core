import pytest

from tilavarauspalvelu.enums import (
    AccessType,
    ApplicationRoundStatusChoice,
    ReservationStateChoice,
    ReservationTypeChoice,
)
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    ApplicationRound,
    Reservation,
    ReservationSeries,
    ReservationStatistic,
    ReservationUnitOption,
)

from tests.factories import AllocatedTimeSlotFactory, ApplicationFactory, ApplicationRoundFactory, ReservationFactory
from tests.helpers import as_mock, patch_method

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reset_application_round_allocation__in_allocation() -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()

    AllocatedTimeSlotFactory.create(
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    AllocatedTimeSlotFactory.create(
        reservation_unit_option__is_locked=True,
        reservation_unit_option__application_section__application__application_round=application_round,
    )

    assert AllocatedTimeSlot.objects.count() == 2
    assert ReservationUnitOption.objects.count() == 2
    assert ReservationUnitOption.objects.filter(is_locked=True).count() == 1

    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    application_round.actions.reset_application_round_allocation()

    # Still in allocation, but allocations and locks removed
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION
    assert AllocatedTimeSlot.objects.count() == 0
    assert ReservationUnitOption.objects.count() == 2
    assert ReservationUnitOption.objects.filter(is_locked=True).count() == 0


def test_reset_application_round_allocation__handled() -> None:
    application_round = ApplicationRoundFactory.create_in_status_handled()

    allocation_1 = AllocatedTimeSlotFactory.create(
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    allocation_2 = AllocatedTimeSlotFactory.create(
        reservation_unit_option__is_locked=True,
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    ReservationFactory.create(
        type=ReservationTypeChoice.SEASONAL,
        reservation_series__allocated_time_slot=allocation_1,
    )
    ReservationFactory.create(
        type=ReservationTypeChoice.SEASONAL,
        reservation_series__allocated_time_slot=allocation_2,
    )

    assert AllocatedTimeSlot.objects.count() == 2
    assert ReservationUnitOption.objects.count() == 2
    assert ReservationSeries.objects.count() == 2
    assert Reservation.objects.count() == 2
    assert ReservationUnitOption.objects.filter(is_locked=True).count() == 1
    assert application_round.handled_at is not None

    assert application_round.status == ApplicationRoundStatusChoice.HANDLED

    application_round.actions.reset_application_round_allocation()

    # Still has allocations and locks, but reservations are removed
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION
    assert AllocatedTimeSlot.objects.count() == 2
    assert ReservationUnitOption.objects.count() == 2
    assert ReservationSeries.objects.count() == 0
    assert Reservation.objects.count() == 0
    assert ReservationUnitOption.objects.filter(is_locked=True).count() == 1
    assert application_round.handled_at is None


def test_reset_application_round_allocation__handled__delete_statistics() -> None:
    application_round = ApplicationRoundFactory.create_in_status_handled()

    allocation = AllocatedTimeSlotFactory.create(
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    ReservationFactory.create(
        type=ReservationTypeChoice.SEASONAL,
        reservation_series__allocated_time_slot=allocation,
    )
    other_reservation = ReservationFactory.create()

    Reservation.objects.upsert_statistics()

    assert ReservationStatistic.objects.count() == 2

    application_round.actions.reset_application_round_allocation()

    statistics = list(ReservationStatistic.objects.all())

    assert len(statistics) == 1
    assert statistics[0].reservation == other_reservation


@patch_method(PindoraService.delete_access_code)
def test_reset_application_round_allocation__handled__call_pindora_if_has_access_codes() -> None:
    application_round = ApplicationRoundFactory.create_in_status_handled()

    allocation_1 = AllocatedTimeSlotFactory.create(
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    allocation_2 = AllocatedTimeSlotFactory.create(
        reservation_unit_option__is_locked=True,
        reservation_unit_option__application_section__application__application_round=application_round,
    )
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.SEASONAL,
        reservation_series__allocated_time_slot=allocation_1,
    )
    ReservationFactory.create(
        access_type=AccessType.UNRESTRICTED,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.SEASONAL,
        reservation_series__allocated_time_slot=allocation_2,
    )

    application_round.actions.reset_application_round_allocation()

    assert as_mock(PindoraService.delete_access_code).call_count == 1


def test_reset_application_round_allocation__results_sent() -> None:
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application = ApplicationFactory.create_in_status_results_sent(application_round=application_round)

    application_round.actions.reset_application_round_allocation()

    application_round.refresh_from_db()
    application.refresh_from_db()

    assert application_round.status == ApplicationRoundStatusChoice.HANDLED
    assert application.results_ready_notification_sent_at is None


@pytest.mark.parametrize("status", [ApplicationRoundStatusChoice.HANDLED, ApplicationRoundStatusChoice.RESULTS_SENT])
def test_reset_application_round_allocation__keeps_parallel_change(status: ApplicationRoundStatusChoice) -> None:
    application_round = ApplicationRoundFactory.create_in_status(status)
    ApplicationRound.objects.filter(pk=application_round.pk).update(name="Changed")

    application_round.actions.reset_application_round_allocation()

    application_round.refresh_from_db()
    assert application_round.name == "Changed"
    assert application_round.status != status
