from typing import TYPE_CHECKING

import pytest
from django.contrib.gis.geos import Point
from freezegun import freeze_time
from icalendar import Calendar
from rest_framework.reverse import reverse

from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models.reservation.actions import ReservationActions
from utils.date_utils import local_datetime
from utils.utils import ical_hmac_signature

from tests.factories import ReservationFactory, ReservationUnitFactory, UnitFactory, UserFactory
from tests.helpers import as_mock, patch_method

if TYPE_CHECKING:
    from pytest_django import Settings
    from rest_framework.test import APIClient

pytestmark = [
    pytest.mark.django_db,
]


@freeze_time(local_datetime(2023, 1, 1))
def test_reservation_ical(api_client: APIClient, settings: Settings) -> None:
    settings.EMAIL_VARAAMO_EXT_LINK = "https://fake.varaamo.hel.fi"
    user = UserFactory.create()

    api_client.force_authenticate(user=user)

    unit = UnitFactory.create(
        name="Caisa",
        address_street="Street",
        address_zip="12345",
        address_city="City",
        coordinates=Point(x=1.2, y=3.4),
    )
    reservation_unit = ReservationUnitFactory.create(name="Aitio", unit=unit)
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 14),
        user=user,
    )

    base_url = reverse("reservation_calendar", kwargs={"pk": reservation.pk})
    hash_sig = ical_hmac_signature(f"reservation-{reservation.pk}")
    url = f"{base_url}?hash={hash_sig}"

    response = api_client.get(url)

    assert response.status_code == 200, response.content

    content = response.getvalue()
    calendar = Calendar.from_ical(content)

    description = (
        "<!DOCTYPE html>"
        "<html lang='fi'>"
        "<body>"
        "<h3>"
        "Booking details"
        "</h3>"
        "<p>"
        "Aitio, Caisa, Street, 12345 City"
        "</p>"
        "<p>"
        "From: 01.01.2024 at 12:00"
        "</p>"
        "<p>"
        "To: 01.01.2024 at 14:00"
        "</p>"
        "<p>"
        "Manage your booking at Varaamo. You can check the details of your booking and "
        "Varaamo's terms of contract and cancellation on the "
        "<a href='https://fake.varaamo.hel.fi/reservations'>'My bookings'</a> page."
        "</p>"
        "</body>"
        "</html>"
    )

    assert str(calendar["VERSION"]) == "2.0"
    assert str(calendar["PRODID"]) == "-//Helsinki City//NONSGML Varaamo//FI"

    assert len(calendar.subcomponents) == 2

    timezone = calendar.subcomponents[0]
    assert timezone.name == "VTIMEZONE"

    assert str(timezone["TZID"]) == "Europe/Helsinki"
    assert len(timezone.subcomponents) == 2

    standard = timezone.subcomponents[0]
    assert standard.name == "STANDARD"
    assert standard["DTSTART"].to_ical() == b"16011028T040000"
    assert standard["RRULE"].to_ical() == b"FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10"
    assert str(standard["TZOFFSETFROM"].to_ical()) == "+0300"
    assert str(standard["TZOFFSETTO"].to_ical()) == "+0200"

    daylight = timezone.subcomponents[1]
    assert daylight.name == "DAYLIGHT"
    assert daylight["DTSTART"].to_ical() == b"16010325T030000"
    assert daylight["RRULE"].to_ical() == b"FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3"
    assert str(daylight["TZOFFSETFROM"].to_ical()) == "+0200"
    assert str(daylight["TZOFFSETTO"].to_ical()) == "+0300"

    event = calendar.subcomponents[1]
    assert event.name == "VEVENT"

    assert str(event["UID"]) == f"varaamo.reservation.{reservation.pk}@https://fake.varaamo.hel.fi"
    assert event["DTSTART"].to_ical() == b"20240101T120000"
    assert event["DTEND"].to_ical() == b"20240101T140000"
    assert event["DTSTAMP"].to_ical() == b"20221231T220000Z"
    assert str(event["SUMMARY"]) == "Reservation for Caisa"
    assert str(event["DESCRIPTION"]) == description
    assert str(event["X-ALT-DESC"]) == description
    assert str(event["LOCATION"]) == "Street, 12345 City"
    assert str(event["GEO"].to_ical()) == "3.4;1.2"


@pytest.mark.parametrize("language", ["sv", "en"])
def test_reservation_ical__description_links_to_user_language(
    settings: Settings, api_client: APIClient, language: str
) -> None:
    settings.EMAIL_VARAAMO_EXT_LINK = "https://fake.varaamo.hel.fi"
    user = UserFactory.create(preferred_language=language)

    api_client.force_authenticate(user=user)

    unit = UnitFactory.create(
        name="Caisa",
        name_sv="Caisa",
        name_en="Caisa",
        address_street="Street",
        address_zip="12345",
        address_city="City",
    )
    reservation_unit = ReservationUnitFactory.create(name="Aitio", name_sv="Aitio", name_en="Aitio", unit=unit)
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 1, 12),
        ends_at=local_datetime(2024, 1, 1, 14),
        user=user,
    )

    base_url = reverse("reservation_calendar", kwargs={"pk": reservation.pk})
    hash_sig = ical_hmac_signature(f"reservation-{reservation.pk}")
    url = f"{base_url}?hash={hash_sig}"

    response = api_client.get(url)

    assert response.status_code == 200, response.content

    content = response.getvalue()
    calendar = Calendar.from_ical(content)

    description = (
        "<!DOCTYPE html>"
        f"<html lang='{language}'>"
        "<body>"
        "<h3>"
        "Booking details"
        "</h3>"
        "<p>"
        "Aitio, Caisa, Street, 12345 City"
        "</p>"
        "<p>"
        "From: 01.01.2024 at 12:00"
        "</p>"
        "<p>"
        "To: 01.01.2024 at 14:00"
        "</p>"
        "<p>"
        "Manage your booking at Varaamo. You can check the details of your booking and "
        "Varaamo's terms of contract and cancellation on the "
        f"<a href='https://fake.varaamo.hel.fi/{language}/reservations'>'My bookings'</a> page."
        "</p>"
        "</body>"
        "</html>"
    )

    event = calendar.subcomponents[1]
    assert str(event["DESCRIPTION"]) == description


def test_reservation_ical__without_hash(api_client: APIClient) -> None:
    user = UserFactory.create()

    api_client.force_authenticate(user=user)

    reservation = ReservationFactory.create()

    url = reverse("reservation_calendar", kwargs={"pk": reservation.pk})
    response = api_client.get(url)
    assert response.status_code == 400
    assert response.json() == {"detail": "hash is required"}


def test_reservation_ical__with_invalid_hash(api_client: APIClient) -> None:
    user = UserFactory.create()

    api_client.force_authenticate(user=user)

    reservation = ReservationFactory.create()

    base_url = reverse("reservation_calendar", kwargs={"pk": reservation.pk})
    hash_sig = ical_hmac_signature("foo")
    url = f"{base_url}?hash={hash_sig}"

    response = api_client.get(url)

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid hash signature"}


@patch_method(ReservationActions.to_ical, side_effect=MissingValueError("Internal details"))
@patch_method(SentryLogger.log_exception)
def test_reservation_ical__unexpected_error_is_not_shown(api_client: APIClient) -> None:
    reservation = ReservationFactory.create()

    base_url = reverse("reservation_calendar", kwargs={"pk": reservation.pk})
    signature = ical_hmac_signature(f"reservation-{reservation.pk}")
    response = api_client.get(f"{base_url}?hash={signature}")

    assert response.status_code == 500
    assert response.json() == {"detail": "Calendar file could not be created"}
    assert as_mock(SentryLogger.log_exception).call_count == 1
