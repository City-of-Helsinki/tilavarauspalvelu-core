import uuid
from typing import TYPE_CHECKING

import pytest
import requests
from graphene_django_extensions.testing import parametrize_helper
from rest_framework.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_418_IM_A_TEAPOT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.integrations.keyless_entry.exceptions import (
    PindoraAPIError,
    PindoraBadRequestError,
    PindoraClientConfigurationError,
    PindoraNotFoundError,
    PindoraPermissionError,
    PindoraUnexpectedResponseError,
)
from tilavarauspalvelu.integrations.keyless_entry.typing import PindoraReservationUnitResponse
from utils.external_service.errors import ExternalServiceRequestError

from tests.factories import ReservationUnitFactory
from tests.helpers import ResponseMock, as_mock, exact, patch_method, use_retries
from tests.test_integrations.test_keyless_entry.helpers import ErrorParams, default_reservation_unit_response

if TYPE_CHECKING:
    from pytest_django import Settings


def test_pindora_client__get_reservation_unit(settings: Settings) -> None:
    reservation_unit = ReservationUnitFactory.build()

    data = default_reservation_unit_response()

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        response = PindoraClient.get_reservation_unit(reservation_unit)

    assert response == PindoraReservationUnitResponse(
        reservation_unit_id=uuid.UUID(data["reservation_unit_id"]),
        name="foo",
        keypad_url="https://example.com",
    )

    assert patch.call_args.kwargs["method"] == "get"
    assert patch.call_args.kwargs["url"] == f"{settings.PINDORA_API_URL}/reservation-unit/{reservation_unit.ext_uuid}"


def test_pindora_client__get_reservation_unit__uses_cached_response() -> None:
    reservation_unit = ReservationUnitFactory.build()

    data = default_reservation_unit_response()

    with patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data)) as patch:
        first_response = PindoraClient.get_reservation_unit(reservation_unit)
        second_response = PindoraClient.get_reservation_unit(reservation_unit)

    assert patch.call_count == 1
    assert second_response == first_response


def test_pindora_client__get_reservation_unit__missing_api_key(settings: Settings) -> None:
    settings.PINDORA_API_KEY = ""

    reservation_unit = ReservationUnitFactory.build()

    msg = "'PINDORA_API_KEY' setting must to be configured for Pindora client to work."
    with pytest.raises(PindoraClientConfigurationError, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)


def test_pindora_client__get_reservation_unit__missing_api_url(settings: Settings) -> None:
    settings.PINDORA_API_URL = ""

    reservation_unit = ReservationUnitFactory.build()

    msg = "'PINDORA_API_URL' setting must to be configured for Pindora client to work."
    with pytest.raises(PindoraClientConfigurationError, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)


@use_retries(attempts=3)
def test_pindora_client__get_reservation_unit__fails_all_retries() -> None:
    reservation_unit = ReservationUnitFactory.build()

    patch = patch_method(PindoraClient.request, side_effect=requests.ConnectionError("timeout"))

    with patch as magic_mock, pytest.raises(requests.ConnectionError, match=exact("timeout")):
        PindoraClient.get_reservation_unit(reservation_unit)

    assert magic_mock.call_count == 3


@use_retries(attempts=3)
def test_pindora_client__get_reservation_unit__retry_on_500() -> None:
    reservation_unit = ReservationUnitFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_500_INTERNAL_SERVER_ERROR))

    msg = "GET request to PINDORA (http://example.com) failed with status 500."
    with patch as magic_mock, pytest.raises(ExternalServiceRequestError, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)

    assert magic_mock.call_count == 3


@use_retries(attempts=3)
def test_pindora_client__get_reservation_unit__succeeds_after_retry() -> None:
    reservation_unit = ReservationUnitFactory.build()

    data = default_reservation_unit_response()

    patch = patch_method(
        PindoraClient.request,
        side_effect=[
            requests.ConnectionError("timeout"),
            ResponseMock(status_code=HTTP_500_INTERNAL_SERVER_ERROR),
            ResponseMock(json_data=data),
        ],
    )

    with patch as magic_mock:
        response = PindoraClient.get_reservation_unit(reservation_unit)

    assert response["name"] == "foo"
    assert magic_mock.call_count == 3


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
            error_msg="Reservation unit '<uuid>' not found from Pindora.",
        ),
        "non 200": ErrorParams(
            status_code=HTTP_418_IM_A_TEAPOT,
            exception=PindoraUnexpectedResponseError,
            error_msg="Unexpected response from Pindora when fetching reservation unit '<uuid>': [418] error text",
        ),
    })
)
def test_pindora_client__get_reservation_unit__errors(
    status_code: int, exception: type[Exception], error_msg: str
) -> None:
    reservation_unit = ReservationUnitFactory.build()

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(status_code=status_code, text="error text"))

    msg = error_msg.replace("<uuid>", str(reservation_unit.ext_uuid))
    with patch, pytest.raises(exception, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)


def test_pindora_client__get_reservation_unit__missing_key() -> None:
    reservation_unit = ReservationUnitFactory.build()

    data = default_reservation_unit_response()
    data.pop("reservation_unit_id")

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    msg = "Missing key in reservation unit response from Pindora: 'reservation_unit_id'"
    with patch, pytest.raises(PindoraAPIError, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)


def test_pindora_client__get_reservation_unit__invalid_data() -> None:
    reservation_unit = ReservationUnitFactory.build()

    data = default_reservation_unit_response(reservation_unit_id="not-a-uuid")

    patch = patch_method(PindoraClient.request, return_value=ResponseMock(json_data=data))

    msg = "Invalid value in reservation unit response from Pindora: badly formed hexadecimal UUID string"
    with patch, pytest.raises(PindoraAPIError, match=exact(msg)):
        PindoraClient.get_reservation_unit(reservation_unit)


@patch_method(PindoraClient.request)
@pytest.mark.django_db
def test_pindora_client__get_reservation_unit__pindora_mock(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    reservation_unit = ReservationUnitFactory.create(name="Test Reservation Unit")

    response = PindoraClient.get_reservation_unit(reservation_unit)

    assert response == PindoraReservationUnitResponse(
        reservation_unit_id=reservation_unit.ext_uuid,
        name="Test Reservation Unit",
        keypad_url="",
    )

    assert as_mock(PindoraClient.request).call_count == 0


@patch_method(PindoraClient.request)
@pytest.mark.django_db
def test_pindora_client__get_reservation_unit__pindora_mock__not_found(settings: Settings) -> None:
    settings.PINDORA_MOCK_ENABLED = True

    ext_uuid = uuid.uuid4()
    msg = f"Reservation unit '{ext_uuid}' not found from Pindora."
    with pytest.raises(PindoraNotFoundError, match=exact(msg)):
        PindoraClient.get_reservation_unit(ext_uuid)

    assert as_mock(PindoraClient.request).call_count == 0
