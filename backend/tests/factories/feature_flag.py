from __future__ import annotations

import factory

from tilavarauspalvelu.enums import FeatureFlagState
from tilavarauspalvelu.models import FeatureFlag

from ._base import GenericDjangoModelFactory, ManyToManyFactory

__all__ = [
    "FeatureFlagFactory",
]


class FeatureFlagFactory(GenericDjangoModelFactory[FeatureFlag]):
    class Meta:
        model = FeatureFlag
        django_get_or_create = ["name"]

    name = factory.Sequence(lambda i: f"feature_flag_{i}")
    note = ""
    state = FeatureFlagState.USE_THE_RULES
    active_for_everyone_from = None
    active_for_superusers = False

    users = ManyToManyFactory("tests.factories.UserFactory")
