from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tilavarauspalvelu.models import FeatureFlag


__all__ = [
    "FeatureFlagValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class FeatureFlagValidator:
    feature_flag: FeatureFlag
