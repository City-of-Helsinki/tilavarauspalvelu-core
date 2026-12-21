# type: EmailType.USER_ANONYMIZATION

import datetime
from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data
from tilavarauspalvelu.enums import Language
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import get_context_for_user_anonymization
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.models.user.actions import ANONYMIZED_FIRST_NAME, ANONYMIZED_LAST_NAME
from utils.date_utils import local_datetime

from tests.factories import UserFactory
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
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.typing import Lang


# CONTEXT ##############################################################################################################


LANGUAGE_CONTEXT = {
    "en": {
        "email_recipient_name": None,
        "title": "Your user account in the Varaamo service is expiring",
        "text_user_anonymization": (
            "Your user account in the Varaamo service will expire if you do not log in within two weeks. "
            "The information will be permanently deleted if your account expires."
        ),
        "text_login_to_prevent": "You can extend the validity of your user account by logging into the service at",
        "login_url": "https://fake.varaamo.hel.fi/en",
        "login_url_html": '<a href="https://fake.varaamo.hel.fi/en">https://fake.varaamo.hel.fi/en</a>',
        **BASE_TEMPLATE_CONTEXT_EN,
    },
    "fi": {
        "email_recipient_name": None,
        "title": "Käyttäjätilisi Varaamo-palveluun on vanhentumassa",
        "text_user_anonymization": (
            "Käyttäjätilisi Varaamo-palvelussa vanhenee, jos et kirjaudu sisään palveluun kahden viikon kuluessa. "
            "Tiedot poistetaan pysyvästi, jos tilisi vanhenee."
        ),
        "text_login_to_prevent": "Voit jatkaa käyttäjätilisi voimassaoloa kirjautumalla sisään palveluun osoitteessa",
        "login_url": "https://fake.varaamo.hel.fi",
        "login_url_html": '<a href="https://fake.varaamo.hel.fi">https://fake.varaamo.hel.fi</a>',
        **BASE_TEMPLATE_CONTEXT_FI,
    },
    "sv": {
        "email_recipient_name": None,
        "title": "Ditt användarkonto i Varaamo-tjänsten håller på att gå ut",
        "text_user_anonymization": (
            "Ditt användarkonto på tjänsten Varaamo kommer att upphöra om du inte loggar in inom två veckor. "
            "Informationen kommer att raderas permanent om ditt konto upphör."
        ),
        "text_login_to_prevent": (
            "Du kan förlänga giltigheten för ditt användarkonto genom att logga in på tjänsten på"
        ),
        "login_url": "https://fake.varaamo.hel.fi/sv",
        "login_url_html": '<a href="https://fake.varaamo.hel.fi/sv">https://fake.varaamo.hel.fi/sv</a>',
        **BASE_TEMPLATE_CONTEXT_SV,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_user_anonymization__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_user_anonymization(language=lang)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_user_anonymization__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.USER_ANONYMIZATION, language=lang)

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__render__text() -> None:
    context = get_mock_data(email_type=EmailType.USER_ANONYMIZATION, language="en")
    text_content = render_text(email_type=EmailType.USER_ANONYMIZATION, context=context)

    message = (
        "Your user account in the Varaamo service will expire if you do not log in within two weeks. "
        "The information will be permanently deleted if your account expires."
    )

    assert text_content == cleandoc(
        f"""
        Hi,

        {message}

        You can extend the validity of your user account by logging into the service at:
        https://fake.varaamo.hel.fi/en

        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__render__html() -> None:
    context = get_mock_data(email_type=EmailType.USER_ANONYMIZATION, language="en")
    html_content = render_html(email_type=EmailType.USER_ANONYMIZATION, context=context)
    text_content = html_email_to_text(html_content)

    message = (
        "Your user account in the Varaamo service will expire if you do not log in within two weeks. "
        "The information will be permanently deleted if your account expires."
    )

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        {message}

        You can extend the validity of your user account by logging into the service at:
        <https://fake.varaamo.hel.fi/en>

        {EMAIL_CLOSING_HTML_EN}
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    user = UserFactory.create(
        email="user@email.com",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=20),
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 1

    assert outbox[0].subject == "Your user account in the Varaamo service is expiring"
    assert sorted(outbox[0].bcc) == ["user@email.com"]

    user.refresh_from_db()
    assert user.sent_email_about_anonymization is True


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__no_recipients(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        # User has no email, so we can't notify them (but we should still anonymize)
        email="",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=20),
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__logged_in_recently(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        email="user@email.com",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=1),
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__going_to_be_old(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        email="user@email.com",
        preferred_language=Language.EN.value,
        # Logged in within `ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS`,
        # but after `ANONYMIZATION_NOTIFICATION_BEFORE_DAYS`
        # user will be considered inactive, so we need to send email now.
        last_login=local_datetime() - datetime.timedelta(days=6),
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 1

    assert outbox[0].subject == "Your user account in the Varaamo service is expiring"
    assert sorted(outbox[0].bcc) == ["user@email.com"]


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__already_anonymized(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        first_name=ANONYMIZED_FIRST_NAME,
        last_name=ANONYMIZED_LAST_NAME,
        email="user@email.com",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=20),
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__multiple_languages(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        email="user1@email.com",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=20),
    )
    UserFactory.create(
        email="user2@email.com",
        preferred_language=Language.FI.value,
        last_login=local_datetime() - datetime.timedelta(days=25),
    )

    with TranslationsFromPOFiles():
        EmailService.send_user_anonymization_emails()

    assert len(outbox) == 2

    assert outbox[0].subject == "Käyttäjätilisi Varaamo-palveluun on vanhentumassa"
    assert sorted(outbox[0].bcc) == ["user2@email.com"]

    assert outbox[1].subject == "Your user account in the Varaamo service is expiring"
    assert sorted(outbox[1].bcc) == ["user1@email.com"]


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_user_anonymization__send_email__email_already_sent(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(
        email="user@email.com",
        preferred_language=Language.EN.value,
        last_login=local_datetime() - datetime.timedelta(days=20),
        sent_email_about_anonymization=True,
    )

    EmailService.send_user_anonymization_emails()

    assert len(outbox) == 0
