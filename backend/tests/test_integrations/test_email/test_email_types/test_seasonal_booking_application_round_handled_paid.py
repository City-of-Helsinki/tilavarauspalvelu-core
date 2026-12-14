# type: EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID

from decimal import Decimal
from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data
from tilavarauspalvelu.enums import ReservationStateChoice
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import (
    get_context_for_seasonal_booking_application_round_handled_paid,
)
from tilavarauspalvelu.integrations.email.typing import EmailType
from utils.date_utils import local_datetime

from tests.factories import ApplicationSectionFactory, ReservationFactory, ReservationSeriesFactory
from tests.factories.application import ApplicationBuilder
from tests.helpers import TranslationsFromPOFiles
from tests.test_integrations.test_email.helpers import (
    BASE_TEMPLATE_CONTEXT_EN,
    BASE_TEMPLATE_CONTEXT_FI,
    BASE_TEMPLATE_CONTEXT_SV,
    EMAIL_CLOSING_HTML_EN,
    EMAIL_CLOSING_TEXT_EN,
    EMAIL_LOGO_HTML,
    html_email_to_text,
)

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application
    from tilavarauspalvelu.typing import Lang


# ── Helpers ──


NOW = local_datetime(2024, 1, 1, 12)
CONFIRMATION_DEADLINE = local_datetime(2024, 1, 15, 12)


def create_application_with_reservation(*, amount: Decimal, section_count: int = 1, **kwargs: object) -> Application:
    application = (
        ApplicationBuilder()
        .results_sent(sections=False)
        .create(
            results_ready_notification_sent_at=None,
            application_round__confirmation_deadline=CONFIRMATION_DEADLINE,
            **kwargs,
        )
    )

    for _ in range(section_count):
        section = ApplicationSectionFactory.create(application=application)
        series = ReservationSeriesFactory.create(
            allocated_time_slot__reservation_unit_option__application_section=section,
        )
        ReservationFactory.create(
            reservation_series=series,
            state=ReservationStateChoice.CONFIRMED,
            begins_at=local_datetime(2024, 2, 1, 10),
            ends_at=local_datetime(2024, 2, 1, 11),
            price_lines__amount=amount,
        )

    return application


# ── Context ──


LANGUAGE_CONTEXT = {
    "en": {
        "email_recipient_name": None,
        "title": "Your application has been processed",
        "text_application_handled": "Your application has been processed",
        "text_confirm_application": (
            "Your application has paid reservations. "
            "Confirm your application by 15.1.2024 12:00. "
            "If you do not confirm it by the deadline, its reservations will be cancelled."
        ),
        "confirm_application_url_text": "You can view and confirm your application at",
        "confirm_application_url": "https://fake.varaamo.hel.fi/en/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/en/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_EN,
    },
    "fi": {
        "email_recipient_name": None,
        "title": "Hakemuksesi on käsitelty",
        "text_application_handled": "Hakemuksesi on käsitelty",
        "text_confirm_application": (
            "Hakemuksessasi on maksullisia varauksia. "
            "Vahvista hakemuksesi viimeistään 15.1.2024 12:00. "
            "Jos et vahvista hakemusta määräaikaan mennessä, sen varaukset perutaan."
        ),
        "confirm_application_url_text": "Voit tarkastella ja vahvistaa hakemuksesi osoitteessa",
        "confirm_application_url": "https://fake.varaamo.hel.fi/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_FI,
    },
    "sv": {
        "email_recipient_name": None,
        "title": "Din ansökan har behandlats",
        "text_application_handled": "Din ansökan har behandlats",
        "text_confirm_application": (
            "Din ansökan har avgiftsbelagda bokningar. "
            "Bekräfta din ansökan senast 15.1.2024 12:00. "
            "Om du inte bekräftar den inom utsatt tid avbokas dess bokningar."
        ),
        "confirm_application_url_text": "Du kan se och bekräfta din ansökan på",
        "confirm_application_url": "https://fake.varaamo.hel.fi/sv/applications/1234/view",
        "confirm_application_url_html": (
            '<a href="https://fake.varaamo.hel.fi/sv/applications/1234/view">varaamo.hel.fi</a>'
        ),
        **BASE_TEMPLATE_CONTEXT_SV,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_application_round_handled_paid(
            language=lang,
            application_id=1234,
            confirmation_deadline=CONFIRMATION_DEADLINE,
        )

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language=lang)

    assert context == expected


@pytest.mark.django_db
@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__get_context__instance() -> None:
    application = create_application_with_reservation(amount=Decimal(10))

    context = get_context_for_seasonal_booking_application_round_handled_paid(application, language="en")

    link = f"https://fake.varaamo.hel.fi/en/applications/{application.pk}/view"
    assert context == {
        **LANGUAGE_CONTEXT["en"],
        "confirm_application_url": link,
        "confirm_application_url_html": f'<a href="{link}">varaamo.hel.fi</a>',
    }


# ── Render text ──


@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__render__text() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language="en")
    text_content = render_text(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, context=context)

    body = (
        "Your application has been processed. "
        "Your application has paid reservations. "
        "Confirm your application by 15.1.2024 12:00. "
        "If you do not confirm it by the deadline, its reservations will be cancelled."
    )
    link = "https://fake.varaamo.hel.fi/en/applications/1234/view"

    assert text_content == cleandoc(
        f"""
        Hi

        {body}

        You can view and confirm your application at: {link}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# ── Render HTML ──


@freeze_time(NOW)
def test_seasonal_booking_application_round_handled_paid__render__html() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, language="en")
    html_content = render_html(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID, context=context)
    text_content = html_email_to_text(html_content)

    link = "https://fake.varaamo.hel.fi/en/applications/1234/view"

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        Your application has been processed.

        Your application has paid reservations. Confirm your application by 15.1.2024 12:00. If you do not confirm it by the deadline, its reservations will be cancelled.
        You can view and confirm your application at: [varaamo.hel.fi]({link})

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """  # noqa: E501
    )
