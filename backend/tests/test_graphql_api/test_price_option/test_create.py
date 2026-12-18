from typing import TYPE_CHECKING, Any

import pytest

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import PriceOption
from tilavarauspalvelu.typing import error_codes

from tests.factories import UnitFactory, UnitGroupFactory, UserFactory

from .helpers import CREATE_MUTATION

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_input(unit_group: UnitGroup, **overrides: Any) -> dict[str, Any]:
    data = {
        "unitGroup": unit_group.pk,
        "name": "Aikuiset",
        "nameFi": "Aikuiset",
        "nameEn": "Adults",
        "nameSv": "Vuxna",
        "descriptionFi": "Yli 18-vuotiaat",
    }
    data.update(overrides)
    return data


# ── Create ──


def test_price_option__create(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    graphql.login_with_superuser()

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group, isSportsEvent=True))

    assert response.has_errors is False, response

    option = PriceOption.objects.get()
    assert option.unit_group == unit_group
    assert option.name_fi == "Aikuiset"
    assert option.name_en == "Adults"
    assert option.name_sv == "Vuxna"
    assert option.description_fi == "Yli 18-vuotiaat"
    assert option.is_active is True
    assert option.is_sports_event is True


def test_price_option__create__unit_group_not_used_for_pricing(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=False)
    graphql.login_with_superuser()

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.field_error_messages("unitGroup") == ["Unit group is not used for pricing."]
    assert response.field_error_codes("unitGroup") == [error_codes.UNIT_GROUP_NOT_USED_FOR_PRICING]
    assert not PriceOption.objects.exists()


# ── Permissions ──


def test_price_option__create__anonymous_user(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PriceOption.objects.exists()


def test_price_option__create__unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.has_errors is False, response
    assert PriceOption.objects.filter(unit_group=unit_group).count() == 1


def test_price_option__create__unit_group_viewer(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PriceOption.objects.exists()


def test_price_option__create__other_unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PriceOption.objects.exists()


def test_price_option__create__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True, units=[unit])
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PriceOption.objects.exists()


def test_price_option__create__general_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.has_errors is False, response
    assert PriceOption.objects.count() == 1
