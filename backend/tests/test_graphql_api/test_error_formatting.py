from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from django.db import OperationalError
from graphene_django_extensions.testing import build_query

from tests.factories import TermsOfUseFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


def test_graphql_error_hides_database_error_message(graphql: GraphQLClient) -> None:
    TermsOfUseFactory.create()
    query = build_query("termsOfUse", fields="pk", connection=True)

    database_error = OperationalError(
        'connection to server at "db.example.com" (10.0.0.1), port 6432 failed: Connection refused'
    )
    with patch("django.db.backends.utils.CursorWrapper.execute", side_effect=database_error):
        response = graphql(query)

    assert response.errors == [
        {
            "message": "A database error occurred.",
            "locations": [{"line": 1, "column": 9}],
            "path": ["termsOfUse"],
            "extensions": {"code": "DATABASE_ERROR"},
        },
    ]
