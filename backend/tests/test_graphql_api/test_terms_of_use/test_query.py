from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import TermsOfUseFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_terms_of_use__query(graphql: GraphQLClient) -> None:
    terms_of_use = TermsOfUseFactory.create()
    graphql.login_with_superuser()

    fields = """
        pk
        nameFi
        nameSv
        nameEn
        textFi
        textSv
        textEn
        termsType
    """
    query = build_query("termsOfUse", fields=fields, connection=True)
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.edges) == 1
    assert response.node(0) == {
        "pk": terms_of_use.pk,
        "nameFi": terms_of_use.name_fi,
        "nameSv": terms_of_use.name_sv,
        "nameEn": terms_of_use.name_en,
        "textFi": terms_of_use.text_fi,
        "textSv": terms_of_use.text_sv,
        "textEn": terms_of_use.text_en,
        "termsType": terms_of_use.terms_type.upper(),
    }


def test_terms_of_use_all__query(graphql: GraphQLClient) -> None:
    terms_of_use = TermsOfUseFactory.create()

    query = build_query("termsOfUseAll", fields="pk nameFi termsType")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [
        {
            "pk": terms_of_use.pk,
            "nameFi": terms_of_use.name_fi,
            "termsType": terms_of_use.terms_type.upper(),
        },
    ]


def test_terms_of_use_all__query__archived_terms_are_excluded(graphql: GraphQLClient) -> None:
    terms_of_use = TermsOfUseFactory.create()
    TermsOfUseFactory.create(is_archived=True)

    query = build_query("termsOfUseAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": terms_of_use.pk}]


def test_terms_of_use__query__archived_terms_are_included(graphql: GraphQLClient) -> None:
    terms_of_use = TermsOfUseFactory.create(is_archived=True)

    query = build_query("termsOfUse", connection=True)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.node(0) == {"pk": terms_of_use.pk}
