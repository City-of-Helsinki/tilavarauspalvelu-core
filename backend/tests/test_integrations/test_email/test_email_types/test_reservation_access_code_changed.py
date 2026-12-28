# type: EmailType.RESERVATION_ACCESS_CODE_CHANGED

from inspect import cleandoc
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.admin.email_template.utils import get_mock_data, get_mock_params
from tilavarauspalvelu.enums import AccessType, ReservationTypeChoice, Weekday
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import get_context_for_reservation_access_code_changed
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import local_datetime

from tests.factories import ApplicationFactory, ApplicationRoundFactory, ReservationFactory, UserFactory
from tests.helpers import TranslationsFromPOFiles, as_mock, patch_method
from tests.test_graphql_api.test_reservation_series.helpers import create_reservation_series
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
        "title": "The door code of your booking has changed",
        "text_reservation_modified": "The door code of your booking has changed",
        "text_reservation_modified_html": "The door code of your booking has changed",
        **BASE_TEMPLATE_CONTEXT_EN,
        **RESERVATION_BASIC_INFO_CONTEXT_EN,
        **RESERVATION_PRICE_INFO_CONTEXT_EN,
        **RESERVATION_MANAGE_LINK_CONTEXT_EN,
        **KEYLESS_ENTRY_CONTEXT_EN,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
    },
    "fi": {
        "title": "Varauksesi ovikoodi on vaihtunut",
        "text_reservation_modified": "Varauksesi ovikoodi on vaihtunut",
        "text_reservation_modified_html": "Varauksesi ovikoodi on vaihtunut",
        **BASE_TEMPLATE_CONTEXT_FI,
        **RESERVATION_BASIC_INFO_CONTEXT_FI,
        **RESERVATION_PRICE_INFO_CONTEXT_FI,
        **RESERVATION_MANAGE_LINK_CONTEXT_FI,
        **KEYLESS_ENTRY_CONTEXT_FI,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
    },
    "sv": {
        "title": "Dörrkoden för din bokning har ändrats",
        "text_reservation_modified": "Dörrkoden för din bokning har ändrats",
        "text_reservation_modified_html": "Dörrkoden för din bokning har ändrats",
        **BASE_TEMPLATE_CONTEXT_SV,
        **RESERVATION_BASIC_INFO_CONTEXT_SV,
        **RESERVATION_PRICE_INFO_CONTEXT_SV,
        **RESERVATION_MANAGE_LINK_CONTEXT_SV,
        **KEYLESS_ENTRY_CONTEXT_SV,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_access_code_changed__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        params = get_mock_params(access_code_is_used=True, language=lang)
        context = get_context_for_reservation_access_code_changed(**params)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_reservation_access_code_changed__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(
            email_type=EmailType.RESERVATION_ACCESS_CODE_CHANGED,
            access_code_is_used=True,
            language=lang,
        )

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info())
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__get_context__access_code(email_reservation: Reservation) -> None:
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
        context = get_context_for_reservation_access_code_changed(**params)

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info(access_code_is_active=False))
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__get_context__access_code__inactive(email_reservation: Reservation) -> None:
    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
        "access_code_is_used": True,
    }

    params = {
        **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
        "reservation_id": email_reservation.id,
        "access_code_is_used": True,
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_access_code_changed(**get_mock_params(**params, language="en"))

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info())
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__get_context__instance__access_code(email_reservation: Reservation) -> None:
    email_reservation.access_type = AccessType.ACCESS_CODE
    email_reservation.save()

    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_access_code_changed(reservation=email_reservation, language="en")

    assert context == expected


@patch_method(PindoraService.get_access_code, return_value=pindora_reservation_info(access_code_is_active=False))
@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__get_context__instance__access_code__inactive(
    email_reservation: Reservation,
) -> None:
    email_reservation.access_type = AccessType.ACCESS_CODE
    email_reservation.save()

    expected = {
        **LANGUAGE_CONTEXT["en"],
        **KEYLESS_ENTRY_ACCESS_CODE_NOT_USED_CONTEXT,
        "reservation_id": f"{email_reservation.id}",
        "access_code_is_used": True,
    }

    with TranslationsFromPOFiles():
        context = get_context_for_reservation_access_code_changed(reservation=email_reservation, language="en")

    assert context == expected


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__render__text() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_ACCESS_CODE_CHANGED,
        access_code_is_used=True,
        language="en",
    )
    text_content = render_text(email_type=EmailType.RESERVATION_ACCESS_CODE_CHANGED, context=context)

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        The door code of your booking has changed.

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]

        From: 1.1.2024 at 12:00
        To: 1.1.2024 at 15:00

        Price: 12,30 € (incl. VAT 25.5 %)
        Booking number: 1234

        Door code: 123456
        Validity period of the door code: 11:00-15:00

        Additional information about your booking:
        [HYVÄKSYTYN VARAUKSEN OHJEET]

        {MANAGE_RESERVATIONS_LINK_TEXT_EN}

        Thank you for choosing Varaamo!
        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__render__html() -> None:
    context = get_mock_data(
        email_type=EmailType.RESERVATION_ACCESS_CODE_CHANGED,
        access_code_is_used=True,
        language="en",
    )
    html_content = render_html(email_type=EmailType.RESERVATION_ACCESS_CODE_CHANGED, context=context)
    text_content = html_email_to_text(html_content)

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        The door code of your booking has changed.

        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI]
        [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        From: **1.1.2024** at **12:00**
        To: **1.1.2024** at **15:00**
        Price: **12,30 €** (incl. VAT 25.5 %)
        Booking number: 1234
        Door code: 123456
        Validity period of the door code: 11:00-15:00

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
def test_reservation_access_code_changed__send_email(settings: Settings, outbox: list[EmailMultiAlternatives]) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.ACCESS_CODE,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 1

    assert outbox[0].subject == "The door code of your booking has changed"
    assert sorted(outbox[0].bcc) == ["reservee@email.com", "user@email.com"]

    assert len(outbox[0].attachments) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__send_email__wrong_access_type(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.UNRESTRICTED,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__send_email__behalf_reservation(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        type=ReservationTypeChoice.BEHALF,
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.ACCESS_CODE,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(SentryLogger.log_message)
def test_reservation_access_code_changed__send_email__no_recipients(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        reservee_email="",
        user__email="",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.ACCESS_CODE,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert (
        as_mock(SentryLogger.log_message).call_args.args[0]
        == "No recipients for the 'Reservation door code changed' email"
    )


@pytest.mark.django_db
@freeze_time("2024-01-02T00:00:00Z")
def test_reservation_access_code_changed__send_email__reservation_in_the_past(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.ACCESS_CODE,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__send_email__seasonal_reservation(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    user = UserFactory.create(email="user@email.com")
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application = ApplicationFactory.create(
        user=user,
        contact_person_email="contact@email.com",
        sent_at=local_datetime(),
        application_round=application_round,
    )
    reservation_series = create_reservation_series(
        user=user,
        reservations__type=ReservationTypeChoice.SEASONAL,
        reservations__reservee_email="reservee@email.com",
        allocated_time_slot__day_of_the_week=Weekday.MONDAY,
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )
    reservation = reservation_series.reservations.first()
    assert reservation is not None

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 1

    assert outbox[0].subject == "The door code of your booking has changed"
    assert sorted(outbox[0].bcc) == ["contact@email.com", "user@email.com"]


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_reservation_access_code_changed__send_email__seasonal_reservation_without_application_section(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create(
        type=ReservationTypeChoice.SEASONAL,
        reservee_email="reservee@email.com",
        user__email="user@email.com",
        reservation_unit__name="foo",
        begins_at=local_datetime(2024, 1, 1, 20, 0),
        ends_at=local_datetime(2024, 1, 1, 22, 0),
        access_type=AccessType.ACCESS_CODE,
    )

    EmailService.send_reservation_access_code_changed_email(reservation)

    assert len(outbox) == 0
