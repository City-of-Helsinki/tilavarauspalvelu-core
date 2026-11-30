from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, TypedDict

from django.core.cache import cache

from tilavarauspalvelu.enums import FeatureFlagName, FeatureFlagState
from tilavarauspalvelu.models import FeatureFlag
from utils.date_utils import utc_datetime

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.typing import AnyUser

__all__ = [
    "active_feature_flags",
    "clear_feature_flag_cache",
    "feature_flag_is_active",
]


def feature_flag_is_active(name: FeatureFlagName, user: AnyUser | None = None) -> bool:
    """Check if the feature flag is on for the given user, or for everyone if no user is given."""
    flags = _get_cached_flags()

    flag = flags.get(name.value)
    if flag is None:
        FeatureFlag.objects.get_or_create(name=name.value)
        # The row can exist already, if another request created it after this cache was filled.
        clear_feature_flag_cache()
        return False

    return _flag_is_active_for_user(flag=flag, user=user)


def active_feature_flags(user: AnyUser | None = None) -> list[FeatureFlagName]:
    """List the feature flags that are on for the given user, or for everyone if no user is given."""
    flags = _get_cached_flags()

    active_flags: list[FeatureFlagName] = []

    for name in FeatureFlagName:
        flag = flags.get(name.value)
        if flag is None:
            FeatureFlag.objects.get_or_create(name=name.value)
            clear_feature_flag_cache()
            continue

        if _flag_is_active_for_user(flag=flag, user=user):
            active_flags.append(name)

    return active_flags


def clear_feature_flag_cache() -> None:
    cache.delete(_FEATURE_FLAG_CACHE_KEY)


# Internals


_FEATURE_FLAG_CACHE_KEY = "feature-flags"


class _CachedFeatureFlag(TypedDict):
    state: str
    active_for_everyone_from: datetime.datetime | None
    active_for_superusers: bool
    user_ids: list[int]


def _get_cached_flags() -> dict[str, _CachedFeatureFlag]:
    cached_flags: dict[str, _CachedFeatureFlag] | None = cache.get(_FEATURE_FLAG_CACHE_KEY)
    if cached_flags is not None:
        return cached_flags

    flag_users = FeatureFlag.users.through.objects.values_list("featureflag_id", "user_id")

    user_ids_by_flag_id: defaultdict[int, list[int]] = defaultdict(list)
    for flag_id, user_id in flag_users:
        user_ids_by_flag_id[flag_id].append(user_id)

    flags_queryset = FeatureFlag.objects.only("name", "state", "active_for_everyone_from", "active_for_superusers")

    flags: dict[str, _CachedFeatureFlag] = {}
    for flag in flags_queryset:
        flags[flag.name] = _CachedFeatureFlag(
            state=flag.state.value,
            active_for_everyone_from=flag.active_for_everyone_from,
            active_for_superusers=flag.active_for_superusers,
            user_ids=user_ids_by_flag_id[flag.pk],
        )

    # The cache uses its default timeout, so a missed clear does not keep old values for long.
    cache.set(_FEATURE_FLAG_CACHE_KEY, flags)
    return flags


def _flag_is_active_for_user(*, flag: _CachedFeatureFlag, user: AnyUser | None) -> bool:
    state = FeatureFlagState(flag["state"])

    if state == FeatureFlagState.OFF_FOR_EVERYONE:
        return False

    if state == FeatureFlagState.ON_FOR_EVERYONE:
        return True

    now = utc_datetime()
    start_time = flag["active_for_everyone_from"]
    if start_time is not None and start_time <= now:
        return True

    if user is None or not user.is_authenticated:
        return False

    if flag["active_for_superusers"] and user.is_superuser:
        return True

    return user.pk in flag["user_ids"]
