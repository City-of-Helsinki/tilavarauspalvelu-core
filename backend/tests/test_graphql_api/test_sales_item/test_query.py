from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import SalesItemFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_sales_items__query(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create(name="Tilavuokra", material="12345678", main_ledger_account="340025")

    query = build_query("salesItemsAll", fields="pk name taxLevel { pk }")
    response = graphql(query)

    assert response.has_errors is False, response.errors

    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": sales_item.pk,
        "name": "Tilavuokra",
        "taxLevel": {"pk": sales_item.tax_level.pk},
    }


def test_sales_items__query__archived_sales_items_are_excluded(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create()
    SalesItemFactory.create(is_archived=True)

    query = build_query("salesItemsAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": sales_item.pk}]
