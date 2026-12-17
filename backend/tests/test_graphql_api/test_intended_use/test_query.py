from typing import TYPE_CHECKING

import pytest

from tests.factories import IntendedUseFactory

from .helpers import intended_uses_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_intended_use__query(graphql: GraphQLClient) -> None:
    intended_use = IntendedUseFactory.create()

    graphql.login_with_superuser()

    fields = """
        pk
        nameFi
        nameEn
        nameSv
        imageUrl
        smallUrl
        rank
    """
    query = intended_uses_query(fields=fields)
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": intended_use.pk,
        "nameFi": intended_use.name_fi,
        "nameEn": intended_use.name_en,
        "nameSv": intended_use.name_sv,
        "imageUrl": None,
        "smallUrl": None,
        "rank": intended_use.rank,
    }


def test_intended_use__order__by_rank(graphql: GraphQLClient) -> None:
    intended_use_1 = IntendedUseFactory.create(rank=1)
    intended_use_2 = IntendedUseFactory.create(rank=3)
    intended_use_3 = IntendedUseFactory.create(rank=2)

    graphql.login_with_superuser()

    query = intended_uses_query(order_by="rankDesc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": intended_use_2.pk}
    assert response.first_query_object[1] == {"pk": intended_use_3.pk}
    assert response.first_query_object[2] == {"pk": intended_use_1.pk}


def test_intended_use__query__archived_intended_uses_are_excluded(graphql: GraphQLClient) -> None:
    intended_use = IntendedUseFactory.create()
    IntendedUseFactory.create(is_archived=True)

    query = intended_uses_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": intended_use.pk}]
