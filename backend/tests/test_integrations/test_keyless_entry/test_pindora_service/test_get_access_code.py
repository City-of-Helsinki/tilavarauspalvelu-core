import datetime

import pytest

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice, ReservationTypeChoice
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient, PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError, PindoraClientError
from tilavarauspalvelu.typing import (
    PindoraReservationInfoData,
    PindoraSectionInfoData,
    PindoraSeriesInfoData,
    PindoraValidityInfoData,
)
from utils.date_utils import local_datetime

from tests.factories import ApplicationSectionFactory, ReservationFactory, ReservationSeriesFactory, UnitFactory
from tests.helpers import ResponseMock, exact, patch_method
from tests.test_integrations.test_keyless_entry.helpers import (
    default_reservation_response,
    default_reservation_series_response,
    default_seasonal_booking_response,
)

pytestmark = [
    pytest.mark.django_db,
]


def test_get_access_code__reservation() -> None:
    reservation = ReservationFactory.create(
        reservation_series=None,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_response(
        begin=reservation.begins_at.isoformat(),
        end=reservation.ends_at.isoformat(),
        access_code_valid_minutes_before=10,
        access_code_valid_minutes_after=5,
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=reservation)

    assert response == PindoraReservationInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
        access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
    )


@pytest.mark.parametrize(
    ("begins_at", "ends_at", "access_code_begins_at", "access_code_ends_at"),
    [
        pytest.param(
            "2026-03-29T04:00:00+03:00",
            "2026-03-29T05:00:00+03:00",
            "2026-03-29T02:30:00+02:00",
            "2026-03-29T05:15:00+03:00",
            id="begins before the spring change",
        ),
        pytest.param(
            "2026-03-29T01:00:00+02:00",
            "2026-03-29T02:50:00+02:00",
            "2026-03-29T00:30:00+02:00",
            "2026-03-29T04:05:00+03:00",
            id="ends after the spring change",
        ),
        pytest.param(
            "2026-10-25T03:15:00+02:00",
            "2026-10-25T04:00:00+02:00",
            "2026-10-25T03:45:00+03:00",
            "2026-10-25T04:15:00+02:00",
            id="begins in the first repeated autumn hour",
        ),
        pytest.param(
            "2026-10-25T02:00:00+03:00",
            "2026-10-25T03:50:00+03:00",
            "2026-10-25T01:30:00+03:00",
            "2026-10-25T03:05:00+02:00",
            id="ends in the second repeated autumn hour",
        ),
    ],
)
def test_get_access_code__reservation__validity_over_daylight_saving_time_change(
    begins_at: str,
    ends_at: str,
    access_code_begins_at: str,
    access_code_ends_at: str,
) -> None:
    reservation = ReservationFactory.create(
        reservation_series=None,
        begins_at=datetime.datetime.fromisoformat(begins_at),
        ends_at=datetime.datetime.fromisoformat(ends_at),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_response(
        begin=begins_at,
        end=ends_at,
        access_code_valid_minutes_before=30,
        access_code_valid_minutes_after=15,
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=reservation)

    assert response.access_code_begins_at.isoformat() == access_code_begins_at
    assert response.access_code_ends_at.isoformat() == access_code_ends_at


def test_get_access_code__reservation__in_series() -> None:
    series = ReservationSeriesFactory.create()
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_series_response(
        reservation_unit_id=str(series.reservation_unit.ext_uuid),
        reservation_unit_code_validity=[
            {
                "begin": reservation.begins_at.isoformat(),
                "end": reservation.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=reservation)

    assert response == PindoraReservationInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
        access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
    )


def test_get_access_code__reservation__in_series__pick_correct_reservation() -> None:
    series = ReservationSeriesFactory.create()
    reservation_1 = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )
    reservation_2 = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_series_response(
        reservation_unit_id=str(series.reservation_unit.ext_uuid),
        reservation_unit_code_validity=[
            {
                "begin": reservation_1.begins_at.isoformat(),
                "end": reservation_1.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
            {
                "begin": reservation_2.begins_at.isoformat(),
                "end": reservation_2.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=reservation_2)

    assert response == PindoraReservationInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_begins_at=reservation_2.begins_at - datetime.timedelta(minutes=10),
        access_code_ends_at=reservation_2.ends_at + datetime.timedelta(minutes=5),
    )


def test_get_access_code__reservation__in_series__pick_correct_reservation_in_repeated_autumn_hour() -> None:
    series = ReservationSeriesFactory.create()
    reservation_1 = ReservationFactory.create(
        reservation_series=series,
        begins_at=datetime.datetime(2026, 10, 25, 0, 0, tzinfo=datetime.UTC),
        ends_at=datetime.datetime(2026, 10, 25, 0, 30, tzinfo=datetime.UTC),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )
    reservation_2 = ReservationFactory.create(
        reservation_series=series,
        begins_at=datetime.datetime(2026, 10, 25, 1, 0, tzinfo=datetime.UTC),
        ends_at=datetime.datetime(2026, 10, 25, 1, 30, tzinfo=datetime.UTC),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_series_response(
        reservation_unit_id=str(series.reservation_unit.ext_uuid),
        reservation_unit_code_validity=[
            {
                "begin": "2026-10-25T03:00:00+03:00",
                "end": "2026-10-25T03:30:00+03:00",
                "access_code_valid_minutes_before": 0,
                "access_code_valid_minutes_after": 0,
            },
            {
                "begin": "2026-10-25T03:00:00+02:00",
                "end": "2026-10-25T03:30:00+02:00",
                "access_code_valid_minutes_before": 0,
                "access_code_valid_minutes_after": 0,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response_1 = PindoraService.get_access_code(obj=reservation_1)
        response_2 = PindoraService.get_access_code(obj=reservation_2)

    assert response_1.access_code_begins_at.isoformat() == "2026-10-25T03:00:00+03:00"
    assert response_1.access_code_ends_at.isoformat() == "2026-10-25T03:30:00+03:00"
    assert response_2.access_code_begins_at.isoformat() == "2026-10-25T03:00:00+02:00"
    assert response_2.access_code_ends_at.isoformat() == "2026-10-25T03:30:00+02:00"


def test_get_access_code__reservation__in_series__not_valid_for_reservation() -> None:
    series = ReservationSeriesFactory.create()
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_series_response(
        reservation_unit_id=str(series.reservation_unit.ext_uuid),
        reservation_unit_code_validity=[
            {
                "begin": local_datetime(2024, 1, 2, 12).isoformat(),
                "end": local_datetime(2024, 1, 2, 13).isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    msg = "Access code is not valid for this reservation"
    with (
        patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)),
        pytest.raises(PindoraAPIError, match=exact(msg)),
    ):
        PindoraService.get_access_code(obj=reservation)


def test_get_access_code__reservation__in_series__in_seasonal_booking() -> None:
    section = ApplicationSectionFactory.create()
    series = ReservationSeriesFactory.create(
        allocated_time_slot__reservation_unit_option__application_section=section,
    )
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_seasonal_booking_response(
        reservation_unit_code_validity=[
            {
                "reservation_unit_id": str(series.reservation_unit.ext_uuid),
                "begin": reservation.begins_at.isoformat(),
                "end": reservation.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=reservation)

    assert response == PindoraReservationInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
        access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
    )


def test_get_access_code__series() -> None:
    series = ReservationSeriesFactory.create()
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_reservation_series_response(
        reservation_unit_id=str(series.reservation_unit.ext_uuid),
        reservation_unit_code_validity=[
            {
                "begin": reservation.begins_at.isoformat(),
                "end": reservation.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=series)

    assert response == PindoraSeriesInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_validity=[
            PindoraValidityInfoData(
                reservation_id=reservation.pk,
                reservation_series_id=series.pk,
                access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
                access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
            )
        ],
    )


def test_get_access_code__series__in_seasonal_booking() -> None:
    section = ApplicationSectionFactory.create()
    series = ReservationSeriesFactory.create(
        allocated_time_slot__reservation_unit_option__application_section=section,
    )
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_seasonal_booking_response(
        reservation_unit_code_validity=[
            {
                "reservation_unit_id": str(series.reservation_unit.ext_uuid),
                "begin": reservation.begins_at.isoformat(),
                "end": reservation.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=series)

    assert response == PindoraSeriesInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_validity=[
            PindoraValidityInfoData(
                reservation_id=reservation.pk,
                reservation_series_id=series.pk,
                access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
                access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
            )
        ],
    )


def test_get_access_code__series__in_seasonal_booking__remove_other_series_values() -> None:
    section = ApplicationSectionFactory.create()

    series_1 = ReservationSeriesFactory.create(
        allocated_time_slot__reservation_unit_option__application_section=section,
    )
    reservation_1 = ReservationFactory.create(
        reservation_series=series_1,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    series_2 = ReservationSeriesFactory.create(
        allocated_time_slot__reservation_unit_option__application_section=section,
    )
    reservation_2 = ReservationFactory.create(
        reservation_series=series_2,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_seasonal_booking_response(
        reservation_unit_code_validity=[
            {
                "reservation_unit_id": str(series_1.reservation_unit.ext_uuid),
                "begin": reservation_1.begins_at.isoformat(),
                "end": reservation_1.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
            {
                "reservation_unit_id": str(series_2.reservation_unit.ext_uuid),
                "begin": reservation_2.begins_at.isoformat(),
                "end": reservation_2.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=series_1)

    assert response == PindoraSeriesInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_validity=[
            PindoraValidityInfoData(
                reservation_id=reservation_1.pk,
                reservation_series_id=series_1.pk,
                access_code_begins_at=reservation_1.begins_at - datetime.timedelta(minutes=10),
                access_code_ends_at=reservation_1.ends_at + datetime.timedelta(minutes=5),
            )
        ],
    )


def test_get_access_code__seasonal_booking() -> None:
    section = ApplicationSectionFactory.create()
    series = ReservationSeriesFactory.create(
        allocated_time_slot__reservation_unit_option__application_section=section,
    )
    reservation = ReservationFactory.create(
        reservation_series=series,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    data = default_seasonal_booking_response(
        reservation_unit_code_validity=[
            {
                "reservation_unit_id": str(series.reservation_unit.ext_uuid),
                "begin": reservation.begins_at.isoformat(),
                "end": reservation.ends_at.isoformat(),
                "access_code_valid_minutes_before": 10,
                "access_code_valid_minutes_after": 5,
            },
        ],
    )

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)):
        response = PindoraService.get_access_code(obj=section)

    assert response == PindoraSectionInfoData(
        access_code="13245#",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_validity=[
            PindoraValidityInfoData(
                reservation_id=reservation.pk,
                reservation_series_id=series.pk,
                access_code_begins_at=reservation.begins_at - datetime.timedelta(minutes=10),
                access_code_ends_at=reservation.ends_at + datetime.timedelta(minutes=5),
            )
        ],
    )


def test_get_access_code__invalid_target() -> None:
    unit = UnitFactory.build(name="foo")

    msg = "Invalid target: foo"
    with patch_method(PindoraClient.request) as patch, pytest.raises(PindoraClientError, match=exact(msg)):
        # The test passes an unsupported type on purpose.
        PindoraService.get_access_code(obj=unit)  # type: ignore[call-overload]

    assert patch.call_count == 0
