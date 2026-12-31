import pytest

from tilavarauspalvelu.models import PersonalInfoViewLog
from tilavarauspalvelu.tasks import remove_old_personal_info_view_logs_task

from tests.factories import UserFactory
from tests.helpers import freeze_time

pytestmark = [
    pytest.mark.django_db,
]


def test_remove_old_personal_info_view_logs__removes_logs_older_than_two_years_and_keeps_newer() -> None:
    user = UserFactory.create()
    with freeze_time("2021-02-21T10:00:00Z"):
        PersonalInfoViewLog.objects.create(
            user=user,
            viewer_user=user,
            viewer_username=user.username,
            field="some field",
            viewer_user_full_name=user.get_full_name(),
            viewer_user_email=user.email,
        )

    with freeze_time("2021-02-23T10:00:00Z"):
        new_log = PersonalInfoViewLog.objects.create(
            user=user,
            viewer_user=user,
            viewer_username=user.username,
            field="some field",
            viewer_user_full_name=user.get_full_name(),
            viewer_user_email=user.email,
        )

    assert PersonalInfoViewLog.objects.count() == 2

    with freeze_time("2023-02-22T06:00:00Z"):
        remove_old_personal_info_view_logs_task()

    assert list(PersonalInfoViewLog.objects.all()) == [new_log]


# Summer time begins on 2024-03-31. The limit is 2024-03-30 12:00 local time, which is 10:00 UTC.
def test_remove_old_personal_info_view_logs__same_local_time_over_daylight_saving_time_change() -> None:
    user = UserFactory.create()
    with freeze_time("2024-03-30T09:59:00Z"):
        PersonalInfoViewLog.objects.create(
            user=user,
            viewer_user=user,
            viewer_username=user.username,
            field="some field",
            viewer_user_full_name=user.get_full_name(),
            viewer_user_email=user.email,
        )

    with freeze_time("2024-03-30T10:01:00Z"):
        new_log = PersonalInfoViewLog.objects.create(
            user=user,
            viewer_user=user,
            viewer_username=user.username,
            field="some field",
            viewer_user_full_name=user.get_full_name(),
            viewer_user_email=user.email,
        )

    with freeze_time("2026-03-30T09:00:00Z"):
        remove_old_personal_info_view_logs_task()

    assert list(PersonalInfoViewLog.objects.all()) == [new_log]
