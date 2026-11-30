from __future__ import annotations

from contextlib import ExitStack, nullcontext
from typing import TYPE_CHECKING, cast

import pytest
import stamina
from rest_framework.test import APIClient

from tilavarauspalvelu.services.feature_flags import clear_feature_flag_cache

from tests.factories._base import FakerEN, FakerFI, FakerSV
from tests.helpers import GraphQLClient, patch_method

if TYPE_CHECKING:
    from collections.abc import Generator

    from _pytest.mark import Mark
    from django.core.mail import EmailMultiAlternatives


@pytest.fixture
def graphql() -> GraphQLClient:
    return GraphQLClient()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture(autouse=True, scope="session")
def _deactivate_retries() -> None:
    """Deactivate all retry logic during testing."""
    stamina.set_active(False)


@pytest.fixture
def outbox() -> list[EmailMultiAlternatives]:
    from django.core import mail

    # The project sends only 'EmailMultiAlternatives'. Return the same list, so that tests see new emails.
    return cast("list[EmailMultiAlternatives]", mail.outbox)


@pytest.fixture(autouse=True)
def _clear_feature_flag_cache() -> None:
    """The cache keeps living between tests, but the feature flag rows of the previous test are gone."""
    clear_feature_flag_cache()


@pytest.fixture(autouse=True)
def _reset_faker_uniqueness() -> None:
    """Reset the uniqueness of all faker instances between tests so that they don't run out of unique values."""
    FakerFI.clear_unique()
    FakerSV.clear_unique()
    FakerEN.clear_unique()


@pytest.fixture(autouse=True)
def _patch_method_marker(request: pytest.FixtureRequest) -> Generator[None]:
    """
    Allows using the 'patch_method' in 'pytestmark' to patch methods in multiple tests at once.

    Must use the 'with_args' method due how 'MarkDecorator.__call__' is implemented.

    >>> pytestmark = [
    >>>     pytest.mark.patch_method.with_args(HaukiAPIClient.get_date_periods, return_value=[]),  # type: ignore
    >>>     pytest.mark.patch_method.with_args(PindoraClient.activate_reservation_access_code),  # type: ignore
    >>> ]
    """
    markers: list[Mark] = list(request.node.iter_markers(name="patch_method"))
    if markers:
        with ExitStack() as stack:
            for mark in markers:
                patch = patch_method(*mark.args, **mark.kwargs)
                stack.enter_context(patch)
            yield

    else:
        with nullcontext():
            yield
