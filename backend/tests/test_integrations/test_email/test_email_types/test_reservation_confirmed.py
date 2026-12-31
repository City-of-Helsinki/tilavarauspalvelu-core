# type: EmailType.RESERVATION_CONFIRMED

from decimal import Decimal
from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data, get_mock_params
from tilavarauspalvelu.enums import AccessType, ReservationStateChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import get_context_for_reservation_confirmed
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import local_datetime

from tests.factories import ReservationFactory
from tests.helpers import TranslationsFromPOFiles, as_mock, patch_method
from tests.test_integrations.test_email.helpers import (
    BASE_TEMPLATE_CONTEXT_EN,
    BASE_TEMPLATE_CONTEXT_FI,
    BASE_TEMPLATE_CONTEXT_SV,
    EMAIL_CLOSING_HTML_EN,
    EMAIL_CLOSING_TEXT_EN,
    EMAIL_LOGO_HTML,
    KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
    KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
    KEYLESS_ENTRY_CONTEXT_EN,
    KEYLESS_ENTRY_CONTEXT_FI,
    KEYLESS_ENTRY_CONTEXT_SV,
    MANAGE_RESERVATIONS_LINK_HTML_EN,
    MANAGE_RESERVATIONS_LINK_TEXT_EN,
    RESERVATION_BASIC_INFO_CONTEXT_EN,
    RESERVATION_BASIC_INFO_CONTEXT_FI,
    RESERVATION_BASIC_INFO_CONTEXT_SV,
    RESERVATION_MANAGE_LINK_CONTEXT_EN,
    RESERVATION_MANAGE_LINK_CONTEXT_FI,
    RESERVATION_MANAGE_LINK_CONTEXT_SV,
    RESERVATION_PRICE_INFO_CONTEXT_EN,
    RESERVATION_PRICE_INFO_CONTEXT_FI,
    RESERVATION_PRICE_INFO_CONTEXT_SV,
    html_email_to_text,
    pindora_reservation_info,
)

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.models import Reservation
    from tilavarauspalvelu.typing import Lang


# CONTEXT ##############################################################################################################


COMMON_CONTEXT = {
    "email_recipient_name": "[SÄHKÖPOSTIN VASTAANOTTAJAN NIMI]",
    "instructions_confirmed_html": "[HYVÄKSYTYN VARAUKSEN OHJEET]",
    "instructions_confirmed_text": "[HYVÄKSYTYN VARAUKSEN OHJEET]",
}
LANGUAGE_CONTEXT = {
    "en": {
        "title": "Your booking is confirmed",
        "text_reservation_confirmed": "Your booking is now confirmed",
        **BASE_TEMPLATE_CONTEXT_EN,
        **RESERVATION_BASIC_INFO_CONTEXT_EN,
        **RESERVATION_PRICE_INFO_CONTEXT_EN,
        **RESERVATION_MANAGE_LINK_CONTEXT_EN,
        **KEYLESS_ENTRY_CONTEXT_EN,
        **COMMON_CONTEXT,
    },
    "fi": {
        "title": "Varauksesi on vahvistettu",
        "text_reservation_confirmed": "Varauksesi on nyt vahvistettu",
        **BASE_TEMPLATE_CONTEXT_FI,
        **RESERVATION_BASIC_INFO_CONTEXT_FI,
        **RESERVATION_PRICE_INFO_CONTEXT_FI,
        **RESERVATION_MANAGE_LINK_CONTEXT_FI,
        **KEYLESS_ENTRY_CONTEXT_FI,
        **COMMON_CONTEXT,
    },
    "sv": {
        "title": "Din bokning är bekräftad",
        "text_reservation_confirmed": "Din bokning har bekräftats",
        **BASE_TEMPLATE_CONTEXT_SV,
        **RESERVATION_BASIC_INFO_CONTEXT_SV,
        **RESERVATION_PRICE_INFO_CONTEXT_SV,
        **RESERVATION_MANAGE_LINK_CONTEXT_SV,
        **KEYLESS_ENTRY_CONTEXT_SV,
        **COMMON_CONTEXT,
    },
}
LANGUAGE_DISCOUNT_CONTEXT = {
    "en": {"text_reservation_confirmed": "Your booking has been confirmed with the following discount:"},
    "fi": {"text_reservation_confirmed": "Varauksesi on hyväksytty, ja varaukseen on myönnetty seuraava alennus:"},
    "sv": {"text_reservation_confirmed": "Din bokning har bekräftats med följande rabatt:"},
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_confirmed__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_confirmed(**get_mock_params(language=lang))

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_confirmed__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(email_type=EmailType.RESERVATION_CONFIRMED, language=lang)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_confirmed__get_context__discount(lang: Lang) -> None:
    expected = {**LANGUAGE_CONTEXT[lang], **LANGUAGE_DISCOUNT_CONTEXT[lang]}

    with TranslationsFromPOFiles():
        params = get_mock_params(
            price=Decimal("12.30"),
            non_subsidised_price=Decimal("14.30"),
            language=lang,
        )
        context = get_context_for_reservation_confirmed(**params)

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info())
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__get_context__access_code(email_reservation: Reservation) -> None:
    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
    }

    with TranslationsFromPOFiles():
        params = get_mock_params(
            **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
            reservation_id=email_reservation.id,
            language="en",
        )
        context = get_context_for_reservation_confirmed(**params)

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info(access_code_is_active=False))
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__get_context__access_code__inactive(email_reservation: Reservation) -> None:
    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
    }

    with TranslationsFromPOFiles():
        params = get_mock_params(
            **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
            reservation_id=email_reservation.id,
            language="en",
        )
        context = get_context_for_reservation_confirmed(**params)

    assert context == expected


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__get_context__instance(email_reservation: Reservation) -> None:
    instructions_html = '<p>[HYVÄKSYTYN VARAUKSEN OHJEET] <a href="https://foo.bar" rel="">LINK</a></p>'
    instructions_text = "[HYVÄKSYTYN VARAUKSEN OHJEET] LINK <https://foo.bar>"

    email_reservation.reservation_unit.reservation_confirmed_instructions_en = instructions_html
    email_reservation.reservation_unit.save()

    expected = {
        **LANGUAGE_CONTEXT["en"],
        "reservation_id": str(email_reservation.id),
        "instructions_confirmed_html": instructions_html,
        "instructions_confirmed_text": instructions_text,
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_confirmed(reservation=email_reservation, language="en")

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info())
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__get_context__instance__access_code(email_reservation: Reservation) -> None:
    email_reservation.access_type = AccessType.ACCESS_CODE
    email_reservation.save()

    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        "reservation_id": str(email_reservation.id),
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_confirmed(reservation=email_reservation, language="en")

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info(access_code_is_active=False))
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__get_context__instance__access_code__inactive(email_reservation: Reservation) -> None:
    email_reservation.access_type = AccessType.ACCESS_CODE
    email_reservation.save()

    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
        "access_code_is_used": True,
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_confirmed(reservation=email_reservation, language="en")

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__text() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
    )
    text_content = render_text(email_type=EmailType.RESERVATION_CONFIRMED, context=context)

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        Your booking is now confirmed.

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        Price: 12,30 € (incl. VAT 25.5 %)
        Booking number: 1234

        Additional information about your booking:
        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_TEXT_EN}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__text__discount() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        price=Decimal("12.30"),
        non_subsidised_price=Decimal("15.30"),
    )
    text_content = render_text(email_type=EmailType.RESERVATION_CONFIRMED, context=context)

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        Your booking has been confirmed with the following discount:

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        Price: 12,30 € (incl. VAT 25.5 %)
        Booking number: 1234

        Additional information about your booking:
        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_TEXT_EN}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__text__access_code() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        access_code_is_used=True,
    )
    text_content = render_text(email_type=EmailType.RESERVATION_CONFIRMED, context=context)

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        Your booking is now confirmed.

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        Price: 12,30 € (incl. VAT 25.5 %)
        Booking number: 1234

        You can access the space with the door code.
        Door code: 123456
        Validity period of the door code: 11:00-15:00

        Additional information about your booking:
        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_TEXT_EN}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__text__access_code_error() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        access_code_is_used=True,
        access_code="",
        access_code_validity_period="",
    )
    text_content = render_text(email_type=EmailType.RESERVATION_CONFIRMED, context=context)

    access_code_error = (
        "You can see the door code on the 'My bookings' (https://fake.varaamo.hel.fi/en/reservations) page at Varaamo. "
        "If the code is not visible in your booking details, please contact "
        "Varaamo customer service (https://fake.varaamo.hel.fi/feedback?lang=en)."
    )

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        Your booking is now confirmed.

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        Price: 12,30 € (incl. VAT 25.5 %)
        Booking number: 1234

        {access_code_error}

        Additional information about your booking:
        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_TEXT_EN}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__html() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        price=Decimal("12.30"),
        non_subsidised_price=Decimal("12.30"),
    )
    html_content = render_html(email_type=EmailType.RESERVATION_CONFIRMED, context=context)
    text_content = html_email_to_text(html_content)

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        Your booking is now confirmed.

        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**
        Price: **12,30 €** (incl. VAT 25.5 %)
        Booking number: 1234

        ## Additional information about your booking

        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_HTML_EN}
        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__html__discount() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        price=Decimal("12.30"),
        non_subsidised_price=Decimal("15.30"),
    )
    html_content = render_html(email_type=EmailType.RESERVATION_CONFIRMED, context=context)
    text_content = html_email_to_text(html_content)

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        Your booking has been confirmed with the following discount:

        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**
        Price: **12,30 €** (incl. VAT 25.5 %)
        Booking number: 1234

        ## Additional information about your booking

        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_HTML_EN}
        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__html__access_code() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        access_code_is_used=True,
    )
    html_content = render_html(email_type=EmailType.RESERVATION_CONFIRMED, context=context)
    text_content = html_email_to_text(html_content)

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        Your booking is now confirmed.

        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**
        Price: **12,30 €** (incl. VAT 25.5 %)
        Booking number: 1234
        You can access the space with the door code.
        Door code: 123456
        Validity period of the door code: 11:00-15:00

        ## Additional information about your booking

        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_HTML_EN}
        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__render__html__access_code_error() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_CONFIRMED,
        language="en",
        access_code_is_used=True,
        access_code="",
        access_code_validity_period="",
    )
    html_content = render_html(email_type=EmailType.RESERVATION_CONFIRMED, context=context)
    text_content = html_email_to_text(html_content)

    access_code_text = (
        "You can see the door code on the ['My bookings'](https://fake.varaamo.hel.fi/en/reservations) page at "
        "Varaamo. If the code is not visible in your booking details, "
        "please contact [Varaamo customer service](https://fake.varaamo.hel.fi/feedback?lang=en)."
    )

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        Your booking is now confirmed.

        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**
        Price: **12,30 €** (incl. VAT 25.5 %)
        Booking number: 1234
        {access_code_text}

        ## Additional information about your booking

        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_HTML_EN}
        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_HTML_EN}
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__send_email(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
    )

    EmailService.send_reservation_confirmed_email(reservation)

    assert len(outbox) == 1

    assert outbox[0].subject == "Your booking is confirmed"
    assert sorted(outbox[0].bcc) == ["reservee@email.com", "user@email.com"]

    assert len(outbox[0].attachments) == 1
    assert outbox[0].attachments[0][0] == "reservation_calendar.ics"


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_confirmed__send_email__wrong_state(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CANCELLED,
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
    )

    EmailService.send_reservation_confirmed_email(reservation)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(SentryLogger.log_message)
def test_reservation_confirmed__send_email__no_recipients(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        reservee_email="",
        user__email="",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
    )

    EmailService.send_reservation_confirmed_email(reservation)

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == "No recipients for the 'Reservation confirmed' email"


@pytest.mark.django_db
@freeze_time("2024-01-02T00:00:00Z")
def test_reservation_confirmed__send_email__reservation_in_the_past(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
    )

    EmailService.send_reservation_confirmed_email(reservation)

    assert len(outbox) == 0
