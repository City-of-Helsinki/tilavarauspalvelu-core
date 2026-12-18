import json
import logging
from typing import TYPE_CHECKING, Any

import sentry_sdk
from django.db.models.signals import post_init
from sentry_sdk.data_collection import _is_sensitive_key  # noqa: PLC2701
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration, ignore_logger_for_events

from tilavarauspalvelu.integrations.verkkokauppa.exceptions import VerkkokauppaError
from utils.external_service.errors import ExternalServiceRequestError

if TYPE_CHECKING:
    from sentry_sdk.types import Event, Hint, SamplingContext

# The SDK denylist has terms for credentials, such as tokens and passwords. These terms add personal data.
SENTRY_SENSITIVE_KEY_TERMS = ["access_code", "email", "phone", "firstname", "lastname"]


def init_sentry(
    *,
    dsn: str,
    environment: str,
    release: str | None,
    profile_session_sample_rate: float | None,
) -> None:
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        integrations=[
            # modeltranslation connects 'delete_mt_init' to 'post_init', which fires for every loaded
            # model instance. Each call becomes a span, and these spans fill the trace.
            DjangoIntegration(signals_denylist=[post_init]),
            # Report error logs as issues. Do not send Sentry Logs.
            LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=logging.INFO),
        ],
        traces_sampler=sentry_traces_sampler,
        before_send=sentry_before_send,
        # The SDK defaults collect personal data, such as IP addresses, request bodies and GraphQL variables.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {
                "request": {
                    "mode": "allowlist",
                    "terms": ["Accept-Language", "Content-Type", "Origin", "User-Agent"],
                },
            },
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "graphql": {"document": True, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            # An omitted option collects data. The denylist mode replaces sensitive variable names, such as passwords.
            "stack_frame_variables": {"mode": "denylist"},
            "frame_context_lines": 5,
        },
        profile_session_sample_rate=profile_session_sample_rate,
        profile_lifecycle="trace",
    )

    # The worker logs hard time limits and lost worker processes here without the task scope,
    # so Sentry groups them into one issue. 'tilavarauspalvelu.signals' reports them per task instead.
    ignore_logger_for_events("celery.worker.request")


def sentry_traces_sampler(sampling_context: SamplingContext) -> float:
    # Respect a parent sampling decision, as recommended by Sentry.
    if (parent_sampled := sampling_context.get("parent_sampled")) is not None:
        return float(parent_sampled)

    from django.conf import settings

    path = sampling_context.get("wsgi_environ", {}).get("PATH_INFO", "")
    if path in settings.SENTRY_TRACES_IGNORE_PATHS:
        return 0.0

    return settings.SENTRY_TRACES_SAMPLE_RATE or 0.0


def sentry_before_send(event: Event, hint: Hint) -> Event:
    exc_info = hint.get("exc_info")
    error: BaseException | None = exc_info[1] if exc_info is not None else None
    response_bodies: list[Any] = []
    # Walk the exception chain to find possible response bodies saved by us.
    while error is not None:
        if isinstance(error, (ExternalServiceRequestError, VerkkokauppaError)):
            response_text = error.response_text
            if response_text is not None:
                try:
                    response_body = json.loads(response_text)
                except json.JSONDecodeError:
                    response_body = response_text
                else:
                    if not isinstance(response_body, (dict, list)):
                        response_body = response_text
                response_bodies.append(response_body)
        if error.__cause__ is None and error.__suppress_context__:
            break
        error = error.__cause__ or error.__context__

    if response_bodies:
        extra = event.setdefault("extra", {})
        extra["response_body"] = response_bodies[0] if len(response_bodies) == 1 else response_bodies

    # 'data_collection' does not filter the extra data of an event or the data of its breadcrumbs.
    # Code and log records put any value there, for example with 'SentryLogger.log_exception'.
    if "extra" in event:
        event["extra"] = _filter_sensitive_values(event["extra"])

    # The SDK serializes the event before this hook, so the breadcrumbs are a plain dict and not a wrapper.
    breadcrumbs = event.get("breadcrumbs")
    if isinstance(breadcrumbs, dict):
        for breadcrumb in breadcrumbs.get("values", []):
            if "data" in breadcrumb:
                breadcrumb["data"] = _filter_sensitive_values(breadcrumb["data"])

    return event


# Internals


def _filter_sensitive_values(value: Any) -> Any:
    """Replace the values of sensitive keys. 'data_collection' uses the same SDK denylist for headers and cookies."""
    if isinstance(value, dict):
        return {
            key: "[Filtered]"
            if _is_sensitive_key(str(key), SENTRY_SENSITIVE_KEY_TERMS)
            else _filter_sensitive_values(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [_filter_sensitive_values(item) for item in value]

    return value
