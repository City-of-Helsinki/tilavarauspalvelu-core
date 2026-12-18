import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.typing import error_codes

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitPricingGroupFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)

from .helpers import UPDATE_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Update ──


def test_price_option__update(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create(name="Aikuiset", is_active=True, is_sports_event=False)
    graphql.login_with_superuser()

    input_data = {
        "pk": option.pk,
        "nameFi": "Lapset",
        "descriptionFi": "Alle 18-vuotiaat",
        "isActive": False,
        "isSportsEvent": True,
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    option.refresh_from_db()
    assert option.name_fi == "Lapset"
    assert option.description_fi == "Alle 18-vuotiaat"
    assert option.is_active is False
    assert option.is_sports_event is True


def test_price_option__update__unit_group_cannot_change(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create()
    unit_group = option.unit_group
    graphql.login_with_superuser()

    input_data = {"pk": option.pk, "unitGroup": UnitGroupFactory.create().pk}
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.error_message() == (
        f"Variable '$input' got invalid value {{'pk': {option.pk}, 'unitGroup': {input_data['unitGroup']}}}; "
        f"Field 'unitGroup' is not defined by type 'PriceOptionUpdateMutationInput'."
    )

    option.refresh_from_db()
    assert option.unit_group == unit_group


def test_price_option__update__deactivating_option_of_application_round_is_rejected(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    option = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=datetime.date(2027, 1, 1))
    row = ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=datetime.date(2027, 1, 1))
    ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[row.reservation_unit],
        application_period_begins_at=datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2027, 2, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2027, 5, 1),
        reservation_period_end_date=datetime.date(2027, 8, 31),
    )
    graphql.login_with_superuser()

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.field_error_messages() == [
        (
            "Application round 'Kesä': The change removes price options 'Adults' from the application round. "
            "Applicants can select them until the reservations of the round are made."
        ),
    ]
    assert response.field_error_codes() == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]

    option.refresh_from_db()
    assert option.is_active is True


def test_price_option__update__changing_sports_event_of_application_round_option_is_rejected(
    graphql: GraphQLClient,
) -> None:
    unit_group = UnitGroupFactory.create()
    option = PriceOptionFactory.create(unit_group=unit_group, name="Adults", is_sports_event=False)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=datetime.date(2027, 1, 1))
    row = ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=datetime.date(2027, 1, 1))
    ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[row.reservation_unit],
        application_period_begins_at=datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2027, 2, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2027, 5, 1),
        reservation_period_end_date=datetime.date(2027, 8, 31),
    )
    graphql.login_with_superuser()

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isSportsEvent": True})

    assert response.field_error_messages() == [
        (
            "Application round 'Kesä': The change removes price options 'Adults' from the application round. "
            "Applicants can select them until the reservations of the round are made."
        ),
    ]
    assert response.field_error_codes() == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]

    option.refresh_from_db()
    assert option.is_sports_event is False


# ── Permissions ──


def test_price_option__update__anonymous_user(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create(is_active=True)

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.error_message() == "No permission to update."
    option.refresh_from_db()
    assert option.is_active is True


def test_price_option__update__unit_group_admin(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create(is_active=True)
    user = UserFactory.create_with_unit_role(unit_groups=[option.unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.has_errors is False, response
    option.refresh_from_db()
    assert option.is_active is False


def test_price_option__update__other_unit_group_admin(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create(is_active=True)
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.error_message() == "No permission to update."
    option.refresh_from_db()
    assert option.is_active is True


def test_price_option__update__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    option = PriceOptionFactory.create(is_active=True, unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.error_message() == "No permission to update."
    option.refresh_from_db()
    assert option.is_active is True


def test_price_option__update__general_admin(graphql: GraphQLClient) -> None:
    option = PriceOptionFactory.create(is_active=True)
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isActive": False})

    assert response.has_errors is False, response
    option.refresh_from_db()
    assert option.is_active is False
