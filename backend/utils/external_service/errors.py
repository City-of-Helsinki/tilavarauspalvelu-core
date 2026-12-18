import contextlib
from typing import TYPE_CHECKING

from rest_framework.exceptions import ValidationError

if TYPE_CHECKING:
    from collections.abc import Generator

    from requests import Response


class ExternalServiceError(Exception):
    """Base class for exceptions related to external services."""


class ExternalServiceRequestError(ExternalServiceError):
    """Exception for when an external service request fails."""

    def __init__(self, response: Response, service_name: str) -> None:
        self.service_name = service_name
        self.response_text = response.text
        self.method = response.request.method or "UNKNOWN"
        self.url = response.url
        self.status_code = response.status_code
        error_message = (
            f"{self.method.upper()} request to {service_name.upper()} ({self.url}) "
            f"failed with status {self.status_code}."
        )

        super().__init__(error_message)


class ExternalServiceParseJSONError(ExternalServiceError):
    """Exception for when parsing a JSON response from an external service fails."""


@contextlib.contextmanager
def external_service_errors_as_validation_errors(*, code: str) -> Generator[None]:
    try:
        yield
    except ExternalServiceError as error:
        from tilavarauspalvelu.integrations.sentry import SentryLogger

        SentryLogger.log_exception(error, details=f"External service failed with code {code}")
        raise ValidationError(str(error), code=code) from error
