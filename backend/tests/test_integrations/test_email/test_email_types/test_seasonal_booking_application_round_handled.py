# type: EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED

from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import (
    get_context_for_seasonal_booking_application_round_handled,
)
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import local_datetime

from tests.factories import ApplicationFactory, ApplicationRoundFactory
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
        "text_application_handled": "Your application has been processed",
        "text_view_application": (
            "You can view the result of the processing on the "
            "'My applications' page: https://fake.varaamo.hel.fi/en/applications"
        ),
        "text_view_application_html": (
            "You can view the result of the processing on "
            'the <a href="https://fake.varaamo.hel.fi/en/applications">'
            "'My applications'</a> page"
        ),
        "title": "Your application has been processed",
        **BASE_TEMPLATE_CONTEXT_EN,
    },
    "fi": {
        "email_recipient_name": None,
        "text_application_handled": "Hakemuksesi on käsitelty",
        "text_view_application": (
            "Näet tiedon käsittelyn tuloksesta 'Omat hakemukset' -sivulla: https://fake.varaamo.hel.fi/applications"
        ),
        "text_view_application_html": (
            "Näet tiedon käsittelyn tuloksesta "
            '<a href="https://fake.varaamo.hel.fi/applications">'
            "'Omat hakemukset'</a> -sivulla"
        ),
        "title": "Hakemuksesi on käsitelty",
        **BASE_TEMPLATE_CONTEXT_FI,
    },
    "sv": {
        "email_recipient_name": None,
        "text_application_handled": "Din ansökan har behandlats",
        "text_view_application": (
            "Du kan se resultatet av behandlingen på sidan 'Egna ansökningar': "
            "https://fake.varaamo.hel.fi/sv/applications"
        ),
        "text_view_application_html": (
            "Du kan se resultatet av behandlingen på sidan "
            '<a href="https://fake.varaamo.hel.fi/sv/applications">'
            "'Egna ansökningar'</a>"
        ),
        "title": "Din ansökan har behandlats",
        **BASE_TEMPLATE_CONTEXT_SV,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_application_round_handled__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_application_round_handled(language=lang)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_application_round_handled__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED, language=lang)

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_application_round_handled__render__text() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED, language="en")
    text_content = render_text(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED, context=context)

    body = (
        "Your application has been processed. "
        "You can view the result of the processing on the 'My applications' page: "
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
def test_seasonal_booking_application_round_handled__render__html() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED, language="en")
    html_content = render_html(email_type=EmailType.SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED, context=context)
    text_content = html_email_to_text(html_content)

    link = "https://fake.varaamo.hel.fi/en/applications"

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        Your application has been processed.

        You can view the result of the processing on the ['My applications']({link}) page.

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_application_round_handled__send_email(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application = ApplicationFactory.create_in_status_handled(application_round=application_round)

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 1

    assert outbox[0].subject == "Your application has been processed"
    assert application.contact_person_email is not None
    assert sorted(outbox[0].bcc) == sorted([application.user.email, application.contact_person_email])

    application.refresh_from_db()
    assert application.results_ready_notification_sent_at == local_datetime(2024, 1, 1, 12)


@pytest.mark.django_db
def test_seasonal_booking_application_round_handled__send_email__multiple_languages(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application_1 = ApplicationFactory.create_in_status_handled(
        application_round=application_round,
        user__preferred_language="fi",
    )
    application_2 = ApplicationFactory.create_in_status_handled(
        application_round=application_round,
        user__preferred_language="en",
    )

    with TranslationsFromPOFiles():
        EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 2

    assert outbox[0].subject == "Hakemuksesi on käsitelty"
    assert application_1.contact_person_email is not None
    assert sorted(outbox[0].bcc) == sorted([application_1.user.email, application_1.contact_person_email])

    assert outbox[1].subject == "Your application has been processed"
    assert application_2.contact_person_email is not None
    assert sorted(outbox[1].bcc) == sorted([application_2.user.email, application_2.contact_person_email])


@pytest.mark.django_db
@patch_method(SentryLogger.log_message)
def test_seasonal_booking_application_round_handled__send_email__wrong_status(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    ApplicationFactory.create_in_status_handled()

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "Zero applications require the 'seasonal booking application round handled email' to be sent"
    )


@pytest.mark.django_db
@patch_method(SentryLogger.log_message)
@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_application_round_handled__send_email__no_recipients(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application = ApplicationFactory.create_in_status_handled(
        application_round=application_round, user__email="", contact_person_email=""
    )

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "No recipients for the 'send seasonal booking application round handled emails' email"
    )

    application.refresh_from_db()
    assert application.results_ready_notification_sent_at == local_datetime(2024, 1, 1, 12)
