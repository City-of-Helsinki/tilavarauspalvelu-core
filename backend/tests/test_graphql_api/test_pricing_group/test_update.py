from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.typing import error_codes

from tests.factories import PricingGroupFactory, UnitFactory, UnitGroupFactory, UserFactory

from .helpers import UPDATE_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Update ──


def test_pricing_group__update__name(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(), name="Vanha")
    graphql.login_with_superuser()

    input_data = {"pk": pricing_group.pk, "nameFi": "Uusi", "nameEn": "New", "nameSv": "Ny"}
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Uusi"
    assert pricing_group.name_en == "New"
    assert pricing_group.name_sv == "Ny"


def test_pricing_group__update__unit_group_cannot_change(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    graphql.login_with_superuser()

    input_data = {"pk": pricing_group.pk, "unitGroup": UnitGroupFactory.create().pk}
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.error_message() == (
        f"Variable '$input' got invalid value {{'pk': {pricing_group.pk}, 'unitGroup': {input_data['unitGroup']}}}; "
        f"Field 'unitGroup' is not defined by type 'PricingGroupUpdateMutationInput'."
    )

    pricing_group.refresh_from_db()
    assert pricing_group.unit_group == unit_group


# ── Permissions ──


def test_pricing_group__update__anonymous_user(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(), name="Vanha")

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.error_message() == "No permission to update."
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Vanha"


def test_pricing_group__update__unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group, name="Vanha")
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.has_errors is False, response
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Uusi"


def test_pricing_group__update__other_unit_group_admin(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(), name="Vanha")
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.error_message() == "No permission to update."
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Vanha"


def test_pricing_group__update__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]), name="Vanha")
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.error_message() == "No permission to update."
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Vanha"


def test_pricing_group__update__own_group_cannot_be_renamed(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=None, name="Vanha")
    graphql.login_with_superuser()

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.field_error_messages() == [
        "An own pricing group gets its name from its reservation unit, so it cannot be renamed."
    ]
    assert response.field_error_codes() == [error_codes.PRICING_GROUP_OWN_GROUP_RENAMED]
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Vanha"


def test_pricing_group__update__general_admin(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(), name="Vanha")
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(UPDATE_MUTATION, input_data={"pk": pricing_group.pk, "nameFi": "Uusi"})

    assert response.has_errors is False, response
    pricing_group.refresh_from_db()
    assert pricing_group.name_fi == "Uusi"
