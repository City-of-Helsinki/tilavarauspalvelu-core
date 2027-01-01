import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from graphene_django_extensions.testing import build_query

from tilavarauspalvelu.enums import PaymentType, PriceComponentKind, PriceUnit, UserRoleChoice
from tilavarauspalvelu.models import PriceComponent
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date, local_datetime

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    TaxLevelFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from tilavarauspalvelu.models import PricingGroup

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


LINE_FIELDS = (
    "descriptionFi descriptionEn descriptionSv quantity priceUnit unitAmount amount taxPercentage "
    "materialPriceDescriptionFi materialPriceDescriptionEn materialPriceDescriptionSv"
)
PRICE_FIELDS = f"lines {{ {LINE_FIELDS} }} total canApplyForDiscount paymentType"

PREVIEW_QUERY = f"""
    query ($input: PricingGroupPricePreviewSerializerInput!) {{
        pricingGroupPricePreview(input: $input) {{
            price {{ {PRICE_FIELDS} }}
            errors {{ code message begin end }}
        }}
    }}
"""


def preview(
    graphql: GraphQLClient,
    *,
    pricing_group: PricingGroup,
    begins_at: datetime.datetime,
    ends_at: datetime.datetime,
    components: list[dict[str, Any]] | None = None,
    deleted_components: list[int] | None = None,
    price_option: int | None = None,
) -> Any:
    input_data: dict[str, Any] = {
        "pricingGroup": pricing_group.pk,
        "priceOption": price_option,
        "beginsAt": begins_at.isoformat(),
        "endsAt": ends_at.isoformat(),
    }
    if components is not None:
        input_data["components"] = components
    if deleted_components is not None:
        input_data["deletedComponents"] = deleted_components

    return graphql(PREVIEW_QUERY, variables={"input": input_data})


# ── Preview ──


def test_pricing_group__price_preview__no_changes_gives_the_reservation_price(graphql: GraphQLClient) -> None:
    today = local_date()
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Aikuiset")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=adults,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(20),
        price_unit=PriceUnit.PER_HOUR,
        tax_level__rates__percentage=Decimal("25.5"),
        material_price_description_fi="Materiaali",
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        is_adjustable=False,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(5),
        price_unit=PriceUnit.FIXED,
        tax_level__rates__percentage=Decimal(0),
    )
    reservation_unit = ReservationUnitFactory.create(payment_type=PaymentType.ON_SITE)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=today - datetime.timedelta(days=10),
    )
    graphql.login_with_superuser()

    begins_at = local_datetime(today.year, today.month, today.day, 10) + datetime.timedelta(days=2)
    ends_at = begins_at + datetime.timedelta(hours=2)

    price_query = build_query(
        "reservationPrice",
        fields=PRICE_FIELDS,
        reservation_unit=reservation_unit.pk,
        price_option=adults.pk,
        begins_at=begins_at.isoformat(),
        ends_at=ends_at.isoformat(),
    )
    price_response = graphql(price_query)
    assert price_response.has_errors is False, price_response

    response = preview(
        graphql,
        pricing_group=pricing_group,
        price_option=adults.pk,
        begins_at=begins_at,
        ends_at=ends_at,
    )

    assert response.has_errors is False, response
    assert response.first_query_object["errors"] == []

    reservation_price = price_response.first_query_object
    preview_price = response.first_query_object["price"]
    assert preview_price["lines"] == reservation_price["lines"]
    assert preview_price["total"] == reservation_price["total"] == "45.00"
    assert preview_price["canApplyForDiscount"] == reservation_price["canApplyForDiscount"]
    assert preview_price["paymentType"] is None


def test_pricing_group__price_preview__changed_and_new_components(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.PER_DAY,
        tax_level__rates__percentage=Decimal(0),
    )
    graphql.login_with_superuser()

    components = [
        {"pk": active.pk, "amount": "15.00", "validUntil": change_date.isoformat()},
        {
            "validFrom": change_date.isoformat(),
            "amount": "40.00",
            "priceUnit": PriceUnit.PER_DAY,
            "taxLevel": active.tax_level.pk,
        },
    ]
    begins_at = local_datetime(change_date.year, change_date.month, change_date.day) - datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        components=components,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(days=2),
    )

    assert response.has_errors is False, response
    price = response.first_query_object["price"]
    assert [(line["unitAmount"], line["quantity"], line["amount"]) for line in price["lines"]] == [
        ("15.00", "1.0000", "15.00"),
        ("40.00", "1.0000", "40.00"),
    ]
    assert price["total"] == "55.00"
    assert response.first_query_object["errors"] == []

    active.refresh_from_db()
    assert active.amount == Decimal(10)
    assert active.valid_until is None
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1


def test_pricing_group__price_preview__deleted_component(graphql: GraphQLClient) -> None:
    today = local_date()
    change_date = today + datetime.timedelta(days=10)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        valid_until=change_date,
        amount=Decimal(10),
        price_unit=PriceUnit.FIXED,
    )
    future = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=change_date,
        amount=Decimal(30),
        price_unit=PriceUnit.FIXED,
        tax_level=active.tax_level,
    )
    graphql.login_with_superuser()

    begins_at = local_datetime(change_date.year, change_date.month, change_date.day, 10)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        components=[{"pk": active.pk, "validUntil": None}],
        deleted_components=[future.pk],
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object["price"]["total"] == "10.00"
    assert response.first_query_object["errors"] == []
    assert PriceComponent.objects.filter(pk=future.pk).exists()


def test_pricing_group__price_preview__coverage_gap(graphql: GraphQLClient) -> None:
    today = local_date()
    end_date = today + datetime.timedelta(days=10)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.FIXED,
        tax_level__rates__percentage=Decimal(0),
    )
    graphql.login_with_superuser()

    begins_at = local_datetime(today.year, today.month, today.day, 10) + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        components=[{"pk": active.pk, "validUntil": end_date.isoformat()}],
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object["price"]["total"] == "10.00"
    assert response.first_query_object["errors"] == [
        {
            "code": error_codes.PRICING_GROUP_COVERAGE_GAP.value,
            "message": f"Pricing group has no price from {end_date.isoformat()} onward.",
            "begin": end_date.isoformat(),
            "end": None,
        },
    ]


def test_pricing_group__price_preview__no_price_on_the_date(graphql: GraphQLClient) -> None:
    today = local_date()
    end_date = today + datetime.timedelta(days=10)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        valid_until=end_date,
        price_unit=PriceUnit.FIXED,
    )
    graphql.login_with_superuser()

    begins_at = local_datetime(end_date.year, end_date.month, end_date.day, 10)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "price": None,
        "errors": [
            {
                "code": error_codes.PRICING_GROUP_COVERAGE_GAP.value,
                "message": f"Pricing group has no price from {end_date.isoformat()} onward.",
                "begin": end_date.isoformat(),
                "end": None,
            },
            {
                "code": error_codes.PRICE_CALCULATION_FAILED.value,
                "message": f"Reservation unit has no price on {end_date.isoformat()}.",
                "begin": None,
                "end": None,
            },
        ],
    }


def test_pricing_group__price_preview__invalid_input(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        components=[{"validFrom": local_date().isoformat(), "amount": "10.00"}],
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.field_errors == [
        {
            "field": "components.0.nonFieldErrors",
            "message": "New price component is missing required fields: price_unit, tax_level.",
            "code": error_codes.REQUIRED_FIELD_MISSING,
        },
    ]


def test_pricing_group__price_preview__past_component_cannot_change(graphql: GraphQLClient) -> None:
    today = local_date()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    past = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=20),
        valid_until=today - datetime.timedelta(days=10),
        amount=Decimal(10),
        price_unit=PriceUnit.FIXED,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=today - datetime.timedelta(days=10),
        amount=Decimal(20),
        price_unit=PriceUnit.FIXED,
        tax_level=past.tax_level,
    )
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        components=[{"pk": past.pk, "amount": "15.00"}],
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.field_error_messages() == [f"Price component {past.pk} is in the past and cannot be changed."]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_PAST_CHANGED]


def test_pricing_group__price_preview__sales_item_missing_for_online_payment(graphql: GraphQLClient) -> None:
    today = local_date()
    begins = today - datetime.timedelta(days=10)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=begins,
        amount=Decimal(10),
        price_unit=PriceUnit.FIXED,
        sales_item=None,
    )
    reservation_unit = ReservationUnitFactory.create(payment_type=PaymentType.ONLINE, name="Sauna")
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=begins,
    )
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object["price"]["total"] == "10.00"
    assert response.first_query_object["errors"] == [
        {
            "code": error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING.value,
            "message": (
                "Paid prices need a sales item, because these reservation units are paid online: Sauna. "
                f"Price components: {component.pk} from {begins.isoformat()}."
            ),
            "begin": None,
            "end": None,
        },
    ]


@freeze_time(local_datetime(2026, 12, 1, 12))
def test_pricing_group__price_preview__removed_application_round_option(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    kids = PriceOptionFactory.create(unit_group=unit_group, name="Kids")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=adults,
        valid_from=datetime.date(2027, 1, 1),
        price_unit=PriceUnit.FIXED,
    )
    kids_component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=kids,
        valid_from=datetime.date(2027, 1, 1),
        price_unit=PriceUnit.FIXED,
    )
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

    begins_at = local_datetime(2027, 6, 1, 10)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        price_option=adults.pk,
        deleted_components=[kids_component.pk],
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object["price"] is not None
    assert response.first_query_object["errors"] == [
        {
            "code": error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED.value,
            "message": (
                "Application round 'Kesä': The change removes price options 'Kids' from the application round. "
                "Applicants can select them until the reservations of the round are made."
            ),
            "begin": None,
            "end": None,
        },
    ]


def test_pricing_group__price_preview__interval_too_long(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(days=367),
    )

    assert response.field_error_messages() == ["Reservation price can be calculated for at most 366 days."]
    assert response.field_error_codes() == [error_codes.RESERVATION_PRICE_INTERVAL_TOO_LONG]


def test_pricing_group__price_preview__interval_limit_is_real_time(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    graphql.login_with_superuser()

    # Summer time begins on 2026-03-29 and on 2027-03-28. The wall clock gives 366 days and 30 minutes,
    # but only 365 days, 23 hours and 30 minutes pass.
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=local_datetime(2026, 3, 28, 12),
        ends_at=local_datetime(2027, 3, 29, 12, 30),
    )

    assert response.has_errors is False, response


def test_pricing_group__price_preview__pricing_group_not_found(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    missing_pk = pricing_group.pk
    pricing_group.delete()
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    input_data = {
        "pricingGroup": missing_pk,
        "beginsAt": begins_at.isoformat(),
        "endsAt": (begins_at + datetime.timedelta(hours=1)).isoformat(),
    }
    response = graphql(PREVIEW_QUERY, variables={"input": input_data})

    assert response.error_message() == "Pricing group not found, or no permission to view its price preview."


def test_pricing_group__price_preview__price_option_not_found(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    price_option = PriceOptionFactory.create(unit_group=unit_group)
    missing_pk = price_option.pk
    price_option.delete()
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        price_option=missing_pk,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.field_error_messages("priceOption") == [f'Invalid pk "{missing_pk}" - object does not exist.']


def test_pricing_group__price_preview__price_option_of_other_unit_group(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=local_date() - datetime.timedelta(days=1),
        price_unit=PriceUnit.FIXED,
    )
    other_option = PriceOptionFactory.create(unit_group=UnitGroupFactory.create())
    graphql.login_with_superuser()

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        price_option=other_option.pk,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "price": None,
        "errors": [
            {
                "code": error_codes.PRICE_CALCULATION_FAILED.value,
                "message": "Price option does not belong to the unit group of the pricing group.",
                "begin": None,
                "end": None,
            },
        ],
    }


# ── Permissions ──


def test_pricing_group__price_preview__other_unit_group_admin(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.error_message() == "Pricing group not found, or no permission to view its price preview."


def test_pricing_group__price_preview__admin_of_unit_in_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.error_message() == "Pricing group not found, or no permission to view its price preview."


def test_pricing_group__price_preview__anonymous_user(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.error_message() == "Pricing group not found, or no permission to view its price preview."


def test_pricing_group__price_preview__other_unit_group_admin__invalid_input(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    other_component = PriceComponentFactory.create()
    user = UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
        deleted_components=[other_component.pk],
    )

    assert response.error_message() == "Pricing group not found, or no permission to view its price preview."


def test_pricing_group__price_preview__unit_group_admin(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=None,
        valid_from=local_date() - datetime.timedelta(days=1),
        price_unit=PriceUnit.FIXED,
        amount=Decimal(10),
        tax_level=TaxLevelFactory.create(rates__percentage=Decimal(0)),
    )
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    begins_at = local_datetime() + datetime.timedelta(days=1)
    response = preview(
        graphql,
        pricing_group=pricing_group,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
    )

    assert response.has_errors is False, response
    assert response.first_query_object["price"]["total"] == "10.00"
