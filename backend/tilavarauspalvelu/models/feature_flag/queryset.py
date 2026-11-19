from __future__ import annotations

from typing import TypeVar

from tilavarauspalvelu.models import FeatureFlag
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet

__all__ = [
    "FeatureFlagManager",
    "FeatureFlagQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=FeatureFlag, covariant=True, default=FeatureFlag)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=FeatureFlag)


class FeatureFlagQuerySet(ModelQuerySet[_TModel_co, _TRow_co]): ...


class FeatureFlagManager(ModelManager[FeatureFlag, FeatureFlagQuerySet]): ...
