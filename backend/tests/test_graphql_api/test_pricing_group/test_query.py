from __future__ import annotations

import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from graphql_relay import to_global_id

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit

from tests.factories import PriceComponentFactory, PriceOptionFactory, PricingGroupFactory, UnitGroupFactory

from .helpers import pricing_group_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Pricing group ──


def test_pricing_group__query__components_and_options(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group, name="Sports 1")
    option = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=option,
        valid_from=datetime.date(2026, 1, 1),
        amount=Decimal("12.50"),
        price_unit=PriceUnit.PER_HOUR,
    )

    fields = """
        pk
        nameFi
        components {
            pk
            validFrom
            validUntil
            amount
            priceUnit
            priceOption { pk nameFi }
            taxLevel { pk currentPercentage }
        }
    """
    query = pricing_group_query(fields=fields, id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": pricing_group.pk,
        "nameFi": "Sports 1",
        "components": [
            {
                "pk": component.pk,
                "validFrom": "2026-01-01",
                "validUntil": None,
                "amount": "12.50",
                "priceUnit": PriceUnit.PER_HOUR,
                "priceOption": {"pk": option.pk, "nameFi": "Adults"},
                "taxLevel": {"pk": component.tax_level.pk, "currentPercentage": "25.50"},
            },
        ],
    }


def test_pricing_group__query__total_duration_condition(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=datetime.date(2026, 1, 1))
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=datetime.date(2026, 1, 1),
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=6),
        max_total_duration=datetime.timedelta(hours=8),
    )

    fields = """
        components {
            pk
            minTotalDuration
            maxTotalDuration
        }
    """
    query = pricing_group_query(fields=fields, id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "components": [
            {"pk": base.pk, "minTotalDuration": None, "maxTotalDuration": None},
            {"pk": surcharge.pk, "minTotalDuration": 21600, "maxTotalDuration": 28800},
        ],
    }
