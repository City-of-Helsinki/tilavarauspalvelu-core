import hmac
from typing import TYPE_CHECKING
from urllib import parse

import pytest
from django.conf import settings

from tilavarauspalvelu.integrations.opening_hours.hauki_link_generator import generate_hauki_link

from tests.helpers import freeze_time

if TYPE_CHECKING:
    from pytest_django import Settings

VALID_SIGNATURE = "87cbd7cc4f1730cb71094d2648e79045d0dde31e1025695b69f4d76c301e4f20"
ORGANIZATION = settings.HAUKI_ORGANISATION_ID


@freeze_time("2021-01-01T14:00:00Z")
def test__hauki__link_generation__signature() -> None:
    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id=ORGANIZATION)
    params = dict(parse.parse_qsl(link))

    assert hmac.compare_digest(VALID_SIGNATURE, params["hsa_signature"]) is True


@freeze_time("2021-01-01T16:00:00Z")
def test__hauki__link_generation__signature_with_incorrect_datetime() -> None:
    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id=ORGANIZATION)
    params = dict(parse.parse_qsl(link))

    assert hmac.compare_digest(VALID_SIGNATURE, params["hsa_signature"]) is False


# The clocks move from 04:00 back to 03:00 local time at 01:00 UTC on this night.
@freeze_time("2026-10-25T00:45:00Z")
def test__hauki__link_generation__valid_until__over_daylight_saving_time_change() -> None:
    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id=ORGANIZATION)
    params = dict(parse.parse_qsl(link))

    assert params["hsa_created_at"] == "2026-10-25T03:45:00+03:00"
    assert params["hsa_valid_until"] == "2026-10-25T03:15:00+02:00"


def test__hauki__link_generation__params() -> None:
    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id=ORGANIZATION)
    params = dict(parse.parse_qsl(link))

    assert params["hsa_organization"] == settings.HAUKI_ORGANISATION_ID
    assert params["hsa_resource"] == f"{settings.HAUKI_ORIGIN_ID}:123"
    assert params["hsa_username"] == "foo@bar.com"


@pytest.mark.parametrize("setting", ["HAUKI_ADMIN_UI_URL", "HAUKI_SECRET", "HAUKI_ORIGIN_ID"])
def test__hauki__link_generation__missing_settings_values(settings: Settings, setting: str) -> None:
    setattr(settings, setting, None)

    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id=ORGANIZATION)

    assert link is None


def test__hauki__link_generation__organization_none() -> None:
    link = generate_hauki_link(reservation_unit_uuid="123", user_email="foo@bar.com", organization_id="")

    assert link is None
