import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit, UserRoleChoice
from tilavarauspalvelu.models import PriceComponent
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from tests.factories import (
    PriceComponentFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    TaxLevelFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)

from .helpers import UPDATE_COMPONENTS_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def component_input(component: PriceComponent, **overrides: Any) -> dict[str, Any]:
    data = {
        "pk": component.pk,
        "validFrom": component.valid_from.isoformat(),
        "validUntil": component.valid_until.isoformat() if component.valid_until else None,
        "amount": str(component.amount),
        "priceUnit": component.price_unit,
        "canApplyForDiscount": component.can_apply_for_discount,
        "materialPriceDescriptionFi": component.material_price_description_fi or "",
        "materialPriceDescriptionEn": component.material_price_description_en or "",
        "materialPriceDescriptionSv": component.material_price_description_sv or "",
        "taxLevel": component.tax_level.pk,
    }
    data.update(overrides)
    return data


def new_component_input() -> dict:
    return {
        "validFrom": local_date().isoformat(),
        "amount": "10.00",
        "priceUnit": PriceUnit.PER_HOUR,
        "taxLevel": TaxLevelFactory.create().pk,
    }


# ── Price change ──


def test_pricing_group__update_components__price_change_from_a_future_date(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            component_input(active, validUntil=change_date.isoformat()),
            {
                "validFrom": change_date.isoformat(),
                "amount": "20.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": active.tax_level.pk,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group).order_by("valid_from"))
    assert len(components) == 2
    assert components[0].pk == active.pk
    assert components[0].valid_until == change_date
    assert components[1].valid_from == change_date
    assert components[1].valid_until is None
    assert components[1].amount == Decimal(20)
    assert components[1].tax_level == active.tax_level


def test_pricing_group__update_components__delete_future_component(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        valid_until=change_date,
    )
    future = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=change_date)

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"pk": active.pk, "validUntil": None}],
        "deletedComponents": [future.pk],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group))
    assert components == [active]
    assert components[0].valid_until is None


def test_pricing_group__update_components__left_out_fields_keep_saved_values(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        can_apply_for_discount=True,
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {"pk": active.pk, "validUntil": change_date.isoformat()},
            {
                "validFrom": change_date.isoformat(),
                "amount": "20.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": active.tax_level.pk,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    active = PriceComponent.objects.get(pk=active.pk)
    assert active.valid_until == change_date
    assert active.amount == Decimal(10)
    assert active.can_apply_for_discount is True


# ── Surcharges ──


def test_pricing_group__update_components__add_surcharge(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {
                "kind": PriceComponentKind.SURCHARGE,
                "validFrom": change_date.isoformat(),
                "amount": "5.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": base.tax_level.pk,
                "canApplyForDiscount": True,
                "isAdjustable": False,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    surcharge = PriceComponent.objects.exclude(pk=base.pk).get(pricing_group=pricing_group)
    assert surcharge.kind == PriceComponentKind.SURCHARGE
    assert surcharge.valid_from == change_date
    assert surcharge.amount == Decimal(5)
    assert surcharge.can_apply_for_discount is True
    assert surcharge.is_adjustable is False


def test_pricing_group__update_components__new_component_is_base_and_adjustable_by_default(
    graphql: GraphQLClient,
) -> None:
    pricing_group = PricingGroupFactory.create()

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [new_component_input()],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    component = PriceComponent.objects.get(pricing_group=pricing_group)
    assert component.kind == PriceComponentKind.BASE
    assert component.is_adjustable is True


def test_pricing_group__update_components__base_component_must_be_adjustable(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{**new_component_input(), "isAdjustable": False}],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == ["A base component must be adjustable."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_BASE_NOT_ADJUSTABLE]

    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__surcharge_amount_cannot_be_negative(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {
                "kind": PriceComponentKind.SURCHARGE,
                "validFrom": (today + datetime.timedelta(days=10)).isoformat(),
                "amount": "-1.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": base.tax_level.pk,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == ["Amount cannot be negative."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_AMOUNT_NEGATIVE]

    assert list(PriceComponent.objects.filter(pricing_group=pricing_group)) == [base]


# ── Total duration condition ──


def test_pricing_group__update_components__add_surcharge_with_total_duration(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {
                "kind": PriceComponentKind.SURCHARGE,
                "validFrom": (today + datetime.timedelta(days=10)).isoformat(),
                "amount": "50.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": base.tax_level.pk,
                "minTotalDuration": int(datetime.timedelta(hours=6).total_seconds()),
                "maxTotalDuration": int(datetime.timedelta(hours=8).total_seconds()),
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    surcharge = PriceComponent.objects.exclude(pk=base.pk).get(pricing_group=pricing_group)
    assert surcharge.min_total_duration == datetime.timedelta(hours=6)
    assert surcharge.max_total_duration == datetime.timedelta(hours=8)


def test_pricing_group__update_components__left_out_total_duration_keeps_saved_value(
    graphql: GraphQLClient,
) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=today + datetime.timedelta(days=10),
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=6),
        max_total_duration=datetime.timedelta(hours=8),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"pk": surcharge.pk, "amount": "60.00"}],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    surcharge = PriceComponent.objects.get(pk=surcharge.pk)
    assert surcharge.amount == Decimal(60)
    assert surcharge.min_total_duration == datetime.timedelta(hours=6)
    assert surcharge.max_total_duration == datetime.timedelta(hours=8)


@pytest.mark.parametrize(
    ("overrides", "message", "code"),
    [
        (
            {"minTotalDuration": 0},
            "Total duration conditions must be greater than zero.",
            error_codes.PRICE_COMPONENT_TOTAL_DURATION_NOT_POSITIVE,
        ),
        (
            {"maxTotalDuration": 0},
            "Total duration conditions must be greater than zero.",
            error_codes.PRICE_COMPONENT_TOTAL_DURATION_NOT_POSITIVE,
        ),
        (
            {"kind": PriceComponentKind.BASE, "minTotalDuration": 21600},
            "A base component cannot have conditions.",
            error_codes.PRICE_COMPONENT_BASE_HAS_CONDITIONS,
        ),
        (
            {"minTotalDuration": 21600, "maxTotalDuration": 21600},
            "Minimum total duration must be less than maximum total duration.",
            error_codes.PRICE_COMPONENT_MIN_TOTAL_DURATION_NOT_BEFORE_MAX,
        ),
    ],
)
def test_pricing_group__update_components__invalid_total_duration(
    graphql: GraphQLClient,
    overrides: dict[str, Any],
    message: str,
    code: str,
) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {
                "kind": PriceComponentKind.SURCHARGE,
                "validFrom": (today + datetime.timedelta(days=10)).isoformat(),
                "amount": "50.00",
                "priceUnit": PriceUnit.FIXED,
                "taxLevel": base.tax_level.pk,
                **overrides,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [message]
    assert response.field_error_codes() == [code]

    assert list(PriceComponent.objects.filter(pricing_group=pricing_group)) == [base]


# ── Edit rules ──


def test_pricing_group__update_components__past_component_cannot_change(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    past = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=20),
        valid_until=today - datetime.timedelta(days=10),
        amount=Decimal(10),
    )
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [component_input(past, amount="99.00")],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [f"Price component {past.pk} is in the past and cannot be changed."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_PAST_CHANGED]

    assert PriceComponent.objects.get(pk=past.pk).amount == Decimal(10)


def test_pricing_group__update_components__active_component_amount_can_change(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [component_input(active, amount="99.00")],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    assert PriceComponent.objects.get(pk=active.pk).amount == Decimal(99)


def test_pricing_group__update_components__active_component_start_cannot_change(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    new_valid_from = today - datetime.timedelta(days=5)
    input_data = {
        "pk": pricing_group.pk,
        "components": [component_input(active, validFrom=new_valid_from.isoformat())],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [
        f"Price component {active.pk} is active. Its start date cannot be changed.",
    ]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_ACTIVE_VALID_FROM_CHANGED]

    assert PriceComponent.objects.get(pk=active.pk).valid_from == today - datetime.timedelta(days=10)


def test_pricing_group__update_components__component_of_another_group(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))
    other = PriceComponentFactory.create(valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"pk": other.pk, "validUntil": None}],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [f"Price component {other.pk} does not belong to this pricing group."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP]

    assert PriceComponent.objects.get(pk=other.pk).pricing_group != pricing_group


def test_pricing_group__update_components__component_changed_and_deleted(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        valid_until=change_date,
    )
    future = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=change_date, amount=Decimal(10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"pk": future.pk, "amount": "99.00"}],
        "deletedComponents": [future.pk],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [f"Price component {future.pk} is given more than once."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_GIVEN_TWICE]

    assert PriceComponent.objects.get(pk=future.pk).amount == Decimal(10)


def test_pricing_group__update_components__component_changed_twice(graphql: GraphQLClient) -> None:
    today = local_date()

    pricing_group = PricingGroupFactory.create()
    future = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today + datetime.timedelta(days=10),
        amount=Decimal(10),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"pk": future.pk, "amount": "20.00"}, {"pk": future.pk, "amount": "30.00"}],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [f"Price component {future.pk} is given more than once."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_GIVEN_TWICE]

    assert PriceComponent.objects.get(pk=future.pk).amount == Decimal(10)


def test_pricing_group__update_components__coverage_errors_are_returned(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)

    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [component_input(active, validUntil=change_date.isoformat())],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [
        f"Pricing group has no price from {change_date.isoformat()} onward.",
    ]
    assert response.field_error_codes() == [error_codes.PRICING_GROUP_COVERAGE_GAP]

    assert PriceComponent.objects.get(pk=active.pk).valid_until is None


def test_pricing_group__update_components__constraint_errors_have_codes(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [
            {
                "validFrom": local_date().isoformat(),
                "amount": "-1.00",
                "priceUnit": PriceUnit.PER_HOUR,
                "taxLevel": TaxLevelFactory.create().pk,
            },
        ],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == ["Amount cannot be negative."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_AMOUNT_NEGATIVE]

    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__required_fields(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()

    graphql.login_with_superuser()

    input_data = {
        "pk": pricing_group.pk,
        "components": [{"validUntil": None}],
    }
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_errors == [
        {
            "field": "components.0.nonFieldErrors",
            "message": "New price component is missing required fields: valid_from, amount, price_unit, tax_level.",
            "code": error_codes.REQUIRED_FIELD_MISSING,
        },
    ]

    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


# ── Permissions ──


def test_pricing_group__update_components__anonymous_user(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__shared_group__unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1


def test_pricing_group__update_components__shared_group__other_unit_group_admin(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__shared_group__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__shared_group__unit_group_viewer(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.VIEWER)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__own_group__unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=local_date(),
    )
    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit], role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1


def test_pricing_group__update_components__own_group__other_unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=local_date(),
    )
    other_reservation_unit = ReservationUnitFactory.create()
    user = UserFactory.create_with_unit_role(units=[other_reservation_unit.unit], role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_pricing_group__update_components__general_admin(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)

    graphql.force_login(user)

    input_data = {"pk": pricing_group.pk, "components": [new_component_input()]}
    response = graphql(UPDATE_COMPONENTS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1
