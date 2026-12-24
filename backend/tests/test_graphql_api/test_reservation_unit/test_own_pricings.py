import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import PaymentType, PriceComponentKind, PriceUnit
from tilavarauspalvelu.models import PriceComponent, PricingGroup, ReservationUnit, ReservationUnitPricingGroup
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    SalesItemFactory,
    TaxLevelFactory,
    UnitGroupFactory,
)

from .helpers import CREATE_MUTATION, UPDATE_MUTATION, get_create_draft_input_data, get_non_draft_update_input_data

if TYPE_CHECKING:
    from tilavarauspalvelu.models import SalesItem, TaxLevel

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def own_pricing_input(
    *,
    begins: datetime.date,
    amount: str,
    tax_level: TaxLevel,
    sales_item: SalesItem | None = None,
    pk: int | None = None,
) -> dict:
    data = {
        "begins": begins.isoformat(),
        "amount": amount,
        "priceUnit": PriceUnit.PER_HOUR.name,
        "taxLevel": tax_level.pk,
        "salesItem": sales_item.pk if sales_item is not None else None,
        "canApplyForDiscount": True,
        "materialPriceDescriptionFi": "",
        "materialPriceDescriptionEn": "",
        "materialPriceDescriptionSv": "",
    }
    if pk is not None:
        data["pk"] = pk
    return data


# ── Create ──


def test_reservation_unit__own_pricings__create(graphql: GraphQLClient) -> None:
    today = local_date()

    tax_level = TaxLevelFactory.create()
    sales_item = SalesItemFactory.create(tax_level=tax_level)

    graphql.login_with_superuser()

    input_data = get_create_draft_input_data(
        paymentType=PaymentType.ONLINE,
        ownPricings=[own_pricing_input(begins=today, amount="10.00", tax_level=tax_level, sales_item=sales_item)],
    )
    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    reservation_unit = ReservationUnit.objects.get(pk=response.first_query_object["pk"])
    assert reservation_unit.payment_type == PaymentType.ONLINE

    rows = list(ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit))
    assert len(rows) == 1
    assert rows[0].begins == today
    assert rows[0].pricing_group.unit_group is None
    assert rows[0].pricing_group.name_fi == "Name FI"

    components = list(PriceComponent.objects.filter(pricing_group=rows[0].pricing_group))
    assert len(components) == 1
    assert components[0].valid_from == today
    assert components[0].valid_until is None
    assert components[0].amount == Decimal(10)
    assert components[0].can_apply_for_discount is True
    assert components[0].tax_level == tax_level
    assert components[0].sales_item == sales_item


def test_reservation_unit__own_pricings__paid_online_needs_sales_item(graphql: GraphQLClient) -> None:
    today = local_date()

    graphql.login_with_superuser()

    input_data = get_create_draft_input_data(
        paymentType=PaymentType.ONLINE,
        ownPricings=[own_pricing_input(begins=today, amount="10.00", tax_level=TaxLevelFactory.create())],
    )
    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING]
    assert not ReservationUnit.objects.exists()


def test_reservation_unit__own_pricings__paid_on_site_needs_no_sales_item(graphql: GraphQLClient) -> None:
    today = local_date()

    graphql.login_with_superuser()

    input_data = get_create_draft_input_data(
        paymentType=PaymentType.ON_SITE,
        ownPricings=[own_pricing_input(begins=today, amount="10.00", tax_level=TaxLevelFactory.create())],
    )
    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    component = PriceComponent.objects.get()
    assert component.sales_item is None


def test_reservation_unit__own_pricings__payment_type_cannot_change_to_online_without_sales_items(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True, payment_type=PaymentType.ON_SITE)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today - datetime.timedelta(days=10))

    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "paymentType": PaymentType.ONLINE}
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING]

    reservation_unit.refresh_from_db()
    assert reservation_unit.payment_type == PaymentType.ON_SITE


# ── Update ──


def test_reservation_unit__own_pricings__first_pricing_can_begin_in_the_past(graphql: GraphQLClient) -> None:
    begins = local_date() - datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [own_pricing_input(begins=begins, amount="10.00", tax_level=TaxLevelFactory.create())],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    row = ReservationUnitPricingGroup.objects.get(reservation_unit=reservation_unit)
    assert row.begins == begins
    assert list(row.pricing_group.components.values_list("valid_from", flat=True)) == [begins]


def test_reservation_unit__own_pricings__add_future_pricing(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk),
            own_pricing_input(begins=future_date, amount="20.00", tax_level=TaxLevelFactory.create()),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group).order_by("valid_from"))
    assert len(components) == 2
    assert components[0].pk == active.pk
    assert components[0].valid_until == future_date
    assert components[1].valid_from == future_date
    assert components[1].valid_until is None
    assert components[1].amount == Decimal(20)


def test_reservation_unit__own_pricings__change_active_pricing_amount(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(100),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    assert PriceComponent.objects.get(pk=active.pk).amount == Decimal(10)


def test_reservation_unit__own_pricings__active_pricing_begins_cannot_be_changed(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )

    graphql.login_with_superuser()

    new_begins = today - datetime.timedelta(days=5)
    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=new_begins, amount="10.00", tax_level=active.tax_level, pk=active.pk),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_ACTIVE_VALID_FROM_CHANGED]

    assert PriceComponent.objects.get(pk=active.pk).valid_from == today - datetime.timedelta(days=10)


@pytest.mark.parametrize(
    ("field_name", "required_type"),
    [
        ("canApplyForDiscount", "Boolean!"),
        ("materialPriceDescriptionFi", "String!"),
        ("materialPriceDescriptionEn", "String!"),
        ("materialPriceDescriptionSv", "String!"),
    ],
)
def test_reservation_unit__own_pricings__discount_flag_and_descriptions_are_required(
    graphql: GraphQLClient,
    field_name: str,
    required_type: str,
) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
        material_price_description_fi="Materiaali",
    )

    graphql.login_with_superuser()

    pricing = own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk)
    del pricing[field_name]
    input_data = {"pk": reservation_unit.pk, "ownPricings": [pricing]}
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.error_message() == (
        f"Variable '$input' got invalid value {pricing} at 'input.ownPricings[0]'; "
        f"Field '{field_name}' of required type '{required_type}' was not provided."
    )

    saved_component = PriceComponent.objects.get(pk=active.pk)
    assert saved_component.can_apply_for_discount is True
    assert saved_component.material_price_description_fi == "Materiaali"


def test_reservation_unit__own_pricings__remove_future_pricing(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        valid_until=future_date,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=future_date)

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk)
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group))
    assert components == [active]
    assert components[0].valid_until is None


def test_reservation_unit__own_pricings__future_surcharge_is_kept(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=future_date,
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk)
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group).order_by("pk"))
    assert components == [active, surcharge]


def test_reservation_unit__own_pricings__future_surcharge_cannot_become_a_base_price(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=future_date,
        amount=Decimal(5),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk),
            own_pricing_input(begins=future_date, amount="20.00", tax_level=surcharge.tax_level, pk=surcharge.pk),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_KIND_CHANGED]

    surcharge = PriceComponent.objects.get(pk=surcharge.pk)
    assert surcharge.kind == PriceComponentKind.SURCHARGE
    assert surcharge.amount == Decimal(5)


# ── Pricing group rules ──


def test_reservation_unit__own_pricings__switch_from_shared_group(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=today)

    graphql.login_with_superuser()

    tax_level = TaxLevelFactory.create()
    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [own_pricing_input(begins=future_date, amount="20.00", tax_level=tax_level)],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    rows = list(ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).order_by("begins"))
    assert [(row.pricing_group_id, row.begins) for row in rows] == [
        (shared_group.pk, today),
        (rows[1].pricing_group_id, future_date),
    ]
    assert rows[1].pricing_group.unit_group is None

    components = list(PriceComponent.objects.filter(pricing_group=rows[1].pricing_group))
    assert len(components) == 1
    assert components[0].valid_from == future_date
    assert components[0].valid_until is None
    assert components[0].amount == Decimal(20)

    assert PriceComponent.objects.filter(pricing_group=shared_group).count() == 1


def test_reservation_unit__own_pricings__switch_from_shared_group_during_application_round(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=today)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[reservation_unit],
        reservation_period_begin_date=today + datetime.timedelta(days=30),
        reservation_period_end_date=today + datetime.timedelta(days=90),
    )

    graphql.login_with_superuser()

    own_prices_begin = today + datetime.timedelta(days=60)
    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [own_pricing_input(begins=own_prices_begin, amount="20.00", tax_level=TaxLevelFactory.create())],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.field_error_codes() == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT]
    rows = ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit)
    assert [(row.pricing_group_id, row.begins) for row in rows] == [(shared_group.pk, today)]
    assert PricingGroup.objects.filter(unit_group=None).count() == 0


def test_reservation_unit__own_pricings__change_future_own_group_after_shared_group(graphql: GraphQLClient) -> None:
    today = local_date()
    future_date = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=today)
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=future_date,
    )
    own_component = PriceComponentFactory.create(pricing_group=own_group, valid_from=future_date, amount=Decimal(20))

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(
                pk=own_component.pk,
                begins=future_date,
                amount="30.00",
                tax_level=own_component.tax_level,
            ),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 2

    own_component.refresh_from_db()
    assert own_component.amount == Decimal(30)


def test_reservation_unit__own_pricings__first_pricing_moves_the_first_future_own_group(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    own_group_begins = today + datetime.timedelta(days=30)
    first_pricing_begins = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=own_group_begins,
    )
    own_component = PriceComponentFactory.create(
        pricing_group=own_group,
        valid_from=own_group_begins,
        amount=Decimal(20),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(
                pk=own_component.pk,
                begins=first_pricing_begins,
                amount="30.00",
                tax_level=own_component.tax_level,
            ),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    rows = ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit)
    assert [(row.pricing_group_id, row.begins) for row in rows] == [(own_group.pk, first_pricing_begins)]

    components = list(PriceComponent.objects.filter(pricing_group=own_group))
    assert components == [own_component]
    assert components[0].valid_from == first_pricing_begins
    assert components[0].amount == Decimal(30)


def test_reservation_unit__own_pricings__first_pricing_cannot_move_own_group_into_application_round(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    own_group_begins = today + datetime.timedelta(days=60)
    round_begins = today + datetime.timedelta(days=30)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    other_reservation_unit = ReservationUnitFactory.create(is_draft=True, unit=reservation_unit.unit)
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=today)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=other_reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=own_group_begins,
    )
    own_component = PriceComponentFactory.create(
        pricing_group=own_group,
        valid_from=own_group_begins,
        amount=Decimal(20),
    )
    ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[reservation_unit, other_reservation_unit],
        reservation_period_begin_date=round_begins,
        reservation_period_end_date=today + datetime.timedelta(days=90),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(
                pk=own_component.pk,
                begins=today + datetime.timedelta(days=10),
                amount="30.00",
                tax_level=own_component.tax_level,
            ),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"Application round 'Kesä': Reservation unit {other_reservation_unit.pk} has price options 'Adults' "
            f"on {round_begins.isoformat()}, but reservation unit {reservation_unit.pk} has (none) "
            f"on {round_begins.isoformat()}. "
            f"All reservation units must have the same price options for the whole reservation period."
        ),
    ]
    assert response.field_error_codes() == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT]

    rows = ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit)
    assert [(row.pricing_group_id, row.begins) for row in rows] == [(own_group.pk, own_group_begins)]

    own_component.refresh_from_db()
    assert own_component.valid_from == own_group_begins
    assert own_component.amount == Decimal(20)


def test_reservation_unit__own_pricings__cannot_begin_before_future_own_group(graphql: GraphQLClient) -> None:
    today = local_date()
    own_group_begins = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=today)
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=own_group_begins,
    )
    own_component = PriceComponentFactory.create(
        pricing_group=own_group,
        valid_from=own_group_begins,
        amount=Decimal(20),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(
                begins=today + datetime.timedelta(days=5),
                amount="30.00",
                tax_level=TaxLevelFactory.create(),
            ),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"Own prices must begin on or after {own_group_begins.isoformat()}, "
            f"because the reservation unit uses a shared pricing group before that date."
        ),
    ]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP]

    components = list(PriceComponent.objects.filter(pricing_group=own_group))
    assert components == [own_component]
    assert components[0].valid_from == own_group_begins
    assert components[0].amount == Decimal(20)


def test_reservation_unit__own_pricings__change_active_own_group_before_shared_group(graphql: GraphQLClient) -> None:
    today = local_date()
    shared_group_begins = today + datetime.timedelta(days=10)
    future_own_group_begins = today + datetime.timedelta(days=20)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    active_own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=active_own_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=active_own_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=shared_group_begins,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=shared_group_begins)
    future_own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=future_own_group,
        begins=future_own_group_begins,
    )
    future_component = PriceComponentFactory.create(
        pricing_group=future_own_group,
        valid_from=future_own_group_begins,
        amount=Decimal(20),
    )

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="15.00", tax_level=active.tax_level, pk=active.pk),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    assert PriceComponent.objects.get(pk=active.pk).amount == Decimal(15)
    assert list(PriceComponent.objects.filter(pricing_group=future_own_group)) == [future_component]
    assert PriceComponent.objects.get(pk=future_component.pk).amount == Decimal(20)
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 3


def test_reservation_unit__own_pricings__must_begin_after_shared_group(graphql: GraphQLClient) -> None:
    today = local_date()
    shared_group_begins = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True, own_price__begins=datetime.date(2021, 1, 1))
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=shared_group_begins,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=today)

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=shared_group_begins, amount="20.00", tax_level=TaxLevelFactory.create()),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"Own prices must begin after {shared_group_begins.isoformat()}, "
            f"because the reservation unit uses a shared pricing group on that date."
        ),
    ]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP]
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 2


def test_reservation_unit__own_pricings__change_own_group_before_future_shared_group(graphql: GraphQLClient) -> None:
    today = local_date()
    new_pricing_begins = today + datetime.timedelta(days=5)
    shared_group_begins = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=own_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=shared_group_begins,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=shared_group_begins)

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk),
            own_pricing_input(begins=new_pricing_begins, amount="20.00", tax_level=TaxLevelFactory.create()),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response

    components = list(PriceComponent.objects.filter(pricing_group=own_group).order_by("valid_from"))
    assert len(components) == 2
    assert components[0].pk == active.pk
    assert components[0].valid_until == new_pricing_begins
    assert components[1].valid_from == new_pricing_begins
    assert components[1].valid_until is None
    assert components[1].amount == Decimal(20)
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 2


def test_reservation_unit__own_pricings__cannot_begin_when_next_group_is_in_use(graphql: GraphQLClient) -> None:
    today = local_date()
    shared_group_begins = today + datetime.timedelta(days=10)
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    own_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=own_group,
        begins=today - datetime.timedelta(days=10),
    )
    active = PriceComponentFactory.create(
        pricing_group=own_group,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=shared_group_begins,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=shared_group_begins)

    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [
            own_pricing_input(begins=active.valid_from, amount="10.00", tax_level=active.tax_level, pk=active.pk),
            own_pricing_input(begins=shared_group_begins, amount="20.00", tax_level=TaxLevelFactory.create()),
        ],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"Own prices must begin before {shared_group_begins.isoformat()}, "
            f"because the reservation unit uses another pricing group from that date."
        ),
    ]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_OWN_PRICING_BEGINS_IN_NEXT_PRICING_GROUP]
    assert list(PriceComponent.objects.filter(pricing_group=own_group)) == [active]


def test_reservation_unit__own_pricings__published_unit_with_shared_group_today(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=False)
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=today,
    )
    PriceComponentFactory.create(pricing_group=shared_group, price_option=None, valid_from=today)

    graphql.login_with_superuser()

    own_pricings = [
        own_pricing_input(
            begins=today + datetime.timedelta(days=10),
            amount="20.00",
            tax_level=TaxLevelFactory.create(),
        ),
    ]
    input_data = get_non_draft_update_input_data(reservation_unit, ownPricings=own_pricings)
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 2


def test_reservation_unit__own_pricings__own_group_used_by_another_reservation_unit(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create(is_draft=True)
    pricing_group = PricingGroupFactory.create(unit_group=None)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit, pricing_group=pricing_group, begins=today
    )
    ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=today)
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=today)

    graphql.login_with_superuser()

    future_date = today + datetime.timedelta(days=10)
    input_data = {
        "pk": reservation_unit.pk,
        "ownPricings": [own_pricing_input(begins=future_date, amount="20.00", tax_level=TaxLevelFactory.create())],
    }
    response = graphql(UPDATE_MUTATION, input_data=input_data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [
        "A pricing group without a unit group can be used by only one reservation unit.",
    ]
    assert response.field_error_codes() == [error_codes.PRICING_GROUP_OWN_GROUP_HAS_MANY_RESERVATION_UNITS]

    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1
