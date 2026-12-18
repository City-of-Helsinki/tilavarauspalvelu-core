import datetime
from typing import TYPE_CHECKING

import freezegun
import pytest
from django.conf import settings

from tilavarauspalvelu.constants import NEVER_ANY_OPENING_HOURS_HASH
from tilavarauspalvelu.exceptions import HaukiAPIError
from tilavarauspalvelu.integrations.opening_hours.hauki_api_client import HaukiAPIClient
from tilavarauspalvelu.integrations.opening_hours.hauki_resource_hash_updater import HaukiResourceHashUpdater
from tilavarauspalvelu.integrations.opening_hours.reservable_time_span_client import ReservableTimeSpanClient
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import ReservableTimeSpan
from utils.date_utils import local_date, local_datetime
from utils.external_service.errors import ExternalServiceRequestError

from tests.factories import OriginHaukiResourceFactory, ReservableTimeSpanFactory
from tests.helpers import ResponseMock, as_mock, patch_method, use_retries

if TYPE_CHECKING:
    from tilavarauspalvelu.models import OriginHaukiResource, ReservationUnit

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test__HaukiResourceHashUpdater__init__no_params(reservation_unit: ReservationUnit) -> None:
    hash_updater = HaukiResourceHashUpdater()

    assert list(hash_updater.hauki_resource_ids) == [
        reservation_unit.unit.origin_hauki_resource_id,
        reservation_unit.origin_hauki_resource_id,
    ]


def test__HaukiResourceHashUpdater__init__pass_resource_ids() -> None:
    hash_updater = HaukiResourceHashUpdater([1, 2, 3])

    assert hash_updater.hauki_resource_ids == [1, 2, 3]


def test__HaukiResourceHashUpdater__init__pass_empty_list() -> None:
    hash_updater = HaukiResourceHashUpdater([])

    assert hash_updater.hauki_resource_ids == []


@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__no_initial_hash() -> None:
    origin_hauki_resource: OriginHaukiResource = OriginHaukiResourceFactory.create(
        id=999,
        opening_hours_hash="",
        latest_fetched_date=None,
    )

    as_mock(HaukiAPIClient._get_resources).return_value = {"results": [{"id": 999, "date_periods_hash": "OLD"}]}

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    origin_hauki_resource.refresh_from_db()
    assert origin_hauki_resource.opening_hours_hash == "OLD"  # Hash is updated to a new one
    assert origin_hauki_resource.latest_fetched_date is None  # Not set, as ReservableTimeSpanClient.run is mocked
    assert as_mock(ReservableTimeSpanClient.run).call_count == 1


@freezegun.freeze_time("2020-01-01 08:00:00")
@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__handle_existing_reservable_time_spans() -> None:
    origin_hauki_resource: OriginHaukiResource = OriginHaukiResourceFactory.create(
        id=999,
        opening_hours_hash="OLD",
        latest_fetched_date=datetime.date(2019, 12, 31),  # in the past
    )

    as_mock(HaukiAPIClient._get_resources).return_value = {"results": [{"id": 999, "date_periods_hash": "UPDATED"}]}

    # In the past: Should be kept as is
    rts1 = ReservableTimeSpanFactory.create(
        resource=origin_hauki_resource,
        start_datetime=local_datetime(2019, 12, 1, 10),
        end_datetime=local_datetime(2019, 12, 31, 20),
    )
    # Overlaps with the cutoff date: should be shortened to cutoff date
    rts2 = ReservableTimeSpanFactory.create(
        resource=origin_hauki_resource,
        start_datetime=local_datetime(2019, 12, 31, 10),
        end_datetime=local_datetime(2020, 1, 1, 20),
    )
    # In the future: should be deleted
    rts3 = ReservableTimeSpanFactory.create(
        resource=origin_hauki_resource,
        start_datetime=local_datetime(2020, 1, 1, 10),
        end_datetime=local_datetime(2020, 2, 1, 20),
    )

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    # Hash is updated
    origin_hauki_resource.refresh_from_db()
    assert origin_hauki_resource.opening_hours_hash == "UPDATED"
    assert origin_hauki_resource.latest_fetched_date is None  # Not set, as ReservableTimeSpanClient.run is mocked

    # All future reservable time spans are deleted
    existing_ids = ReservableTimeSpan.objects.values_list("id", flat=True)
    assert rts1.id in existing_ids
    assert rts2.id in existing_ids
    assert rts3.id not in existing_ids

    # The existing reservable time span is shortened to the cutoff DATE (not time)
    rts2.refresh_from_db()
    assert rts2.start_datetime == local_datetime(2019, 12, 31, 10)
    assert rts2.end_datetime == local_datetime(2020, 1, 1, 0)

    assert hash_updater.resources_updated == [origin_hauki_resource]
    assert (
        as_mock(ReservableTimeSpanClient.run).call_count == 1
    )  # Tried to create time spans for the resource from Hauki API


@freezegun.freeze_time("2020-01-01")
@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__process_single_hauki_resource__hash_unchanged__no_latest_fetched_date() -> None:
    hauki_resource = OriginHaukiResourceFactory.create(id=999, opening_hours_hash="OLD", latest_fetched_date=None)

    # Hash not changed, but has no latest_fetched_date so it should be updated
    as_mock(HaukiAPIClient._get_resources).return_value = {"results": [{"id": 999, "date_periods_hash": "OLD"}]}

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    assert hash_updater.resources_updated == [hauki_resource]
    assert as_mock(ReservableTimeSpanClient.run).call_count == 1


@freezegun.freeze_time("2020-01-01")
@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__process_single_hauki_resource__hash_unchanged__latest_fetched_date_is_stale() -> (
    None
):
    hauki_resource = OriginHaukiResourceFactory.create(
        id=999, opening_hours_hash="OLD", latest_fetched_date=local_date()
    )

    # Hash not changed, but latest_fetched_date is early enough to warrant an update
    as_mock(HaukiAPIClient._get_resources).return_value = {"results": [{"id": 999, "date_periods_hash": "OLD"}]}

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    assert hash_updater.resources_updated == [hauki_resource]
    assert as_mock(ReservableTimeSpanClient.run).call_count == 1


@freezegun.freeze_time("2020-01-01")
@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__process_single_resource__hash_unchanged__latest_fetched_date_is_up_to_date() -> (
    None
):
    cutoff_date = local_date() + datetime.timedelta(days=settings.HAUKI_DAYS_TO_FETCH + 1)  # Late enough to not update

    OriginHaukiResourceFactory.create(id=999, opening_hours_hash="OLD", latest_fetched_date=cutoff_date)

    # Hash not changed and latest_fetched_date late enough to not warrant an update
    as_mock(HaukiAPIClient._get_resources).return_value = {"results": [{"id": 999, "date_periods_hash": "OLD"}]}

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    assert hash_updater.resources_updated == []
    assert as_mock(ReservableTimeSpanClient.run).call_count == 0


@freezegun.freeze_time("2020-01-01")
@patch_method(HaukiAPIClient._get_resources)
@patch_method(ReservableTimeSpanClient.run, return_value=[])
def test__HaukiResourceHashUpdater__process_single_hauki_resource__hash_updated__never_any_opening_hours_hash() -> None:
    hauki_resource = OriginHaukiResourceFactory.create(id=999, opening_hours_hash="OLD", latest_fetched_date=None)

    # Hash is updated, but is known to not have hours
    as_mock(HaukiAPIClient._get_resources).return_value = {
        "results": [{"id": 999, "date_periods_hash": NEVER_ANY_OPENING_HOURS_HASH}]
    }

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    assert hash_updater.resources_updated == [hauki_resource]
    assert (
        as_mock(ReservableTimeSpanClient.run).call_count == 0
    )  # Not called, due to hash being known to not have hours


@freezegun.freeze_time("2020-01-01")
@patch_method(HaukiAPIClient.get)
@patch_method(SentryLogger.log_exception)
def test__HaukiResourceHashUpdater__failing_resource_does_not_stop_other_resources() -> None:
    failing_resource = OriginHaukiResourceFactory.create(id=998, opening_hours_hash="OLD", latest_fetched_date=None)
    working_resource = OriginHaukiResourceFactory.create(id=999, opening_hours_hash="OLD", latest_fetched_date=None)

    as_mock(HaukiAPIClient.get).side_effect = [
        ResponseMock(
            status_code=200,
            json_data={
                "results": [
                    {"id": 998, "date_periods_hash": "UPDATED"},
                    {"id": 999, "date_periods_hash": "UPDATED"},
                ],
            },
        ),
        ResponseMock(status_code=404, json_data={"detail": "Not found."}),
        ResponseMock(
            status_code=200,
            json_data={"count": 1, "results": [{"resource": {"timezone": "Europe/Helsinki"}, "opening_hours": []}]},
        ),
    ]

    hash_updater = HaukiResourceHashUpdater()
    hash_updater.run()

    failing_resource.refresh_from_db()
    assert failing_resource.opening_hours_hash == "OLD"
    assert failing_resource.latest_fetched_date is None

    working_resource.refresh_from_db()
    assert working_resource.opening_hours_hash == "UPDATED"
    assert working_resource.latest_fetched_date == datetime.date(2021, 12, 31)

    assert hash_updater.resources_updated == [working_resource]

    assert as_mock(SentryLogger.log_exception).call_count == 1
    error = as_mock(SentryLogger.log_exception).call_args.args[0]
    assert isinstance(error, HaukiAPIError)
    assert str(error) == "Hauki API returned status 404 for opening hours of '998'."
    assert as_mock(SentryLogger.log_exception).call_args.kwargs == {"details": "Hauki resource: 998"}


@freezegun.freeze_time("2020-01-01")
@use_retries(attempts=3)
@patch_method(
    HaukiAPIClient.request,
    side_effect=[
        ResponseMock(
            status_code=200,
            json_data={"results": [{"id": 998, "date_periods_hash": "UPDATED"}]},
        ),
        ResponseMock(status_code=503, text="service unavailable"),
        ResponseMock(status_code=503, text="service unavailable"),
        ResponseMock(status_code=503, text="service unavailable"),
    ],
)
@patch_method(SentryLogger.log_message)
@patch_method(SentryLogger.log_exception)
def test__HaukiResourceHashUpdater__reports_opening_hours_request_once() -> None:
    OriginHaukiResourceFactory.create(id=998, opening_hours_hash="OLD")

    HaukiResourceHashUpdater([998]).run()

    assert as_mock(HaukiAPIClient.request).call_count == 4
    assert as_mock(SentryLogger.log_message).call_count == 0
    assert as_mock(SentryLogger.log_exception).call_count == 1
    error = as_mock(SentryLogger.log_exception).call_args.args[0]
    assert isinstance(error, ExternalServiceRequestError)
    assert error.response_text == "service unavailable"
    assert as_mock(SentryLogger.log_exception).call_args.kwargs == {"details": "Hauki resource: 998"}
