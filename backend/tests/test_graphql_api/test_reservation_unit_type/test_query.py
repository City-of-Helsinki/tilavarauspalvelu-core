from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import ReservationUnitTypeFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_unit_type__query(graphql: GraphQLClient) -> None:
    res_unit_type = ReservationUnitTypeFactory.create(name="foo")

    graphql.login_with_superuser()

    fields = """
        pk
        nameFi
        nameSv
        nameEn
        rank
    """
    query = build_query("reservationUnitTypesAll", fields=fields)
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": res_unit_type.pk,
        "nameFi": res_unit_type.name_fi,
        "nameSv": res_unit_type.name_sv,
        "nameEn": res_unit_type.name_en,
        "rank": res_unit_type.rank,
    }


def test_reservation_unit_type__order__by_name(graphql: GraphQLClient) -> None:
    res_unit_type_1 = ReservationUnitTypeFactory.create(name="1")
    res_unit_type_2 = ReservationUnitTypeFactory.create(name="3")
    res_unit_type_3 = ReservationUnitTypeFactory.create(name="2")

    graphql.login_with_superuser()

    query = build_query("reservationUnitTypesAll", order_by="nameFiAsc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": res_unit_type_1.pk}
    assert response.first_query_object[1] == {"pk": res_unit_type_3.pk}
    assert response.first_query_object[2] == {"pk": res_unit_type_2.pk}


def test_reservation_unit_type__query__archived_types_are_excluded(graphql: GraphQLClient) -> None:
    reservation_unit_type = ReservationUnitTypeFactory.create()
    ReservationUnitTypeFactory.create(is_archived=True)

    query = build_query("reservationUnitTypesAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": reservation_unit_type.pk}]
