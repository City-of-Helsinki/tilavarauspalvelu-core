from typing import TYPE_CHECKING, Any

import pytest

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import PricingGroup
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


def create_input(unit_group: UnitGroup | None) -> dict[str, Any]:
    return {
        "unitGroup": unit_group.pk if unit_group is not None else None,
        "name": "Uimahallit",
        "nameFi": "Uimahallit",
        "nameEn": "Swimming halls",
        "nameSv": "Simhallar",
    }


# ── Create ──


def test_pricing_group__create(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    graphql.login_with_superuser()

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.has_errors is False, response

    pricing_group = PricingGroup.objects.get()
    assert pricing_group.unit_group == unit_group
    assert pricing_group.name_fi == "Uimahallit"
    assert pricing_group.name_en == "Swimming halls"
    assert pricing_group.name_sv == "Simhallar"


def test_pricing_group__create__unit_group_not_used_for_pricing(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=False)
    graphql.login_with_superuser()

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.field_error_messages("unitGroup") == ["Unit group is not used for pricing."]
    assert response.field_error_codes("unitGroup") == [error_codes.UNIT_GROUP_NOT_USED_FOR_PRICING]
    assert not PricingGroup.objects.exists()


def test_pricing_group__create__unit_group_is_required(graphql: GraphQLClient) -> None:
    graphql.login_with_superuser()

    response = graphql(CREATE_MUTATION, input_data=create_input(None))

    assert response.error_message() == (
        "Variable '$input' got invalid value None at 'input.unitGroup'; "
        "Expected non-nullable type 'Int!' not to be None."
    )
    assert not PricingGroup.objects.exists()


# ── Permissions ──


def test_pricing_group__create__anonymous_user(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PricingGroup.objects.exists()


def test_pricing_group__create__unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.has_errors is False, response
    assert PricingGroup.objects.filter(unit_group=unit_group).count() == 1


def test_pricing_group__create__unit_group_viewer(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PricingGroup.objects.exists()


def test_pricing_group__create__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True, units=[unit])
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.error_message() == "No permission to create."
    assert not PricingGroup.objects.exists()


def test_pricing_group__create__general_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(CREATE_MUTATION, input_data=create_input(unit_group))

    assert response.has_errors is False, response
    assert PricingGroup.objects.count() == 1
