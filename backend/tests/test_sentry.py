import importlib
import logging
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
import requests
import sentry_sdk
from celery.exceptions import TimeLimitExceeded, WorkerLostError
from celery.signals import task_failure
from django.core.handlers.wsgi import WSGIHandler
from django.core.signals import got_request_exception
from django.db.models.signals import post_init
from django.http import HttpRequest
from django.test import Client, RequestFactory, override_settings
from graphene_django import views as graphene_views
from graphene_django_extensions.errors import GQLCodeError, GQLNotFoundError
from rest_framework.exceptions import ValidationError
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.django import _got_request_exception as sentry_got_request_exception  # noqa: PLC2701
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.transport import Transport

import tilavarauspalvelu.signals
from config.middleware import GraphQLSentryMiddleware
from config.sentry import init_sentry, sentry_before_send, sentry_traces_sampler
from config.settings import Common, Docker, Platta
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.payment.exceptions import ParsePaymentError
from tilavarauspalvelu.tasks import create_robot_test_data_task
from tilavarauspalvelu.typing import error_codes
from utils.external_service.errors import (
    ExternalServiceParseJSONError,
    ExternalServiceRequestError,
    external_service_errors_as_validation_errors,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterator

    from sentry_sdk.envelope import Envelope
    from sentry_sdk.types import Event

# ── Helpers ──


class EnvelopeCollector(Transport):
    def __init__(self) -> None:
        super().__init__()
        self.envelopes: list[Envelope] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.envelopes.append(envelope)

    def sent_spans(self) -> list[dict[str, Any]]:
        sentry_sdk.flush()

        spans: list[dict[str, Any]] = []
        for envelope in self.envelopes:
            for item in envelope.items:
                if item.type != "span" or item.payload.json is None:
                    continue

                for span in item.payload.json["items"]:
                    attributes = {key: value["value"] for key, value in span.get("attributes", {}).items()}
                    spans.append({**span, "attributes": attributes})

        return spans

    def sent_events(self) -> list[dict[str, Any]]:
        return [
            item.payload.json
            for envelope in self.envelopes
            for item in envelope.items
            if item.type == "event" and item.payload.json is not None
        ]


@pytest.fixture
def sentry_transport() -> Iterator[EnvelopeCollector]:
    previous_client = sentry_sdk.get_client()
    transport = EnvelopeCollector()
    sentry_sdk.init(
        dsn="https://public@example.ingest.sentry.io/1",
        transport=transport,
        traces_sample_rate=1.0,
        default_integrations=False,
        auto_enabling_integrations=False,
        before_send=sentry_before_send,
    )
    try:
        yield transport
    finally:
        sentry_sdk.get_global_scope().set_client(previous_client)


@pytest.fixture
def project_sentry_transport() -> Iterator[EnvelopeCollector]:
    """Start a Sentry client with the options of `init_sentry`, and collect what it sends."""
    with patch("sentry_sdk.init") as sentry_init:
        init_sentry(
            dsn="https://public@example.ingest.sentry.io/1",
            environment="testing",
            release=None,
            profile_session_sample_rate=None,
        )

    previous_client = sentry_sdk.get_client()
    transport = EnvelopeCollector()
    sentry_sdk.init(
        **sentry_init.call_args.kwargs,
        transport=transport,
        default_integrations=False,
        auto_enabling_integrations=False,
    )
    try:
        yield transport
    finally:
        sentry_sdk.get_global_scope().set_client(previous_client)
        sentry_sdk.get_isolation_scope().clear_breadcrumbs()


@pytest.fixture
def sentry_transport_with_django_integration() -> Iterator[EnvelopeCollector]:
    previous_client = sentry_sdk.get_client()
    transport = EnvelopeCollector()
    sentry_sdk.init(
        dsn="https://public@example.ingest.sentry.io/1",
        transport=transport,
        traces_sample_rate=1.0,
        default_integrations=False,
        auto_enabling_integrations=False,
        integrations=[DjangoIntegration()],
        before_send=sentry_before_send,
    )
    try:
        with project_request_exception_handler():
            yield transport
    finally:
        sentry_sdk.get_global_scope().set_client(previous_client)


@pytest.fixture
def project_sentry_transport_with_graphql_errors(
    project_sentry_transport: EnvelopeCollector,
) -> Iterator[EnvelopeCollector]:
    """Report GraphQL errors as production does, with the options of `init_sentry`."""
    # The test settings use a logging middleware. The view reads this settings object, not the Django setting.
    production_middleware = patch.object(graphene_views.graphene_settings, "MIDDLEWARE", [GraphQLSentryMiddleware])

    with project_request_exception_handler(), production_middleware:
        yield project_sentry_transport


@contextmanager
def project_request_exception_handler() -> Generator[None]:
    """Replace the Sentry request exception handler with the one in `tilavarauspalvelu.signals`."""
    # Sentry connects its default handler only once for each process, so connect it again for the reload.
    got_request_exception.connect(sentry_got_request_exception)
    signals = importlib.reload(tilavarauspalvelu.signals)

    try:
        assert signals.sentry_disconnected is True
        yield
    finally:
        got_request_exception.disconnect(dispatch_uid="sentry_log_exception")
        importlib.reload(tilavarauspalvelu.signals)


def ignore_wsgi_response(
    _status: str,
    _headers: list[tuple[str, str]],
    _exc_info: object = None,
    /,
) -> Callable[[bytes], object]:
    """A WSGI 'start_response' for a test that does not read the response."""
    return lambda _data: None


def post_graphql_in_request_span(*, body: dict[str, Any]) -> None:
    client = Client()
    with sentry_sdk.start_span(name="/graphql/", attributes={"sentry.op": "http.server"}):
        response = client.post("/graphql/", data=body, content_type="application/json")

    assert response.status_code == 200


# ── Exception data ──


def test_sentry_exception_includes_response_body(sentry_transport: EnvelopeCollector) -> None:
    url = "https://hauki.test/resource/"
    response = requests.Response()
    response.status_code = 503
    response._content = b"service unavailable"
    response.url = url
    response.request = requests.Request("GET", url).prepare()
    error = ExternalServiceRequestError(response, "Hauki")

    SentryLogger.log_exception(error, details="Hauki resources: 123")

    events = sentry_transport.sent_events()
    assert len(events) == 1
    assert events[0]["extra"] == {
        "details": "Hauki resources: 123",
        "response_body": "service unavailable",
    }
    assert events[0]["level"] == "error"


def test_sentry_before_send_includes_external_service_response_body() -> None:
    url = "https://hauki.test/resource/"
    response = requests.Response()
    response.status_code = 503
    response._content = b"service unavailable"
    response.url = url
    response.request = requests.Request("GET", url).prepare()
    error = ExternalServiceRequestError(response, "Hauki")
    event: Event = {}

    sentry_before_send(event, {"exc_info": (type(error), error, error.__traceback__)})

    assert event["extra"]["response_body"] == "service unavailable"


def test_sentry_before_send_includes_unprocessable_response_body() -> None:
    url = "https://verkkokauppa.test/payment/"
    response_text = (
        '{"customer":{"firstName":"First","email":"customer@example.com"},"token":"payment-token","status":"failed"}'
    )
    response = requests.Response()
    response.status_code = 200
    response._content = response_text.encode()
    response.url = url
    response.request = requests.Request("GET", url).prepare()
    error = ParsePaymentError(
        "Could not parse payment",
        response_text=response.text,
    )
    event: Event = {}

    sentry_before_send(event, {"exc_info": (type(error), error, error.__traceback__)})

    expected_body = {
        "customer": {"firstName": "[Filtered]", "email": "[Filtered]"},
        "token": "[Filtered]",
        "status": "failed",
    }
    assert event["extra"]["response_body"] == expected_body


def test_sentry_before_send_filters_webshop_response_and_order_params() -> None:
    event: Event = {
        "extra": {
            "response_body": {
                "customer": {
                    "firstName": "First",
                    "lastName": "Last",
                    "email": "customer@example.com",
                    "phone": "+358501234567",
                },
                "user": "user-id",
                "token": "payment-token",
                "status": "failed",
                "errors": [{"code": "bad-request", "message": "Bad request"}],
                "order": {
                    "customer": {
                        "firstName": "Order",
                        "lastName": "Customer",
                        "email": "order@example.com",
                        "phone": "",
                    }
                },
                "refunds": [
                    {
                        "customerFirstName": "Refund",
                        "customerLastName": "Customer",
                        "customerEmail": "refund@example.com",
                        "customerPhone": "+358501234567",
                        "refundReason": "Requested refund",
                    }
                ],
            },
            "order_params": {
                "customer": {
                    "firstName": "First",
                    "lastName": "Last",
                    "email": "customer@example.com",
                    "phone": "+358501234567",
                },
                "user": "user-id",
            },
        }
    }
    error = ValueError("Webshop call failed")
    expected_response_body = {
        "customer": {
            "firstName": "[Filtered]",
            "lastName": "[Filtered]",
            "email": "[Filtered]",
            "phone": "[Filtered]",
        },
        "user": "user-id",
        "token": "[Filtered]",
        "status": "failed",
        "errors": [{"code": "bad-request", "message": "Bad request"}],
        "order": {
            "customer": {
                "firstName": "[Filtered]",
                "lastName": "[Filtered]",
                "email": "[Filtered]",
                "phone": "[Filtered]",
            }
        },
        "refunds": [
            {
                "customerFirstName": "[Filtered]",
                "customerLastName": "[Filtered]",
                "customerEmail": "[Filtered]",
                "customerPhone": "[Filtered]",
                "refundReason": "Requested refund",
            }
        ],
    }
    sentry_before_send(event, {"exc_info": (type(error), error, error.__traceback__)})

    assert event["extra"]["response_body"] == expected_response_body
    assert event["extra"]["order_params"] == {
        "customer": {
            "firstName": "[Filtered]",
            "lastName": "[Filtered]",
            "email": "[Filtered]",
            "phone": "[Filtered]",
        },
        "user": "user-id",
    }


def test_sentry_before_send_filters_order_params_without_request_error() -> None:
    event: Event = {
        "extra": {
            "order_params": {
                "customer": {
                    "firstName": "First",
                    "lastName": "Last",
                    "email": "customer@example.com",
                    "phone": "+358501234567",
                },
                "user": "user-id",
            },
        }
    }
    error = ValueError("Order is missing a checkout URL")

    sentry_before_send(event, {"exc_info": (type(error), error, error.__traceback__)})

    assert event["extra"]["order_params"] == {
        "customer": {
            "firstName": "[Filtered]",
            "lastName": "[Filtered]",
            "email": "[Filtered]",
            "phone": "[Filtered]",
        },
        "user": "user-id",
    }


@pytest.mark.parametrize("response_text", ["Upstream service unavailable", '"Upstream service unavailable"'])
def test_sentry_before_send_preserves_unstructured_verkkokauppa_response_body(response_text: str) -> None:
    url = "https://verkkokauppa.test/order/"
    response = requests.Response()
    response.status_code = 502
    response._content = response_text.encode()
    response.url = url
    response.request = requests.Request("POST", url).prepare()
    error = ExternalServiceRequestError(response, "Verkkokauppa")
    event: Event = {}

    sentry_before_send(event, {"exc_info": (type(error), error, error.__traceback__)})

    assert event["extra"]["response_body"] == response_text


def test_sentry_before_send_includes_bodies_from_wrapped_request_errors() -> None:
    outer_url = "https://outer.test/resource/"
    outer_response = requests.Response()
    outer_response.status_code = 503
    outer_response._content = b"outer service unavailable"
    outer_response.url = outer_url
    outer_response.request = requests.Request("GET", outer_url).prepare()
    outer_error = ExternalServiceRequestError(outer_response, "Outer")

    inner_url = "https://inner.test/resource/"
    inner_response = requests.Response()
    inner_response.status_code = 503
    inner_response._content = b"inner service unavailable"
    inner_response.url = inner_url
    inner_response.request = requests.Request("GET", inner_url).prepare()
    inner_error = ExternalServiceRequestError(inner_response, "Inner")

    try:
        raise outer_error from inner_error
    except ExternalServiceRequestError:
        pass

    event: Event = {}
    sentry_before_send(event, {"exc_info": (type(outer_error), outer_error, outer_error.__traceback__)})

    assert event["extra"]["response_body"] == ["outer service unavailable", "inner service unavailable"]


def test_external_service_validation_error_reports_parse_errors(sentry_transport: EnvelopeCollector) -> None:
    error = ExternalServiceParseJSONError("Parsing response failed.")

    with pytest.raises(ValidationError), external_service_errors_as_validation_errors(code="PINDORA"):
        raise error

    events = sentry_transport.sent_events()
    assert len(events) == 1
    assert events[0]["extra"]["details"] == "External service failed with code PINDORA"


# ── Sampling and setup ──


def test_sentry_traces_sampler_respects_parent_sampling_decision() -> None:
    assert sentry_traces_sampler({"parent_sampled": True}) == 1.0
    assert sentry_traces_sampler({"parent_sampled": False}) == 0.0


@override_settings(SENTRY_TRACES_SAMPLE_RATE=None, SENTRY_TRACES_IGNORE_PATHS=["/healthz"])
def test_sentry_traces_sampler_disables_sampling_by_default() -> None:
    assert sentry_traces_sampler({"wsgi_environ": {"PATH_INFO": "/api/"}}) == 0.0


@override_settings(SENTRY_TRACES_SAMPLE_RATE=0.25, SENTRY_TRACES_IGNORE_PATHS=["/healthz"])
def test_sentry_traces_sampler_uses_configured_rate() -> None:
    assert sentry_traces_sampler({"wsgi_environ": {"PATH_INFO": "/api/"}}) == 0.25


@pytest.mark.parametrize(
    "path",
    [
        "/healthz",
        "/readiness",
        "/monitoring/liveness/",
        "/monitoring/readiness/",
        "/monitoring/system-status/",
    ],
)
def test_sentry_traces_sampler_excludes_health_checks(path: str) -> None:
    with override_settings(SENTRY_TRACES_SAMPLE_RATE=0.25, SENTRY_TRACES_IGNORE_PATHS=[path]):
        assert sentry_traces_sampler({"wsgi_environ": {"PATH_INFO": path}}) == 0.0


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_initializes_sdk_with_configured_options(environment: type[Docker | Platta]) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=True),
        patch.object(environment, "SENTRY_DSN", "https://public@example.ingest.sentry.io/1"),
        patch.object(environment, "SENTRY_ENVIRONMENT", "testing"),
        patch.object(environment, "SENTRY_RELEASE", "release-123"),
        patch.object(environment, "SENTRY_TRACES_SAMPLE_RATE", 0.25),
        patch.object(environment, "SENTRY_PROFILE_SESSION_SAMPLE_RATE", 0.1),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_called_once()
    options = sentry_init.call_args.kwargs
    assert options["dsn"] == "https://public@example.ingest.sentry.io/1"
    assert options["environment"] == "testing"
    assert options["release"] == "release-123"
    assert options["traces_sampler"] is sentry_traces_sampler
    assert options["profile_session_sample_rate"] == 0.1
    assert options["profile_lifecycle"] == "trace"
    assert len(options["integrations"]) == 2
    assert isinstance(options["integrations"][0], DjangoIntegration)
    assert options["integrations"][0].signals_denylist == [post_init]
    assert isinstance(options["integrations"][1], LoggingIntegration)


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_uses_project_and_semver_of_release_tag_when_release_is_not_configured(
    environment: type[Docker | Platta],
) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=True),
        patch.object(environment, "SENTRY_DSN", "https://public@example.ingest.sentry.io/1"),
        patch.object(environment, "SENTRY_RELEASE", None),
        patch.object(environment, "SOURCE_BRANCH_NAME", "v1.73.0"),
        patch.object(environment, "SOURCE_VERSION", "0123456789abcdef0123456789abcdef01234567"),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_called_once()
    assert sentry_init.call_args.kwargs["release"] == "tilavarauspalvelu-core@1.73.0"


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_uses_project_and_short_commit_hash_on_main_when_release_is_not_configured(
    environment: type[Docker | Platta],
) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=True),
        patch.object(environment, "SENTRY_DSN", "https://public@example.ingest.sentry.io/1"),
        patch.object(environment, "SENTRY_RELEASE", None),
        patch.object(environment, "SOURCE_BRANCH_NAME", "main"),
        patch.object(environment, "SOURCE_VERSION", "0123456789abcdef0123456789abcdef01234567"),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_called_once()
    assert sentry_init.call_args.kwargs["release"] == "tilavarauspalvelu-core@01234567"


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_keeps_leading_v_of_branch_name_and_replaces_slashes_when_release_is_not_configured(
    environment: type[Docker | Platta],
) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=True),
        patch.object(environment, "SENTRY_DSN", "https://public@example.ingest.sentry.io/1"),
        patch.object(environment, "SENTRY_RELEASE", None),
        patch.object(environment, "SOURCE_BRANCH_NAME", "very/new-feature"),
        patch.object(environment, "SOURCE_VERSION", "0123456789abcdef0123456789abcdef01234567"),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_called_once()
    assert sentry_init.call_args.kwargs["release"] == "tilavarauspalvelu-core@very-new-feature"


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_skips_sdk_initialization_without_dsn(environment: type[Docker | Platta]) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=True),
        patch.object(environment, "SENTRY_DSN", ""),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_not_called()


@pytest.mark.parametrize("environment", [Docker, Platta])
def test_sentry_post_setup_skips_sdk_initialization_when_disabled(environment: type[Docker | Platta]) -> None:
    with (
        patch.object(environment, "SENTRY_ENABLED", new=False),
        patch.object(environment, "SENTRY_DSN", "https://public@example.ingest.sentry.io/1"),
        patch("sentry_sdk.init") as sentry_init,
    ):
        environment.post_setup()

    sentry_init.assert_not_called()


def test_sentry_is_enabled_by_default_only_in_platta_environments() -> None:
    assert Common.SENTRY_ENABLED is False
    assert Platta.SENTRY_ENABLED is True


def test_sentry_init_reports_error_logs_except_celery_worker_request_logs(
    project_sentry_transport: EnvelopeCollector,
) -> None:
    logging.getLogger("celery.worker.request").error("Hard time limit (%ss) exceeded", 300)
    logging.getLogger("tilavarauspalvelu.tasks").error("Task failed")

    messages = [event["logentry"]["message"] for event in project_sentry_transport.sent_events()]
    assert messages == ["Task failed"]


# ── Data collection ──


@pytest.mark.django_db
@override_settings(SENTRY_TRACES_SAMPLE_RATE=1.0)
def test_sentry_request_span_has_only_allowlisted_headers_and_no_client_address(
    project_sentry_transport: EnvelopeCollector,
) -> None:
    request = RequestFactory().post(
        "/graphql/?token=secret",
        data={"query": "query FrontPage { __typename }", "variables": {"email": "secret@example.com"}},
        content_type="application/json",
        headers={
            "Accept-Language": "fi",
            "Cookie": "sessionid=secret",
            "Origin": "https://varaamo.hel.fi",
            "User-Agent": "node",
            "X-Forwarded-For": "192.0.2.1",
        },
    )
    WSGIHandler()(request.environ, ignore_wsgi_response)
    spans = project_sentry_transport.sent_spans()

    segment_attributes = [span["attributes"] for span in spans if span["is_segment"]]
    assert len(segment_attributes) == 1

    header_attributes = {
        key: value for key, value in segment_attributes[0].items() if key.startswith("http.request.header.")
    }
    assert header_attributes == {
        "http.request.header.accept-language": ["fi"],
        "http.request.header.content-length": ["[Filtered]"],
        "http.request.header.content-type": ["application/json"],
        "http.request.header.cookie": ["[Filtered]"],
        "http.request.header.origin": ["https://varaamo.hel.fi"],
        "http.request.header.user-agent": ["node"],
        "http.request.header.x-forwarded-for": ["[Filtered]"],
    }
    assert "client.address" not in segment_attributes[0]
    # The query string, the cookie and the GraphQL variables all hold "secret".
    # Check every span as text, so that the check does not depend on attribute names.
    assert "secret" not in str(spans)


def test_sentry_filters_sensitive_keys_in_extra_data(project_sentry_transport: EnvelopeCollector) -> None:
    error = ValueError("Payment failed")

    SentryLogger.log_exception(
        error,
        details="Reservation: 1",
        access_token="secret",
        payment={"order_id": "order-1", "auth_code": "secret", "payers": [{"email": "secret@example.com"}]},
    )

    events = project_sentry_transport.sent_events()
    assert len(events) == 1
    assert events[0]["extra"] == {
        "details": "Reservation: 1",
        "access_token": "[Filtered]",
        "payment": {"order_id": "order-1", "auth_code": "[Filtered]", "payers": [{"email": "[Filtered]"}]},
    }


def test_sentry_filters_sensitive_keys_in_breadcrumb_data(project_sentry_transport: EnvelopeCollector) -> None:
    logger = logging.getLogger("tilavarauspalvelu.tasks")

    logger.info("Access code sent", extra={"reservation_id": 1, "access_code": "123456", "sessionid": "secret"})
    logger.error("Task failed")

    events = project_sentry_transport.sent_events()
    assert len(events) == 1
    breadcrumbs = events[0]["breadcrumbs"]["values"]
    assert len(breadcrumbs) == 1

    data = breadcrumbs[0]["data"]
    assert data == {
        "reservation_id": 1,
        "access_code": "[Filtered]",
        "sessionid": "[Filtered]",
        "asctime": data["asctime"],
    }


def test_sentry_reports_graphql_error_without_request_body_or_cookies(
    project_sentry_transport_with_graphql_errors: EnvelopeCollector,
) -> None:
    query = """
        query ReservationPrice($reservationUnit: Int!, $beginsAt: DateTime!, $endsAt: DateTime!) {
            reservationPrice(reservationUnit: $reservationUnit, beginsAt: $beginsAt, endsAt: $endsAt) { total }
        }
    """
    body = {
        "query": query,
        "operationName": "ReservationPrice",
        "variables": {
            "reservationUnit": 1,
            "beginsAt": "2026-01-01T10:00:00+02:00",
            "endsAt": "2028-01-01T10:00:00+02:00",
        },
    }
    client = Client(raise_request_exception=False)
    client.cookies["sessionid"] = "session-value"
    client.cookies["language"] = "fi"

    response = client.post("/graphql/", data=body, content_type="application/json")

    assert response.status_code == 200

    events = project_sentry_transport_with_graphql_errors.sent_events()
    assert len(events) == 1
    assert events[0]["exception"]["values"][0]["value"] == "Reservation price can be calculated for at most 366 days."
    assert events[0]["request"] == {}


# ── Celery task failures ──


@pytest.mark.parametrize(
    ("exception", "reason"),
    [
        (TimeLimitExceeded(300), "hard time limit exceeded"),
        (WorkerLostError("Worker exited prematurely: signal 9 (SIGKILL)."), "worker process exited unexpectedly"),
    ],
    ids=["hard-time-limit", "worker-lost"],
)
def test_sentry_reports_killed_celery_task_as_error_grouped_by_task(
    sentry_transport: EnvelopeCollector,
    exception: BaseException,
    reason: str,
) -> None:
    task_failure.send(sender=create_robot_test_data_task, task_id="task-id", exception=exception)

    events = sentry_transport.sent_events()
    assert len(events) == 1
    assert events[0]["level"] == "error"
    assert events[0]["message"] == f"Celery task 'create_robot_test_data' was killed: {reason}"
    assert events[0]["fingerprint"] == ["celery", "killed", "create_robot_test_data", reason]
    assert events[0]["tags"] == {"celery_task_name": "create_robot_test_data"}
    assert events[0]["extra"] == {"celery_task_id": "task-id"}


def test_sentry_does_not_report_celery_task_failure_raised_inside_task(sentry_transport: EnvelopeCollector) -> None:
    task_failure.send(sender=create_robot_test_data_task, task_id="task-id", exception=ValueError("Failed"))

    assert sentry_transport.sent_events() == []


# ── Exception filtering ──


def test_sentry_filters_graphql_errors(
    sentry_transport_with_django_integration: EnvelopeCollector,
) -> None:
    errors = [
        (GQLCodeError("GraphQL error", code=error_codes.RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED), 0),
        (GQLCodeError("GraphQL error", code=error_codes.RESERVATION_PRICE_INTERVAL_TOO_LONG), 1),
        (GQLNotFoundError("Resource not found"), 1),
    ]
    for error, expected_event_count in errors:
        try:
            raise error
        except GQLCodeError, GQLNotFoundError:
            got_request_exception.send(sender=None, request=HttpRequest())

        assert len(sentry_transport_with_django_integration.sent_events()) == expected_event_count


# ── GraphQL view ──


def test_sentry_graphql_view_names_segment_and_span_with_operation_name(
    sentry_transport: EnvelopeCollector,
) -> None:
    post_graphql_in_request_span(body={"query": "query FrontPage { __typename }", "operationName": "FrontPage"})

    spans = sentry_transport.sent_spans()
    segments = [
        (span["name"], span["attributes"]["sentry.segment.name.source"]) for span in spans if span["is_segment"]
    ]
    assert segments == [("/graphql/ FrontPage", "custom")]

    child_spans = [
        (span["attributes"]["sentry.op"], span["name"], span["attributes"]["graphql.operation.name"])
        for span in spans
        if not span["is_segment"]
    ]
    assert child_spans == [("graphql.execute", "FrontPage", "FrontPage")]


def test_sentry_graphql_view_reads_operation_name_from_query_without_operation_name(
    sentry_transport: EnvelopeCollector,
) -> None:
    post_graphql_in_request_span(body={"query": "query FrontPage { __typename }"})

    spans = sentry_transport.sent_spans()
    segment_names = [span["name"] for span in spans if span["is_segment"]]
    assert segment_names == ["/graphql/ FrontPage"]

    child_spans = [
        (span["attributes"]["sentry.op"], span["name"], span["attributes"]["graphql.operation.name"])
        for span in spans
        if not span["is_segment"]
    ]
    assert child_spans == [("graphql.execute", "FrontPage", "FrontPage")]


def test_sentry_graphql_view_uses_placeholder_for_anonymous_operation(sentry_transport: EnvelopeCollector) -> None:
    post_graphql_in_request_span(body={"query": "{ __typename }"})

    spans = sentry_transport.sent_spans()
    segment_names = [span["name"] for span in spans if span["is_segment"]]
    assert segment_names == ["/graphql/ <unknown operation>"]

    child_spans = [(span["attributes"]["sentry.op"], span["name"]) for span in spans if not span["is_segment"]]
    assert child_spans == [("graphql.execute", "<unknown operation>")]


@pytest.mark.parametrize(
    "query",
    [
        ["{ __typename }"],
        {"query": "{ __typename }"},
        1,
        "{" + "field {" * 3000 + "leaf" + "}" * 3001,
    ],
    ids=["list", "object", "number", "deeply-nested"],
)
def test_sentry_graphql_view_returns_graphql_error_when_query_cannot_be_parsed(
    sentry_transport: EnvelopeCollector,
    query: Any,
) -> None:
    client = Client()
    with sentry_sdk.start_span(name="/graphql/", attributes={"sentry.op": "http.server"}):
        response = client.post("/graphql/", data={"query": query}, content_type="application/json")

    assert response.status_code == 400

    response_body = response.json()
    assert list(response_body) == ["errors"]
    assert len(response_body["errors"]) == 1

    spans = sentry_transport.sent_spans()
    segment_names = [span["name"] for span in spans if span["is_segment"]]
    assert segment_names == ["/graphql/ <unknown operation>"]
