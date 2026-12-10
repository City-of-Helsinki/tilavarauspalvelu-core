import pytest
import requests

from tilavarauspalvelu.integrations.tprek.tprek_api_client import TprekAPIClient
from utils.date_utils import local_datetime
from utils.external_service.errors import ExternalServiceRequestError

from tests.helpers import ResponseMock, as_mock, exact, patch_method, use_retries
from tests.test_integrations.test_tprek.helpers import SINGLE_TPREK_UNIT_JSON

# ── Request errors ──


@patch_method(TprekAPIClient.request)
def test_TprekAPIClient__get__raises_for_client_error() -> None:
    url = "https://tprek.test/resource/"
    response = requests.Response()
    response.status_code = 400
    response._content = b"bad request"
    response.url = url
    response.request = requests.Request("GET", url).prepare()

    as_mock(TprekAPIClient.request).return_value = response

    msg = "GET request to TPREK (https://tprek.test/resource/) failed with status 400."
    with pytest.raises(ExternalServiceRequestError, match=exact(msg)) as exc_info:
        TprekAPIClient.get(url=url)

    assert exc_info.value.response_text == "bad request"


@use_retries(attempts=3)
@patch_method(TprekAPIClient.request)
def test_TprekAPIClient__get__raises_for_server_error_after_retries() -> None:
    url = "https://tprek.test/resource/"
    response = requests.Response()
    response.status_code = 503
    response._content = b"service unavailable"
    response.url = url
    response.request = requests.Request("GET", url).prepare()
    as_mock(TprekAPIClient.request).return_value = response

    msg = f"GET request to TPREK ({url}) failed with status 503."
    with pytest.raises(ExternalServiceRequestError, match=exact(msg)) as exc_info:
        TprekAPIClient.get(url=url)

    assert as_mock(TprekAPIClient.request).call_count == 3
    assert exc_info.value.response_text == "service unavailable"


@patch_method(
    TprekAPIClient.get,
    return_value=ResponseMock(
        status_code=200,
        json_data=SINGLE_TPREK_UNIT_JSON,
    ),
)
def test_TprekAPIClient__get_unit() -> None:
    unit_data, location_data = TprekAPIClient.get_unit(unit_tprek_id="999")

    assert unit_data is not None
    assert unit_data.tprek_id == "999"
    assert unit_data.name == "Test Unit"
    assert unit_data.name_fi == "Test Unit"
    assert unit_data.name_en is None
    assert unit_data.name_sv == "Test Unit Swedish"
    assert unit_data.description_fi == "this is a description"
    assert unit_data.short_description_fi == "this is a short description"
    assert unit_data.web_page == "https://www.example.fi"
    assert unit_data.email == "email@example.fi"
    assert unit_data.phone == "+358 1 234 45678, +358 9 876 54321"
    assert unit_data.tprek_department_id == "test-department-id"
    assert unit_data.tprek_last_modified == local_datetime(2023, 5, 10, 8, 9, 0)

    assert location_data is not None
    assert location_data.address_street == "Teststreet 1"
    assert location_data.address_street_fi == "Teststreet 1"
    assert location_data.address_street_en == "Teststreet 1"
    assert location_data.address_street_sv == "Testvägen 1"
    assert location_data.address_zip == "00002"
    assert location_data.address_city == "Helsinki"
    assert location_data.address_city_fi == "Helsinki"
    assert location_data.address_city_en == "Helsinki"
    assert location_data.address_city_sv == "Helsingfors"

    assert location_data.coordinates is not None
    assert location_data.coordinates.x == 24.654321
    assert location_data.coordinates.y == 78.123456


@patch_method(
    TprekAPIClient.get,
    return_value=ResponseMock(
        status_code=200,
        json_data={**SINGLE_TPREK_UNIT_JSON, "modified_time": "2023-05-10T05:09:00+00:00"},
    ),
)
def test_TprekAPIClient__get_unit__modified_time_with_offset() -> None:
    unit_data, _ = TprekAPIClient.get_unit(unit_tprek_id="999")

    assert unit_data is not None
    assert unit_data.tprek_last_modified == local_datetime(2023, 5, 10, 8, 9, 0)


@patch_method(TprekAPIClient.get)
@patch_method(TprekAPIClient.response_json, return_value=None)
def test_TprekAPIClient__nonexistent_unit() -> None:
    unit_data, location_data = TprekAPIClient.get_unit(unit_tprek_id="999")
    assert unit_data is None
    assert location_data is None
