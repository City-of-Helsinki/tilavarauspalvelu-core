from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.integrations.sentry import SentryLogger

if TYPE_CHECKING:
    from collections.abc import Generator

    from requests import Response


class ExternalServiceError(Exception):
    """Base class for exceptions related to external services."""


class ExternalServiceRequestError(ExternalServiceError):
    """Exception for when a request to an external service fails with a 5xx status code."""

    def __init__(self, response: Response, service_name: str) -> None:
        self.service_name = service_name
        self.response_text = response.text

        method = response.request.method or "UNKNOWN"
        error_message = (
            f"{method.upper()} request to {service_name.upper()} ({response.url}) "
            f"failed with status {response.status_code}."
        )

        super().__init__(error_message)

    def report_to_sentry(self) -> None:
        SentryLogger.log_message(
            message=f"{self.service_name.capitalize()}: {self}",
            details=f"Response body: {self.response_text}",
            level="error",
        )


class ExternalServiceParseJSONError(ExternalServiceError):
    """Exception for when parsing a JSON response from an external service fails."""


@contextlib.contextmanager
def external_service_errors_as_validation_errors(*, code: str) -> Generator[None]:
    try:
        yield
    except ExternalServiceError as error:
        raise ValidationError(str(error), code=code) from error
