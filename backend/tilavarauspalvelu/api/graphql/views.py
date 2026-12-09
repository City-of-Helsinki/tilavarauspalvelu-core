from typing import TYPE_CHECKING, Any

import sentry_sdk
from django.db import DatabaseError
from graphene_django_extensions import FileUploadGraphQLView
from graphql import GraphQLError, get_operation_ast, parse
from sentry_sdk.traces import SegmentNameSource

from tilavarauspalvelu.typing import error_codes

if TYPE_CHECKING:
    from django.http import HttpRequest
    from graphql import ExecutionResult, GraphQLFormattedError

__all__ = [
    "SentryGraphQLView",
]


class SentryGraphQLView(FileUploadGraphQLView):
    """
    Name the Sentry transaction and span of a GraphQL request with its operation name.

    Sentry's GrapheneIntegration patches only 'graphene.Schema.execute'.
    graphene-django calls graphql-core directly, so without this view every request is only '/graphql/'.

    Also hide the message of a database error from the client.
    """

    def execute_graphql_request(
        self,
        request: HttpRequest,
        data: dict[str, Any],
        query: str | None,
        variables: dict[str, Any] | None,
        operation_name: str | None,
        show_graphiql: bool = False,  # noqa: FBT001, FBT002
    ) -> ExecutionResult | None:
        if not query:
            return super().execute_graphql_request(request, data, query, variables, operation_name, show_graphiql)

        span_name = operation_name or _operation_name_from_query(query) or "<unknown operation>"

        scope = sentry_sdk.get_current_scope()
        scope.set_transaction_name(f"/graphql/ {span_name}", source=SegmentNameSource.CUSTOM)

        span_attributes = {"sentry.op": "graphql.execute", "graphql.operation.name": span_name}
        with sentry_sdk.start_span(name=span_name, attributes=span_attributes):
            return super().execute_graphql_request(request, data, query, variables, operation_name, show_graphiql)

    @staticmethod
    def format_error(error: Exception) -> GraphQLFormattedError:
        if not isinstance(error, GraphQLError) or not isinstance(error.original_error, DatabaseError):
            return FileUploadGraphQLView.format_error(error)

        # The message of a database error can have the host name and the IP address of the database.
        # 'GraphQLSentryMiddleware' has already sent the original exception to Sentry.
        masked_error = GraphQLError(
            message="A database error occurred.",
            nodes=error.nodes,
            source=error.source,
            positions=error.positions,
            path=error.path,
            extensions={"code": error_codes.DATABASE_ERROR},
        )
        return masked_error.formatted


# --- Internals ------------------------------------------------------------------------------------------------------


def _operation_name_from_query(query: str) -> str | None:
    # The parent view parses the query again and turns any parse error into its GraphQL error response.
    # A query that is not a string can raise errors such as AttributeError, so catch them all like the parent does.
    try:
        document = parse(query)
    except Exception:  # noqa: BLE001
        return None

    # Without an operation name, graphql-core executes the only operation in the document.
    operation = get_operation_ast(document)
    if operation is None or operation.name is None:
        return None

    return operation.name.value
