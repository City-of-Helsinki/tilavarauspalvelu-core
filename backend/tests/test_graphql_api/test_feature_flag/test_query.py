from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import FeatureFlagName, FeatureFlagState

from tests.factories import FeatureFlagFactory, UserFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


QUERY = "query { activeFeatureFlags }"


# ── Active feature flags ──


def test_active_feature_flags__query__flag_is_on_for_everyone__anonymous_user(graphql: GraphQLClient) -> None:
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.ON_FOR_EVERYONE)

    response = graphql(QUERY)

    assert response.has_errors is False
    assert response.json["data"] == {"activeFeatureFlags": ["EXAMPLE_FLAG"]}


def test_active_feature_flags__query__flag_is_off__empty_list(graphql: GraphQLClient) -> None:
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.OFF_FOR_EVERYONE)

    response = graphql(QUERY)

    assert response.has_errors is False
    assert response.json["data"] == {"activeFeatureFlags": []}


def test_active_feature_flags__query__flag_is_on_for_current_user(graphql: GraphQLClient) -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])
    graphql.force_login(user)

    response = graphql(QUERY)

    assert response.has_errors is False
    assert response.json["data"] == {"activeFeatureFlags": ["EXAMPLE_FLAG"]}


def test_active_feature_flags__query__flag_is_on_for_other_user(graphql: GraphQLClient) -> None:
    user = UserFactory.create()
    other_user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[other_user])
    graphql.force_login(user)

    response = graphql(QUERY)

    assert response.has_errors is False
    assert response.json["data"] == {"activeFeatureFlags": []}


# ── Query count ──


def test_active_feature_flags__query__query_count__cold_and_warm_cache(graphql: GraphQLClient) -> None:
    user = UserFactory.create()
    other_user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user, other_user])

    cold_response = graphql(QUERY)
    cold_response.assert_query_count(2)

    warm_response = graphql(QUERY)
    warm_response.assert_query_count(0)
