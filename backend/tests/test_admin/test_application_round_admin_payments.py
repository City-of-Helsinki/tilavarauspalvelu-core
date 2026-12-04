from __future__ import annotations

import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from django.urls import reverse

from tilavarauspalvelu.models import ApplicationRound
from utils.date_utils import DEFAULT_TIMEZONE

from tests.factories import (
    ApplicationRoundFactory,
    PaymentMerchantFactory,
    PriceComponentFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UserFactory,
)
from tests.test_admin.helpers import collect_admin_form_errors, round_form_data

if TYPE_CHECKING:
    from rest_framework.test import APIClient

    from tilavarauspalvelu.models import ReservationUnit

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


JAN_1 = datetime.date(2027, 1, 1)


# ── Helpers ──


def create_unit_with_price(*, name: str, amount: Decimal) -> ReservationUnit:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, amount=amount)

    reservation_unit = ReservationUnitFactory.create(name=name)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    return reservation_unit


# ── Paid and free reservation units ──


def test_application_round_admin__create_with_paid_units(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    first_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))
    second_unit = create_unit_with_price(name="Kenttä 2", amount=Decimal(20))

    url = reverse("admin:tilavarauspalvelu_applicationround_add")
    data = round_form_data(name="Kesä", reservation_unit_pks=[first_unit.pk, second_unit.pk])
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302, response.content
    application_round = ApplicationRound.objects.get(name_fi="Kesä")
    assert set(application_round.reservation_units.all()) == {first_unit, second_unit}


def test_application_round_admin__create_with_paid_and_free_units_is_rejected(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    paid_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))
    free_unit = create_unit_with_price(name="Kenttä 2", amount=Decimal(0))
    unit_without_pricing = ReservationUnitFactory.create(name="Kenttä 3")

    url = reverse("admin:tilavarauspalvelu_applicationround_add")
    data = round_form_data(
        name="Kesä",
        reservation_unit_pks=[paid_unit.pk, free_unit.pk, unit_without_pricing.pk],
    )

    errors: list[dict[str, Any]] = []
    with collect_admin_form_errors(errors):
        response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert errors == [
        {
            "code": "",
            "message": (
                "An application round cannot have both paid and free reservation units. "
                "Paid in the reservation period: Kenttä 1. Free in the reservation period: Kenttä 2, Kenttä 3."
            ),
        },
    ]
    assert not ApplicationRound.objects.filter(name_fi="Kesä").exists()


def test_application_round_admin__add_free_unit_to_paid_round_is_rejected(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    paid_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))
    free_unit = create_unit_with_price(name="Kenttä 2", amount=Decimal(0))
    application_round = ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[paid_unit],
        application_period_begins_at=datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2027, 2, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2027, 5, 1),
        reservation_period_end_date=datetime.date(2027, 8, 31),
    )

    url = reverse("admin:tilavarauspalvelu_applicationround_change", args=[application_round.pk])
    data = round_form_data(name="Kesä", reservation_unit_pks=[paid_unit.pk, free_unit.pk])

    errors: list[dict[str, Any]] = []
    with collect_admin_form_errors(errors):
        response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert errors == [
        {
            "code": "",
            "message": (
                "An application round cannot have both paid and free reservation units. "
                "Paid in the reservation period: Kenttä 1. Free in the reservation period: Kenttä 2."
            ),
        },
    ]
    application_round.refresh_from_db()
    assert list(application_round.reservation_units.all()) == [paid_unit]


# ── Confirmation deadline and subscription merchant ──


def test_application_round_admin__confirmation_deadline_without_time_is_end_of_day(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    reservation_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))

    url = reverse("admin:tilavarauspalvelu_applicationround_add")
    data = round_form_data(name="Kesä", reservation_unit_pks=[reservation_unit.pk])
    data["confirmation_deadline_0"] = "2027-03-15"
    data["confirmation_deadline_1"] = ""
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302, response.content
    application_round = ApplicationRound.objects.get(name_fi="Kesä")
    assert application_round.confirmation_deadline == datetime.datetime(2027, 3, 15, 21, 59, tzinfo=datetime.UTC)


def test_application_round_admin__confirmation_deadline_with_time(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    reservation_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))

    url = reverse("admin:tilavarauspalvelu_applicationround_add")
    data = round_form_data(name="Kesä", reservation_unit_pks=[reservation_unit.pk])
    data["confirmation_deadline_0"] = "2027-04-15"
    data["confirmation_deadline_1"] = "12:00:00"
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302, response.content
    application_round = ApplicationRound.objects.get(name_fi="Kesä")
    assert application_round.confirmation_deadline == datetime.datetime(2027, 4, 15, 9, 0, tzinfo=datetime.UTC)


def test_application_round_admin__confirmation_deadline_with_time_only_is_rejected(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    reservation_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))

    url = reverse("admin:tilavarauspalvelu_applicationround_add")
    data = round_form_data(name="Kesä", reservation_unit_pks=[reservation_unit.pk])
    data["confirmation_deadline_0"] = ""
    data["confirmation_deadline_1"] = "12:00:00"

    errors: list[dict[str, Any]] = []
    with collect_admin_form_errors(errors):
        response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert errors == [{"code": "", "message": "Enter a complete value."}]
    assert not ApplicationRound.objects.filter(name_fi="Kesä").exists()


def test_application_round_admin__change_confirmation_deadline_and_merchant(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    reservation_unit = create_unit_with_price(name="Kenttä 1", amount=Decimal(10))
    old_merchant = PaymentMerchantFactory.create()
    new_merchant = PaymentMerchantFactory.create()
    application_round = ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[reservation_unit],
        application_period_begins_at=datetime.datetime(2027, 1, 1, tzinfo=DEFAULT_TIMEZONE),
        application_period_ends_at=datetime.datetime(2027, 2, 1, tzinfo=DEFAULT_TIMEZONE),
        reservation_period_begin_date=datetime.date(2027, 5, 1),
        reservation_period_end_date=datetime.date(2027, 8, 31),
        confirmation_deadline=datetime.datetime(2027, 3, 1, 12, tzinfo=DEFAULT_TIMEZONE),
        subscription_merchant=old_merchant,
    )

    url = reverse("admin:tilavarauspalvelu_applicationround_change", args=[application_round.pk])
    data = round_form_data(name="Kesä", reservation_unit_pks=[reservation_unit.pk])
    data["confirmation_deadline_0"] = "2027-03-20"
    data["confirmation_deadline_1"] = "16:00:00"
    data["subscription_merchant"] = str(new_merchant.pk)
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302, response.content
    application_round.refresh_from_db()
    assert application_round.confirmation_deadline == datetime.datetime(2027, 3, 20, 14, 0, tzinfo=datetime.UTC)
    assert application_round.subscription_merchant == new_merchant
