from decimal import Decimal
from typing import TYPE_CHECKING

from django.urls import include, path, reverse

from config.urls import urlpatterns as config_urlpatterns
from tilavarauspalvelu.enums import ReservationStateChoice
from utils.date_utils import local_datetime
from utils.utils import update_query_params

from tests.factories import (
    ApplicationSectionFactory,
    PaymentMerchantFactory,
    ReservationFactory,
    ReservationSeriesFactory,
)
from tests.factories.application import ApplicationBuilder

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.models import Application


# The project adds the mock checkout URLs only when 'MOCK_VERKKOKAUPPA_API_ENABLED' is set at startup.
urlpatterns = [
    *config_urlpatterns,
    path(
        "mock_verkkokauppa/",
        include("tilavarauspalvelu.api.mock_verkkokauppa_api.urls", namespace="mock_verkkokauppa"),
    ),
]


CONFIRMATION_DEADLINE = local_datetime(2024, 1, 15, 23, 59)


def create_application(
    *,
    amount: Decimal = Decimal(10),
    confirmation_deadline: datetime.datetime | None = CONFIRMATION_DEADLINE,
    has_subscription_merchant: bool = True,
    round_results_sent: bool = True,
) -> Application:
    subscription_merchant = PaymentMerchantFactory.create() if has_subscription_merchant else None
    round_sent_at = local_datetime() if round_results_sent else None

    application = (
        ApplicationBuilder()
        .results_sent(sections=False)
        .create(
            application_round__confirmation_deadline=confirmation_deadline,
            application_round__subscription_merchant=subscription_merchant,
            application_round__sent_at=round_sent_at,
        )
    )
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        price_lines__amount=amount,
    )
    return application


def confirm_url(application: Application) -> str:
    url = reverse("verkkokauppa_confirm_application", kwargs={"pk": application.pk})
    return update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi", lang="fi")


def mock_checkout_url_pattern(*, path: str = "") -> str:
    order_uuid = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    return rf"https://mock-verkkokauppa\.com/mock_verkkokauppa/(?P<order_uuid>{order_uuid})/{path}"
