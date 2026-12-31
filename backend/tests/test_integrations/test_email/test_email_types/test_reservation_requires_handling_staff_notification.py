# type: EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION

from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data, get_mock_params
from tilavarauspalvelu.enums import ReservationNotification, ReservationStateChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import (
    get_context_for_reservation_requires_handling_staff_notification,
)
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.sentry import SentryLogger

from tests.factories import ReservationFactory, UnitFactory, UserFactory
from tests.helpers import TranslationsFromPOFiles, as_mock, patch_method
from tests.test_integrations.test_email.helpers import (
    BASE_TEMPLATE_CONTEXT_EN,
    BASE_TEMPLATE_CONTEXT_FI,
    BASE_TEMPLATE_CONTEXT_SV,
    EMAIL_LOGO_HTML,
    RESERVATION_BASIC_INFO_CONTEXT_EN,
    RESERVATION_BASIC_INFO_CONTEXT_FI,
    RESERVATION_BASIC_INFO_CONTEXT_SV,
    html_email_to_text,
)

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.models import Reservation
    from tilavarauspalvelu.typing import Lang


# CONTEXT ##############################################################################################################


COMMON_CONTEXT = {
    "email_recipient_name": None,
    "reservee_name": "[SÄHKÖPOSTIN VASTAANOTTAJAN NIMI]",
    "reservation_id": "1234",
    "reservation_name": "[VARAUKSEN NIMI]",
    "staff_reservations_ext_link": "https://fake.varaamo.hel.fi/kasittely/reservations/1234",
    "staff_reservations_ext_link_html": (
        '<a href="https://fake.varaamo.hel.fi/kasittely/reservations/1234">'
        "https://fake.varaamo.hel.fi/kasittely/reservations/1234</a>"
    ),
}
LANGUAGE_CONTEXT = {
    "en": {
        "title": "New booking 1234 requires handling at unit [TOIMIPISTEEN NIMI]",
        "text_staff_reservation_requires_handling": (
            "A booking request for [VARAUSYKSIKÖN NIMI] is waiting for processing"
        ),
        **BASE_TEMPLATE_CONTEXT_EN,
        **RESERVATION_BASIC_INFO_CONTEXT_EN,
        **COMMON_CONTEXT,
    },
    "fi": {
        "title": "Uusi tilavaraus 1234 odottaa käsittelyä toimipisteessä [TOIMIPISTEEN NIMI]",
        "text_staff_reservation_requires_handling": (
            "Varausyksikköön [VARAUSYKSIKÖN NIMI] on tehty uusi käsittelyä vaativa varauspyyntö"
        ),
        **BASE_TEMPLATE_CONTEXT_FI,
        **RESERVATION_BASIC_INFO_CONTEXT_FI,
        **COMMON_CONTEXT,
    },
    "sv": {
        "title": "Ny bokningsförfrågan 1234 för [TOIMIPISTEEN NIMI] väntar på at behandlats",
        "text_staff_reservation_requires_handling": (
            "En ny bokningsförfrågan för [VARAUSYKSIKÖN NIMI] väntar på at behandlats"
        ),
        **BASE_TEMPLATE_CONTEXT_SV,
        **RESERVATION_BASIC_INFO_CONTEXT_SV,
        **COMMON_CONTEXT,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_requires_handling_staff_notification__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_requires_handling_staff_notification(**get_mock_params(language=lang))

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_requires_handling_staff_notification__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION, language=lang)

    assert context == expected


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_requires_handling_staff_notification__get_context__instance(
    email_reservation: Reservation,
) -> None:
    expected = {
        **LANGUAGE_CONTEXT["en"],
        "staff_reservations_ext_link": f"https://fake.varaamo.hel.fi/kasittely/reservations/{email_reservation.id}",
        "staff_reservations_ext_link_html": (
            f'<a href="https://fake.varaamo.hel.fi/kasittely/reservations/{email_reservation.id}">'
            f"https://fake.varaamo.hel.fi/kasittely/reservations/{email_reservation.id}</a>"
        ),
        "title": f"New booking {email_reservation.id} requires handling at unit [TOIMIPISTEEN NIMI]",
        "reservation_id": f"{email_reservation.id}",
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_requires_handling_staff_notification(
            reservation=email_reservation,
            language="en",
        )

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_requires_handling_staff_notification__render__text() -> None:
    context = get_mock_data(email_type=EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION, language="en")
    text_content = render_text(email_type=EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION, context=context)

    assert text_content == cleandoc(
        """
        Hi,

        A booking request for [VARAUSYKSIKÖN NIMI] is waiting for processing: [VARAUKSEN NIMI]

        Reservee name: [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI]
        Booking number: 1234

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        You can view and handle the booking at:
        https://fake.varaamo.hel.fi/kasittely/reservations/1234

        Kind regards
        Varaamo

        This is an automated message, please do not reply.
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_requires_handling_staff_notification__render__html() -> None:
    context = get_mock_data(email_type=EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION, language="en")
    html_content = render_html(email_type=EmailType.RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION, context=context)
    text_content = html_email_to_text(html_content)

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi,**

        A booking request for [VARAUSYKSIKÖN NIMI] is waiting for processing: **[VARAUKSEN NIMI]**.

        Reservee name: [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI]
        Booking number: 1234
        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**

        ## You can view and handle the booking at

        <https://fake.varaamo.hel.fi/kasittely/reservations/1234>

        Kind regards
        Varaamo
        This is an automated message, please do not reply.

        {EMAIL_LOGO_HTML}

        (C) City of Helsinki 2024
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
def test_reservation_requires_handling_staff_notification__send_email(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    unit = UnitFactory.create(name_en="foo")

    UserFactory.create_with_unit_role(
        units=[unit],
        email="admin@email.com",
        reservation_notification=ReservationNotification.ALL,
        preferred_language="en",
    )

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit__unit=unit,
    )

    EmailService.send_reservation_requires_handling_staff_notification_email(reservation)

    assert len(outbox) == 1

    assert outbox[0].subject == f"New booking {reservation.id} requires handling at unit foo"
    assert sorted(outbox[0].bcc) == ["admin@email.com"]


@pytest.mark.django_db
@patch_method(SentryLogger.log_message)
def test_reservation_requires_handling_staff_notification__send_email__no_recipients(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    unit = UnitFactory.create(name="foo")

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit__unit=unit,
    )

    EmailService.send_reservation_requires_handling_staff_notification_email(reservation)

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "No recipients for the 'reservation requires handling staff notification' email"
    )


@pytest.mark.django_db
def test_reservation_requires_handling_staff_notification__send_email__wrong_state(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    unit = UnitFactory.create(name="foo")

    UserFactory.create_with_unit_role(
        units=[unit],
        email="admin@email.com",
        reservation_notification=ReservationNotification.ALL,
        preferred_language="en",
    )

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CANCELLED,
        reservation_unit__unit=unit,
    )

    EmailService.send_reservation_requires_handling_staff_notification_email(reservation)

    assert len(outbox) == 0


@pytest.mark.django_db
def test_reservation_requires_handling_staff_notification__send_email__multiple_languages(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    unit = UnitFactory.create(name="foo", name_en="foo")

    UserFactory.create_with_unit_role(
        units=[unit],
        email="admin1@email.com",
        reservation_notification=ReservationNotification.ALL,
        preferred_language="fi",
    )

    UserFactory.create_with_unit_role(
        units=[unit],
        email="admin2@email.com",
        reservation_notification=ReservationNotification.ALL,
        preferred_language="en",
    )

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit__unit=unit,
    )

    with TranslationsFromPOFiles():
        EmailService.send_reservation_requires_handling_staff_notification_email(reservation)

    assert len(outbox) == 2

    assert outbox[0].subject == f"Uusi tilavaraus {reservation.id} odottaa käsittelyä toimipisteessä foo"
    assert sorted(outbox[0].bcc) == ["admin1@email.com"]

    assert outbox[1].subject == f"New booking {reservation.id} requires handling at unit foo"
    assert sorted(outbox[1].bcc) == ["admin2@email.com"]
