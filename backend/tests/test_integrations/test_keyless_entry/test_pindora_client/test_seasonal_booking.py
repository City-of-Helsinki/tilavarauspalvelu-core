import uuid
from typing import TYPE_CHECKING

import pytest
import requests
from graphene_django_extensions.testing import parametrize_helper
from rest_framework.status import (
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
    HTTP_418_IM_A_TEAPOT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from whenever import Instant

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice, ReservationTypeChoice
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.integrations.keyless_entry.exceptions import (
    PindoraAPIError,
    PindoraBadRequestError,
    PindoraConflictError,
    PindoraNotFoundError,
    PindoraPermissionError,
    PindoraUnexpectedResponseError,
)
from tilavarauspalvelu.integrations.keyless_entry.typing import (
    PindoraAccessCodeModifyResponse,
    PindoraSeasonalBookingAccessCodeValidity,
    PindoraSeasonalBookingResponse,
)
from utils.date_utils import local_datetime, local_iso_format
from utils.external_service.errors import ExternalServiceRequestError

from tests.factories import (
    AllocatedTimeSlotFactory,
    ApplicationSectionFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    ReservationUnitOptionFactory,
)
from tests.helpers import ResponseMock, as_mock, exact, freeze_time, patch_method, use_retries
from tests.test_integrations.test_keyless_entry.helpers import (
    ErrorParams,
    default_access_code_modify_response,
    default_seasonal_booking_response,
)

if TYPE_CHECKING:
    from pytest_django import Settings


def test_pindora_client__get_seasonal_booking(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.build()

    data = default_seasonal_booking_response()

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        response = PindoraClient.get_seasonal_booking(application_section)

    assert response == PindoraSeasonalBookingResponse(
        access_code="13245#",
        access_code_keypad_url="https://keypad.test.ovaa.fi/hel/list/kannelmaen_leikkipuisto",
        access_code_phone_number="+358407089833",
        access_code_sms_number="+358407089834",
        access_code_sms_message="a13245",
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=uuid.UUID(data["reservation_unit_code_validity"][0]["reservation_unit_id"]),
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2022, 1, 1, 12)),
                end=Instant(local_datetime(2022, 1, 1, 14)),
            ),
        ],
    )

    assert patch.call_args.kwargs["method"] == "get"
    assert (
        patch.call_args.kwargs["url"] == f"{settings.PINDORA_API_URL}/seasonal-booking/{application_section.ext_uuid}"
    )


def test_pindora_client__get_seasonal_booking__missing_key() -> None:
    application_section = ApplicationSectionFactory.build()

    data = default_seasonal_booking_response()
    data.pop("access_code")

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    msg = "Missing key in seasonal booking response from Pindora: 'access_code'"
    with patch, pytest.raises(PindoraAPIError, match=exact(msg)):
        PindoraClient.get_seasonal_booking(application_section)


def test_pindora_client__get_seasonal_booking__invalid_data() -> None:
    application_section = ApplicationSectionFactory.build()

    data = default_seasonal_booking_response()
    data["reservation_unit_code_validity"][0]["reservation_unit_id"] = "not-a-uuid"

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    msg = "Invalid value in seasonal booking response from Pindora: badly formed hexadecimal UUID string"
    with patch, pytest.raises(PindoraAPIError, match=exact(msg)):
        PindoraClient.get_seasonal_booking(application_section)


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 200": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg="Unexpected response from Pindora when fetching seasonal booking '<uuid>': [418] error text",
        ),
    })
)
def test_pindora_client__get_seasonal_booking__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.get_seasonal_booking(application_section)


@use_retries(attempts=3)
def test_pindora_client__get_seasonal_booking__fails_all_retries() -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, side_effect=requests.ConnectionError("timeout"))

    with patch as magic_mock, pytest.raises(requests.ConnectionError, match=exact("timeout")):
        PindoraClient.get_seasonal_booking(application_section)

    assert magic_mock.call_count == 3


@use_retries(attempts=3)
def test_pindora_client__get_seasonal_booking__retry_on_500() -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_500_INTERNAL_SERVER_ERROR))

    msg = "GET request to PINDORA (http://example.com) failed with status 500."
    with patch as magic_mock, pytest.raises(ExternalServiceRequestError, match=exact(msg)):
        PindoraClient.get_seasonal_booking(application_section)

    assert magic_mock.call_count == 3


@use_retries(attempts=3)
def test_pindora_client__get_seasonal_booking__succeeds_after_retry() -> None:
    application_section = ApplicationSectionFactory.build()

    data = default_seasonal_booking_response()

    patch = patch_method(
        PindoraClient.request,
        side_effect=[
            requests.ConnectionError("timeout"),
            ResponseMock(status_code=HTTP_500_INTERNAL_SERVER_ERROR),
            ResponseMock(json_data=data),
        ],
    )

    with patch as magic_mock:
        response = PindoraClient.get_seasonal_booking(application_section)

    assert response["access_code"] == "13245#"
    assert magic_mock.call_count == 3


@pytest.mark.django_db
@pytest.mark.parametrize("is_active", [True, False])
def test_pindora_client__create_seasonal_booking(settings: Settings, is_active: bool) -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    reservation = ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    data = default_seasonal_booking_response(access_code_is_active=is_active)

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        response = PindoraClient.create_seasonal_booking(application_section, is_active=is_active)

    assert response["access_code"] == "13245#"
    assert response["access_code_is_active"] is is_active

    assert patch.call_args.kwargs["method"] == "post"
    assert patch.call_args.kwargs["url"] == f"{settings.PINDORA_API_URL}/seasonal-booking"
    assert patch.call_args.kwargs["json"] == {
        "seasonal_booking_id": str(application_section.ext_uuid),
        "series": [
            {
                "reservation_unit_id": str(reservation_series.reservation_unit.ext_uuid),
                "begin": local_iso_format(reservation.begins_at),
                "end": local_iso_format(reservation.ends_at),
            },
        ],
        "is_active": is_active,
    }


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "409": ErrorParams(
            status_code=HTTP_409_CONFLICT,
            exception=PindoraConflictError,
            error_msg="Seasonal booking '<uuid>' already exists in Pindora.",
        ),
        "non 200": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg="Unexpected response from Pindora when creating seasonal booking '<uuid>': [418] error text",
        ),
    })
)
@pytest.mark.django_db
def test_pindora_client__create_seasonal_booking__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.create_seasonal_booking(application_section)


@pytest.mark.django_db
def test_pindora_client__create_seasonal_booking__no_reservations() -> None:
    application_section = ApplicationSectionFactory.create()

    data = default_seasonal_booking_response()
    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    with patch as mock:
        PindoraClient.create_seasonal_booking(application_section)

    assert mock.call_args.kwargs["json"]["series"] == []


@pytest.mark.django_db
def test_pindora_client__create_seasonal_booking__no_confirmed_reservations() -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.DENIED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    data = default_seasonal_booking_response()
    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    with patch as mock:
        PindoraClient.create_seasonal_booking(application_section)

    assert mock.call_args.kwargs["json"]["series"] == []


@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    reservation = ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    data = default_access_code_modify_response()

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        response = PindoraClient.reschedule_seasonal_booking(application_section)

    assert response == PindoraAccessCodeModifyResponse(
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
    )

    assert patch.call_args.kwargs["method"] == "put"
    assert (
        patch.call_args.kwargs["url"]
        == f"{settings.PINDORA_API_URL}/seasonal-booking/reschedule/{application_section.ext_uuid}"
    )
    assert patch.call_args.kwargs["json"] == {
        "series": [
            {
                "reservation_unit_id": str(reservation_series.reservation_unit.ext_uuid),
                "begin": local_iso_format(reservation.begins_at),
                "end": local_iso_format(reservation.ends_at),
            },
        ],
    }


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 200": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg="Unexpected response from Pindora when rescheduling seasonal booking '<uuid>': [418] error text",
        ),
    })
)
@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.reschedule_seasonal_booking(application_section)


@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking__no_reservations() -> None:
    application_section = ApplicationSectionFactory.create()

    data = default_access_code_modify_response()
    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    with patch as mock:
        PindoraClient.reschedule_seasonal_booking(application_section)

    assert mock.call_args.kwargs["json"]["series"] == []


@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking__no_confirmed_reservations() -> None:
    application_section = ApplicationSectionFactory.create()
    reservation_unit_option = ReservationUnitOptionFactory.create(application_section=application_section)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option=reservation_unit_option)
    reservation_series = ReservationSeriesFactory.create(allocated_time_slot=allocation)

    ReservationFactory.create(
        reservation_series=reservation_series,
        created_at=local_datetime(),
        user=application_section.application.user,
        state=ReservationStateChoice.DENIED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
    )

    data = default_access_code_modify_response()
    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    with patch as mock:
        PindoraClient.reschedule_seasonal_booking(application_section)

    assert mock.call_args.kwargs["json"]["series"] == []


def test_pindora_client__delete_seasonal_booking(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.build()

    with patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_204_NO_CONTENT)) as patch:
        PindoraClient.delete_seasonal_booking(application_section)

    assert patch.call_args.kwargs["method"] == "delete"
    assert (
        patch.call_args.kwargs["url"] == f"{settings.PINDORA_API_URL}/seasonal-booking/{application_section.ext_uuid}"
    )


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 204": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg="Unexpected response from Pindora when deleting seasonal booking '<uuid>': [418] error text",
        ),
    })
)
def test_pindora_client__delete_seasonal_booking__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.delete_seasonal_booking(application_section)


def test_pindora_client__change_seasonal_booking_access_code(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.build()

    data = default_access_code_modify_response()

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        response = PindoraClient.change_seasonal_booking_access_code(application_section)

    assert response == PindoraAccessCodeModifyResponse(
        access_code_generated_at=local_datetime(2022, 1, 1),
        access_code_is_active=True,
    )

    assert patch.call_args.kwargs["method"] == "put"
    assert (
        patch.call_args.kwargs["url"]
        == f"{settings.PINDORA_API_URL}/seasonal-booking/change-access-code/{application_section.ext_uuid}"
    )


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 200": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg=(
                "Unexpected response from Pindora when changing access code for seasonal booking "
                "'<uuid>': [418] error text"
            ),
        ),
    })
)
def test_pindora_client__change_seasonal_booking_access_code__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.change_seasonal_booking_access_code(application_section)


def test_pindora_client__activate_seasonal_booking_access_code(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.build()

    with patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_204_NO_CONTENT)) as patch:
        PindoraClient.activate_seasonal_booking_access_code(application_section)

    assert patch.call_args.kwargs["method"] == "put"
    assert (
        patch.call_args.kwargs["url"]
        == f"{settings.PINDORA_API_URL}/seasonal-booking/activate/{application_section.ext_uuid}"
    )


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 204": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg=(
                "Unexpected response from Pindora when activating access code for seasonal booking "
                "'<uuid>': [418] error text"
            ),
        ),
    })
)
def test_pindora_client__activate_seasonal_booking_access_code__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.activate_seasonal_booking_access_code(application_section)


def test_pindora_client__deactivate_seasonal_booking_access_code(settings: Settings) -> None:
    application_section = ApplicationSectionFactory.build()

    with patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_204_NO_CONTENT)) as patch:
        PindoraClient.deactivate_seasonal_booking_access_code(application_section)

    assert patch.call_args.kwargs["method"] == "put"
    assert (
        patch.call_args.kwargs["url"]
        == f"{settings.PINDORA_API_URL}/seasonal-booking/deactivate/{application_section.ext_uuid}"
    )


@pytest.mark.parametrize(
    **parametrize_helper({
        "400": ErrorParams(
            status_code=HTTP_400_BAD_REQUEST,
            exception=PindoraBadRequestError,
            error_msg="Invalid Pindora API request: error text.",
        ),
        "403": ErrorParams(
            status_code=HTTP_403_FORBIDDEN,
            exception=PindoraPermissionError,
            error_msg="Pindora API key is invalid.",
        ),
        "404": ErrorParams(
            status_code=HTTP_404_NOT_FOUND,
            exception=PindoraNotFoundError,
            error_msg="Seasonal booking '<uuid>' not found from Pindora.",
        ),
        "non 204": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg=(
                "Unexpected response from Pindora when deactivating access code for seasonal booking "
                "'<uuid>': [418] error text"
            ),
        ),
    })
)
def test_pindora_client__deactivate_seasonal_booking_access_code__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    application_section = ApplicationSectionFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(application_section.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.deactivate_seasonal_booking_access_code(application_section)


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__get_seasonal_booking__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    response = PindoraClient.get_seasonal_booking(section)

    assert response == section_data

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__get_seasonal_booking__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.get_seasonal_booking(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@patch_method(PindoraClient._mock_create_access_code, return_value="12345")
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__create_seasonal_booking__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    response = PindoraClient.create_seasonal_booking(section)

    assert reservation.reservation_series is not None
    assert response == PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__create_seasonal_booking__pindora_mock__already_exists(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    msg = f"Seasonal booking '{section.ext_uuid}' already exists in Pindora."
    with pytest.raises(PindoraConflictError, match=exact(msg)):
        PindoraClient.create_seasonal_booking(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 10)),
                end=Instant(local_datetime(2024, 1, 1, 11)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    response = PindoraClient.reschedule_seasonal_booking(section)

    assert response == PindoraAccessCodeModifyResponse(
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
    )

    cached_response = PindoraClient._get_cached_seasonal_booking_response(ext_uuid=section.ext_uuid)

    assert cached_response is not None
    assert cached_response["reservation_unit_code_validity"] == [
        PindoraSeasonalBookingAccessCodeValidity(
            reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
            access_code_valid_minutes_before=0,
            access_code_valid_minutes_after=0,
            begin=Instant(local_datetime(2024, 1, 1, 12)),
            end=Instant(local_datetime(2024, 1, 1, 13)),
        )
    ]

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__reschedule_seasonal_booking__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.reschedule_seasonal_booking(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@patch_method(PindoraClient._mock_create_access_code, return_value="54321")
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__change_seasonal_booking_access_code__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(2024, 1, 1, 10),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    response = PindoraClient.change_seasonal_booking_access_code(section)

    assert response == PindoraAccessCodeModifyResponse(
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
    )

    cached_response = PindoraClient._get_cached_seasonal_booking_response(ext_uuid=section.ext_uuid)

    assert cached_response is not None
    assert cached_response["access_code"] == "54321"
    assert cached_response["access_code_generated_at"] == local_datetime()

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__change_seasonal_booking_access_code__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.change_seasonal_booking_access_code(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__activate_seasonal_booking_access_code__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    PindoraClient.activate_seasonal_booking_access_code(section)

    cached_response = PindoraClient._get_cached_seasonal_booking_response(ext_uuid=section.ext_uuid)

    assert cached_response is not None
    assert cached_response["access_code_is_active"] is True

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__activate_seasonal_booking_access_code__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.activate_seasonal_booking_access_code(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__deactivate_seasonal_booking_access_code__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    PindoraClient.deactivate_seasonal_booking_access_code(section)

    cached_response = PindoraClient._get_cached_seasonal_booking_response(ext_uuid=section.ext_uuid)

    assert cached_response is not None
    assert cached_response["access_code_is_active"] is False

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__deactivate_seasonal_booking_access_code__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.deactivate_seasonal_booking_access_code(section)

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__delete_seasonal_booking__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    reservation = ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    assert reservation.reservation_series is not None
    section_data = PindoraSeasonalBookingResponse(
        access_code="12345",
        access_code_keypad_url="",
        access_code_phone_number="",
        access_code_sms_number="",
        access_code_sms_message="",
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=reservation.reservation_series.reservation_unit.ext_uuid,
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
                begin=Instant(local_datetime(2024, 1, 1, 12)),
                end=Instant(local_datetime(2024, 1, 1, 13)),
            )
        ],
    )

    PindoraClient._cache_seasonal_booking_response(section_data, ext_uuid=section.ext_uuid)

    PindoraClient.delete_seasonal_booking(section)

    cached_response = PindoraClient._get_cached_seasonal_booking_response(ext_uuid=section.ext_uuid)

    assert cached_response is None

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.django_db
def test_pindora_client__delete_seasonal_booking__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    section = ApplicationSectionFactory.create()
    ReservationFactory.create(
        access_type=AccessType.ACCESS_CODE,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 13),
        created_at=local_datetime(),
        reservation_series__allocated_time_slot__reservation_unit_option__application_section=section,
    )

    msg = f"Seasonal booking '{section.ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.delete_seasonal_booking(section)

    assert as_mock(PindoraClient.request).call_count == 0
