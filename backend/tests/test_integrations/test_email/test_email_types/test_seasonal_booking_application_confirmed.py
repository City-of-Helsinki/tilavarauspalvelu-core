# type: EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED

from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import get_context_for_seasonal_booking_application_confirmed
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.sentry import SentryLogger

from tests.factories import ApplicationFactory
from tests.helpers import TranslationsFromPOFiles, as_mock, patch_method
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
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.typing import Lang


# CONTEXT ##############################################################################################################


LANGUAGE_CONTEXT = {
    "en": {
        "email_recipient_name": None,
        "text_application_confirmed": "Thank you for confirming your application",
        "text_view_application": (
            "You can view your confirmed application on the 'My applications' page: "
            "https://fake.varaamo.hel.fi/en/applications"
        ),
        "text_view_application_html": (
            "You can view your confirmed application on the "
            '<a href="https://fake.varaamo.hel.fi/en/applications">'
            "'My applications'</a> page"
        ),
        "title": "Your application has been confirmed",
        **BASE_TEMPLATE_CONTEXT_EN,
    },
    "fi": {
        "email_recipient_name": None,
        "text_application_confirmed": "Kiitos, että vahvistit hakemuksesi",
        "text_view_application": (
            "Voit tarkastella vahvistettua hakemustasi 'Omat hakemukset' -sivulla: "
            "https://fake.varaamo.hel.fi/applications"
        ),
        "text_view_application_html": (
            "Voit tarkastella vahvistettua hakemustasi "
            '<a href="https://fake.varaamo.hel.fi/applications">'
            "'Omat hakemukset'</a> -sivulla"
        ),
        "title": "Hakemuksesi on vahvistettu",
        **BASE_TEMPLATE_CONTEXT_FI,
    },
    "sv": {
        "email_recipient_name": None,
        "text_application_confirmed": "Tack för att du bekräftade din ansökan",
        "text_view_application": (
            "Du kan se din bekräftade ansökan på sidan 'Egna ansökningar': https://fake.varaamo.hel.fi/sv/applications"
        ),
        "text_view_application_html": (
            "Du kan se din bekräftade ansökan på sidan "
            '<a href="https://fake.varaamo.hel.fi/sv/applications">'
            "'Egna ansökningar'</a>"
        ),
        "title": "Din ansökan har bekräftats",
        **BASE_TEMPLATE_CONTEXT_SV,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_application_confirmed__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_application_confirmed(language=lang)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_application_confirmed__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED, language=lang)

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_application_confirmed__render__text() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED, language="en")
    text_content = render_text(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED, context=context)

    body = (
        "Thank you for confirming your application. "
        "You can view your confirmed application on the 'My applications' page: "
        "https://fake.varaamo.hel.fi/en/applications."
    )

    assert text_content == cleandoc(
        f"""
        Hi

        {body}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_application_confirmed__render__html() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED, language="en")
    html_content = render_html(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_CONFIRMED, context=context)
    text_content = html_email_to_text(html_content)

    link = "https://fake.varaamo.hel.fi/en/applications"

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        Thank you for confirming your application.

        You can view your confirmed application on the ['My applications']({link}) page.

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
def test_seasonal_booking_application_confirmed__send_email(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True

    application = ApplicationFactory.create_in_status_results_sent()

    EmailService.send_seasonal_booking_application_confirmed_email(application=application, language="en")

    assert len(outbox) == 1

    assert outbox[0].subject == "Your application has been confirmed"
    assert application.contact_person_email is not None
    assert sorted(outbox[0].bcc) == sorted([application.user.email, application.contact_person_email])


@pytest.mark.django_db
@patch_method(SentryLogger.log_message)
def test_seasonal_booking_application_confirmed__send_email__no_recipients(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True

    application = ApplicationFactory.create_in_status_results_sent(user__email="", contact_person_email="")

    EmailService.send_seasonal_booking_application_confirmed_email(application=application)

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "No recipients for the 'seasonal booking application confirmed' email"
    )
