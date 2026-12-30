from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import ReservationPurposeFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_purpose__query(graphql: GraphQLClient) -> None:
    res_purpose = ReservationPurposeFactory.create()

    graphql.login_with_superuser()

    fields = """
        pk
        nameFi
        nameSv
        nameEn
        rank
    """
    query = build_query("reservationPurposesAll", fields=fields)
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": res_purpose.pk,
        "nameFi": res_purpose.name_fi,
        "nameSv": res_purpose.name_sv,
        "nameEn": res_purpose.name_en,
        "rank": res_purpose.rank,
    }


def test_reservation_purpose__order__by_name(graphql: GraphQLClient) -> None:
    res_purpose_1 = ReservationPurposeFactory.create(name_fi="AAA")
    res_purpose_2 = ReservationPurposeFactory.create(name_fi="CCC")
    res_purpose_3 = ReservationPurposeFactory.create(name_fi="BBB")

    graphql.login_with_superuser()

    query = build_query("reservationPurposesAll", order_by="nameFiDesc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": res_purpose_2.pk}
    assert response.first_query_object[1] == {"pk": res_purpose_3.pk}
    assert response.first_query_object[2] == {"pk": res_purpose_1.pk}


def test_reservation_purpose__order__by_rank(graphql: GraphQLClient) -> None:
    res_purpose_1 = ReservationPurposeFactory.create(rank=1)
    res_purpose_2 = ReservationPurposeFactory.create(rank=3)
    res_purpose_3 = ReservationPurposeFactory.create(rank=2)

    graphql.login_with_superuser()

    query = build_query("reservationPurposesAll", order_by="rankDesc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": res_purpose_2.pk}
    assert response.first_query_object[1] == {"pk": res_purpose_3.pk}
    assert response.first_query_object[2] == {"pk": res_purpose_1.pk}


def test_reservation_purpose__query__archived_purposes_are_excluded(graphql: GraphQLClient) -> None:
    purpose = ReservationPurposeFactory.create()
    ReservationPurposeFactory.create(is_archived=True)

    query = build_query("reservationPurposesAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": purpose.pk}]
