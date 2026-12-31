# type: EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED

import uuid
from copy import deepcopy
from inspect import cleandoc
from typing import TYPE_CHECKING, Any

import pytest
from whenever import Instant

from tilavarauspalvelu.admin.email_template.utils import get_mock_data, get_mock_params
from tilavarauspalvelu.enums import AccessType, ReservationTypeChoice, Weekday
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.email.rendering import render_html, render_text
from tilavarauspalvelu.integrations.email.template_context import get_context_for_seasonal_booking_access_code_changed
from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.typing import (
    PindoraSeasonalBookingAccessCodeValidity,
    PindoraSeasonalBookingResponse,
)
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.typing import PindoraValidityInfoData
from utils.date_utils import local_datetime

from tests.factories import ApplicationFactory, ApplicationRoundFactory, ReservationSeriesFactory, UserFactory
from tests.helpers import TranslationsFromPOFiles, as_mock, freeze_time, patch_method
from tests.test_graphql_api.test_reservation_series.helpers import create_reservation_series
from tests.test_integrations.test_email.helpers import (
    BASE_TEMPLATE_CONTEXT_EN,
    BASE_TEMPLATE_CONTEXT_FI,
    BASE_TEMPLATE_CONTEXT_SV,
    EMAIL_CLOSING_HTML_EN,
    EMAIL_CLOSING_TEXT_EN,
    EMAIL_LOGO_HTML,
    KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
    KEYLESS_ENTRY_CONTEXT_EN,
    KEYLESS_ENTRY_CONTEXT_FI,
    KEYLESS_ENTRY_CONTEXT_SV,
    SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_EN,
    SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_FI,
    SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_SV,
    get_application_details_urls,
    html_email_to_text,
    pindora_seasonal_booking_info,
)

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.models import Reservation
    from tilavarauspalvelu.typing import Lang


# CONTEXT ##############################################################################################################


COMMON_CONTEXT = {
    "email_recipient_name": "[SÄHKÖPOSTIN VASTAANOTTAJAN NIMI]",
    "application_section_name": "[HAKEMUKSEN OSAN NIMI]",
    "application_round_name": "[KAUSIVARAUSKIERROKSEN NIMI]",
}
LANGUAGE_CONTEXT = {
    "en": {
        "title": "The door code of your booking has changed",
        "text_reservation_modified": "The door code of your booking has changed",
        "text_reservation_modified_html": "The door code of your booking has changed",
        "allocations": [
            {
                "weekday_value": "Monday",
                "time_value": "13:00-15:00",
                "access_code_validity_period": "11:00-15:00",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/1234",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
            {
                "weekday_value": "Tuesday",
                "time_value": "21:00-22:00",
                "access_code_validity_period": "20:45-22:05",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/5678",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
        ],
        **BASE_TEMPLATE_CONTEXT_EN,
        **SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_EN,
        **KEYLESS_ENTRY_CONTEXT_EN,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
        "access_code_validity_period": "",
    },
    "fi": {
        "title": "Varauksesi ovikoodi on vaihtunut",
        "text_reservation_modified": "Varauksesi ovikoodi on vaihtunut",
        "text_reservation_modified_html": "Varauksesi ovikoodi on vaihtunut",
        "allocations": [
            {
                "weekday_value": "Maanantai",
                "time_value": "13:00-15:00",
                "access_code_validity_period": "11:00-15:00",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/1234",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
            {
                "weekday_value": "Tiistai",
                "time_value": "21:00-22:00",
                "access_code_validity_period": "20:45-22:05",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/5678",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
        ],
        **BASE_TEMPLATE_CONTEXT_FI,
        **SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_FI,
        **KEYLESS_ENTRY_CONTEXT_FI,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
        "access_code_validity_period": "",
    },
    "sv": {
        "title": "Dörrkoden för din bokning har ändrats",
        "text_reservation_modified": "Dörrkoden för din bokning har ändrats",
        "text_reservation_modified_html": "Dörrkoden för din bokning har ändrats",
        "allocations": [
            {
                "weekday_value": "Måndag",
                "time_value": "13:00-15:00",
                "access_code_validity_period": "11:00-15:00",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/1234",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
            {
                "weekday_value": "Tisdag",
                "time_value": "21:00-22:00",
                "access_code_validity_period": "20:45-22:05",
                "series_url": "https://fake.varaamo.hel.fi/kasittely/reservations/5678",
                "reservation_unit_name": "[VARAUSYKSIKÖN NIMI]",
                "unit_name": "[TOIMIPISTEEN NIMI]",
                "unit_location": "[TOIMIPISTEEN OSOITE], [KAUPUNKI]",
            },
        ],
        **BASE_TEMPLATE_CONTEXT_SV,
        **SEASONAL_RESERVATION_CHECK_BOOKING_DETAILS_LINK_SV,
        **KEYLESS_ENTRY_CONTEXT_SV,
        **KEYLESS_ENTRY_ACCESS_CODE_IS_USED_CONTEXT,
        **COMMON_CONTEXT,
        "access_code_validity_period": "",
    },
}


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_access_code_changed__get_context(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        params = get_mock_params(
            application_id=0,
            application_section_id=0,
            access_code_is_used=True,
            language=lang,
        )
        context = get_context_for_seasonal_booking_access_code_changed(**params)

    assert context == expected


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
@freeze_time("2024-01-01T12:00:00+02:00")
def test_seasonal_booking_access_code_changed__get_context__get_mock_data(lang: Lang) -> None:
    expected = LANGUAGE_CONTEXT[lang]

    with TranslationsFromPOFiles():
        context = get_mock_data(
            email_type=EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED,
            application_id=0,
            application_section_id=0,
            access_code_is_used=True,
            language=lang,
        )

    assert context == expected


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(PindoraService.get_access_code)
def test_seasonal_booking_access_code_changed__get_context__instance(email_reservation: Reservation) -> None:
    section = email_reservation.actions.get_application_section()
    assert section is not None
    reservations = section.actions.get_reservations()

    reservations.update(access_type=AccessType.ACCESS_CODE)

    assert len(reservations) == 2
    reservation_1 = reservations[0]
    reservation_2 = reservations[1]

    assert reservation_1.reservation_series is not None
    assert reservation_2.reservation_series is not None
    as_mock(PindoraService.get_access_code).return_value = pindora_seasonal_booking_info(
        reservation_id__0=reservation_1.id,
        reservation_id__1=reservation_2.id,
        reservation_series_id__0=reservation_1.reservation_series.id,
        reservation_series_id__1=reservation_2.reservation_series.id,
    )

    expected: dict[str, Any] = {
        **deepcopy(LANGUAGE_CONTEXT["en"]),
        **get_application_details_urls(section),
    }

    expected["allocations"][0]["series_url"] = f"https://fake.varaamo.hel.fi/kasittely/reservations/{reservation_1.id}"
    expected["allocations"][1]["series_url"] = f"https://fake.varaamo.hel.fi/kasittely/reservations/{reservation_2.id}"

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_access_code_changed(section, language="en")

    assert context == expected


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(PindoraService.get_access_code)
def test_seasonal_booking_access_code_changed__get_context__instance__inactive(email_reservation: Reservation) -> None:
    section = email_reservation.actions.get_application_section()
    assert section is not None
    reservations = section.actions.get_reservations()

    reservations.update(access_type=AccessType.ACCESS_CODE)

    assert len(reservations) == 2
    reservation_1 = reservations[0]
    reservation_2 = reservations[1]

    assert reservation_1.reservation_series is not None
    assert reservation_2.reservation_series is not None
    as_mock(PindoraService.get_access_code).return_value = pindora_seasonal_booking_info(
        access_code_is_active=False,
        reservation_id__0=reservation_1.id,
        reservation_id__1=reservation_2.id,
        reservation_series_id__0=reservation_1.reservation_series.id,
        reservation_series_id__1=reservation_2.reservation_series.id,
    )

    expected: dict[str, Any] = {
        **deepcopy(LANGUAGE_CONTEXT["en"]),
        **get_application_details_urls(section),
        "access_code": "",
        "access_code_is_used": True,
    }

    expected["allocations"][0]["access_code_validity_period"] = ""
    expected["allocations"][0]["series_url"] = f"https://fake.varaamo.hel.fi/kasittely/reservations/{reservation_1.id}"
    expected["allocations"][1]["access_code_validity_period"] = ""
    expected["allocations"][1]["series_url"] = f"https://fake.varaamo.hel.fi/kasittely/reservations/{reservation_2.id}"

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_access_code_changed(section, language="en")

    assert context == expected


@pytest.mark.django_db
@freeze_time("2023-12-20 12:00:00+02:00")
@patch_method(PindoraService.get_access_code)
def test_seasonal_booking_access_code_changed__get_context__instance__access_code_begins_on_previous_day(
    email_reservation: Reservation,
) -> None:
    section = email_reservation.actions.get_application_section()
    assert section is not None
    section.actions.get_reservations().update(access_type=AccessType.ACCESS_CODE)

    # The Monday reservation begins at midnight, and its access code is valid from 10 minutes before.
    email_reservation.begins_at = local_datetime(2024, 1, 1, 0)
    email_reservation.ends_at = local_datetime(2024, 1, 1, 1)
    email_reservation.save()

    assert email_reservation.reservation_series is not None
    as_mock(PindoraService.get_access_code).return_value = pindora_seasonal_booking_info(
        access_code_validity=[
            PindoraValidityInfoData(
                reservation_id=email_reservation.id,
                reservation_series_id=email_reservation.reservation_series.id,
                access_code_begins_at=local_datetime(2023, 12, 31, 23, 50),
                access_code_ends_at=local_datetime(2024, 1, 1, 1, 5),
            ),
        ],
    )

    with TranslationsFromPOFiles():
        context = get_context_for_seasonal_booking_access_code_changed(section, language="en")

    allocations = context["allocations"]
    assert isinstance(allocations, list)
    validity_periods = [allocation["access_code_validity_period"] for allocation in allocations]
    assert validity_periods == ["23:50-1:05"]


# RENDER TEXT ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_access_code_changed__render__text() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED, language="en")
    text_content = render_text(email_type=EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED, context=context)
    text_content = text_content.replace("&amp;", "&")
    url = "https://fake.varaamo.hel.fi/en/applications/1234/view?tab=reservations&section=5678"

    assert text_content == cleandoc(
        f"""
        Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],

        The door code of your booking has changed.

        Seasonal Booking: [HAKEMUKSEN OSAN NIMI], [KAUSIVARAUSKIERROKSEN NIMI]

        Door code: 123456

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI], [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        Day: Monday
        Time: 13:00-15:00
        Validity period of the door code: 11:00-15:00

        [VARAUSYKSIKÖN NIMI]
        [TOIMIPISTEEN NIMI], [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        Day: Tuesday
        Time: 21:00-22:00
        Validity period of the door code: 20:45-22:05

        You can check your booking details at: {url}

        {EMAIL_CLOSING_TEXT_EN}
        """
    )


# RENDER HTML ##########################################################################################################


@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_access_code_changed__render__html() -> None:
    context = get_mock_data(email_type=EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED, language="en")
    html_content = render_html(email_type=EmailType.SEASONAL_BOOKING_ACCESS_CODE_CHANGED, context=context)
    text_content = html_email_to_text(html_content)
    url = "https://fake.varaamo.hel.fi/en/applications/1234/view?tab=reservations&section=5678"

    assert text_content == cleandoc(
        f"""
        {EMAIL_LOGO_HTML}

        **Hi [SÄHKÖPOSTIN VASTAANOTTAJAN NIMI],**

        The door code of your booking has changed.

        Seasonal Booking: [HAKEMUKSEN OSAN NIMI], [KAUSIVARAUSKIERROKSEN NIMI]
        Door code: 123456
        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI], [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        Day: Monday
        Time: 13:00-15:00
        Validity period of the door code: 11:00-15:00
        **[VARAUSYKSIKÖN NIMI]**
        [TOIMIPISTEEN NIMI], [TOIMIPISTEEN OSOITE], [KAUPUNKI]
        Day: Tuesday
        Time: 21:00-22:00
        Validity period of the door code: 20:45-22:05
        You can check your booking details at: [varaamo.hel.fi]({url})

        {EMAIL_CLOSING_HTML_EN}
        """
    )


# SEND EMAILS ##########################################################################################################


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(PindoraService.get_access_code)
def test_seasonal_booking_access_code_changed__send_email(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    ext_uuid = uuid.uuid4()

    as_mock(PindoraService.get_access_code).return_value = PindoraSeasonalBookingResponse(
        access_code="123456",
        access_code_keypad_url="https://fake.pindora.fi/keypad",
        access_code_phone_number="+358123456789",
        access_code_sms_number="+358123456789",
        access_code_sms_message="123456",
        access_code_generated_at=local_datetime(2024, 1, 1),
        access_code_is_active=True,
        reservation_unit_code_validity=[
            PindoraSeasonalBookingAccessCodeValidity(
                reservation_unit_id=ext_uuid,
                begin=Instant(local_datetime(2024, 1, 1, 11)),
                end=Instant(local_datetime(2024, 1, 1, 15)),
                access_code_valid_minutes_before=0,
                access_code_valid_minutes_after=0,
            ),
        ],
    )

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
        reservation_unit__ext_uuid=ext_uuid,
        reservations__type=ReservationTypeChoice.SEASONAL,
        allocated_time_slot__day_of_the_week=Weekday.MONDAY,
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )

    assert reservation_series.allocated_time_slot is not None
    section = reservation_series.allocated_time_slot.reservation_unit_option.application_section

    EmailService.send_seasonal_booking_access_code_changed_email(section)

    assert len(outbox) == 1

    assert outbox[0].subject == "The door code of your booking has changed"
    assert sorted(outbox[0].bcc) == ["contact@email.com", "user@email.com"]


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_access_code_changed__send_email__results_not_sent(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    user = UserFactory.create(email="user@email.com")
    application_round = ApplicationRoundFactory.create_in_status_handled()
    application = ApplicationFactory.create(
        user=user,
        contact_person_email="contact@email.com",
        sent_at=local_datetime(),
        application_round=application_round,
    )
    reservation_series = create_reservation_series(
        user=user,
        reservations__type=ReservationTypeChoice.SEASONAL,
        allocated_time_slot__day_of_the_week=Weekday.MONDAY,
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )

    assert reservation_series.allocated_time_slot is not None
    section = reservation_series.allocated_time_slot.reservation_unit_option.application_section

    EmailService.send_seasonal_booking_access_code_changed_email(section)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
def test_seasonal_booking_access_code_changed__send_email__no_reservations(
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
    reservation_series = ReservationSeriesFactory.create(
        user=user,
        allocated_time_slot__day_of_the_week=Weekday.MONDAY,
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )

    assert reservation_series.allocated_time_slot is not None
    section = reservation_series.allocated_time_slot.reservation_unit_option.application_section

    EmailService.send_seasonal_booking_access_code_changed_email(section)

    assert len(outbox) == 0


@pytest.mark.django_db
@freeze_time("2024-01-01 12:00:00+02:00")
@patch_method(SentryLogger.log_message)
def test_seasonal_booking_access_code_changed__send_email__no_recipients(
    settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    application = ApplicationFactory.create(
        user__email="",
        contact_person_email=None,
        sent_at=local_datetime(),
        application_round=application_round,
    )
    reservation_series = create_reservation_series(
        user__email="",
        reservations__type=ReservationTypeChoice.SEASONAL,
        allocated_time_slot__day_of_the_week=Weekday.MONDAY,
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )

    assert reservation_series.allocated_time_slot is not None
    section = reservation_series.allocated_time_slot.reservation_unit_option.application_section

    EmailService.send_seasonal_booking_access_code_changed_email(section)

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert (
        as_mock(SentryLogger.log_message).call_args.args[0]
        == "No recipients for the 'seasonal booking access code changed' email"
    )
