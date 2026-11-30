from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.enums import FeatureFlagName, FeatureFlagState
from tilavarauspalvelu.models import FeatureFlag
from tilavarauspalvelu.services.feature_flags import active_feature_flags, feature_flag_is_active
from utils.date_utils import local_datetime

from tests.factories import FeatureFlagFactory, UserFactory
from tests.helpers import anonymous_user

if TYPE_CHECKING:
    from pytest_django import DjangoAssertNumQueries, DjangoCaptureOnCommitCallbacks

pytestmark = [
    pytest.mark.django_db,
]


# ── Missing flag ──


def test_feature_flag_is_active__missing_flag__is_off_and_row_is_created() -> None:
    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is False

    flag = FeatureFlag.objects.get(name=FeatureFlagName.EXAMPLE_FLAG.value)
    assert flag.state == FeatureFlagState.USE_THE_RULES
    assert flag.active_for_everyone_from is None
    assert flag.active_for_superusers is False


def test_feature_flag_is_active__missing_flag__rules_work_after_creation(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    user = UserFactory.create()

    with django_capture_on_commit_callbacks(execute=True):
        is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)

    assert is_active_before is False

    flag = FeatureFlag.objects.get(name=FeatureFlagName.EXAMPLE_FLAG.value)

    with django_capture_on_commit_callbacks(execute=True):
        flag.users.add(user)

    is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active_after is True


def test_feature_flag_is_active__missing_flag__next_read_sees_the_row() -> None:
    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_before is False

    # The commit callbacks do not run here and the update sends no signal. So only the read can clear the cache.
    FeatureFlag.objects.filter(name=FeatureFlagName.EXAMPLE_FLAG.value).update(state=FeatureFlagState.ON_FOR_EVERYONE)

    is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_after is True


def test_active_feature_flags__missing_flags__rows_are_created() -> None:
    flags = active_feature_flags()
    assert flags == []

    names = list(FeatureFlag.objects.values_list("name", flat=True))
    assert names == [name.value for name in FeatureFlagName]


def test_active_feature_flags__missing_flags__next_read_sees_the_rows() -> None:
    flags_before = active_feature_flags()
    assert flags_before == []

    FeatureFlag.objects.update(state=FeatureFlagState.ON_FOR_EVERYONE)

    flags_after = active_feature_flags()
    all_flag_names = list(FeatureFlagName)
    assert flags_after == all_flag_names


# ── State ──


def test_feature_flag_is_active__on_for_everyone__is_on_without_user() -> None:
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.ON_FOR_EVERYONE)

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is True


def test_feature_flag_is_active__on_for_everyone__is_on_for_anonymous_user() -> None:
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.ON_FOR_EVERYONE)
    user = anonymous_user()

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active is True


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__off_for_everyone__wins_over_other_rules() -> None:
    superuser = UserFactory.create_superuser()
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        state=FeatureFlagState.OFF_FOR_EVERYONE,
        active_for_everyone_from=local_datetime(2026, 11, 19, 11, 59),
        active_for_superusers=True,
        users=[superuser],
    )

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=superuser)
    assert is_active is False


def test_feature_flag_is_active__use_the_rules__no_rules__is_off() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value)

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active is False


# ── Active for everyone from ──


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__active_for_everyone_from__in_the_past__is_on() -> None:
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        active_for_everyone_from=local_datetime(2026, 11, 19, 11, 59),
    )

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is True


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__active_for_everyone_from__now__is_on() -> None:
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        active_for_everyone_from=local_datetime(2026, 11, 19, 12),
    )

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is True


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__active_for_everyone_from__in_the_future__is_off() -> None:
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        active_for_everyone_from=local_datetime(2026, 11, 19, 12, 1),
    )

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is False


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__active_for_everyone_from__in_the_future__user_rule_decides() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        active_for_everyone_from=local_datetime(2026, 11, 19, 12, 1),
        users=[user],
    )

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active is True


@freeze_time(local_datetime(2026, 11, 19, 12))
def test_feature_flag_is_active__active_for_everyone_from__time_passes_while_flag_is_cached() -> None:
    FeatureFlagFactory.create(
        name=FeatureFlagName.EXAMPLE_FLAG.value,
        active_for_everyone_from=local_datetime(2026, 11, 19, 13),
    )

    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_before is False

    with freeze_time(local_datetime(2026, 11, 19, 13)):
        is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)

    assert is_active_after is True


# ── Superusers ──


def test_feature_flag_is_active__superusers__is_on_for_superuser() -> None:
    superuser = UserFactory.create_superuser()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, active_for_superusers=True)

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=superuser)
    assert is_active is True


def test_feature_flag_is_active__superusers__is_off_for_other_user() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, active_for_superusers=True)

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active is False


def test_feature_flag_is_active__superusers_not_selected__is_off_for_superuser() -> None:
    superuser = UserFactory.create_superuser()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, active_for_superusers=False)

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=superuser)
    assert is_active is False


# ── Users ──


def test_feature_flag_is_active__users__is_on_for_selected_user() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active is True


def test_feature_flag_is_active__users__is_off_for_other_user() -> None:
    user = UserFactory.create()
    other_user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=other_user)
    assert is_active is False


def test_feature_flag_is_active__users__is_off_for_anonymous_user() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])
    anonymous = anonymous_user()

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=anonymous)
    assert is_active is False


def test_feature_flag_is_active__users__is_off_without_user() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    is_active = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active is False


# ── Active feature flags ──


def test_active_feature_flags__flag_is_on__is_in_the_list() -> None:
    user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    flags = active_feature_flags(user)
    assert flags == [FeatureFlagName.EXAMPLE_FLAG]


def test_active_feature_flags__flag_is_off__is_not_in_the_list() -> None:
    user = UserFactory.create()
    other_user = UserFactory.create()
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    flags = active_feature_flags(other_user)
    assert flags == []


# ── Cache ──


def test_feature_flag_is_active__second_read__uses_the_cache(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.ON_FOR_EVERYONE)

    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_before is True

    with django_assert_num_queries(0):
        is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)

    assert is_active_after is True


def test_feature_flag_is_active__state_is_changed__new_state_is_read(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    flag = FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value)

    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_before is False

    flag.state = FeatureFlagState.ON_FOR_EVERYONE
    with django_capture_on_commit_callbacks(execute=True):
        flag.save(update_fields=["state"])

    is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_after is True


def test_feature_flag_is_active__user_is_removed__new_user_list_is_read(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    user = UserFactory.create()
    flag = FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, users=[user])

    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active_before is True

    with django_capture_on_commit_callbacks(execute=True):
        flag.users.remove(user)

    is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG, user=user)
    assert is_active_after is False


def test_feature_flag_is_active__flag_is_deleted__row_is_created_again(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    flag = FeatureFlagFactory.create(name=FeatureFlagName.EXAMPLE_FLAG.value, state=FeatureFlagState.ON_FOR_EVERYONE)

    is_active_before = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_before is True

    with django_capture_on_commit_callbacks(execute=True):
        flag.delete()

    is_active_after = feature_flag_is_active(FeatureFlagName.EXAMPLE_FLAG)
    assert is_active_after is False

    new_flag = FeatureFlag.objects.get(name=FeatureFlagName.EXAMPLE_FLAG.value)
    assert new_flag.state == FeatureFlagState.USE_THE_RULES
