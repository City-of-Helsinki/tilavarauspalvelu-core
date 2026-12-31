from typing import TYPE_CHECKING

import pytest
from whenever import ZonedDateTime

from tilavarauspalvelu.models import ReservationStatistic
from tilavarauspalvelu.models.reservation_statistic.queryset import statistics_retention_cutoff
from tilavarauspalvelu.tasks import prune_reservation_statistics_task
from utils.date_utils import DEFAULT_TIMEZONE_ID

from tests.factories import ReservationFactory
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_prune_reservation_statistics__deletes_in_the_given_time(
    settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.SAVE_RESERVATION_STATISTICS = True

    now = ZonedDateTime.now(DEFAULT_TIMEZONE_ID)
    five_years_ago = now.subtract(years=5, disambiguation="compatible").to_stdlib()
    four_years_ago = now.subtract(years=4, disambiguation="compatible").to_stdlib()

    with django_capture_on_commit_callbacks(execute=True):
        delete = ReservationFactory.create(created_at=five_years_ago, name="DELETE ME")
        keep = ReservationFactory.create(created_at=four_years_ago, name="KEEP ME")

    prune_reservation_statistics_task()

    assert ReservationStatistic.objects.filter(reservation=delete).exists() is False
    assert ReservationStatistic.objects.filter(reservation=keep).count() == 1


@freeze_time("2028-02-29T12:00:00+02:00")
def test_prune_reservation_statistics__retention_cutoff_on_leap_day(settings: Settings) -> None:
    settings.REMOVE_RESERVATION_STATS_OLDER_THAN_YEARS = 5

    cutoff = statistics_retention_cutoff()

    assert cutoff.isoformat() == "2023-02-28T12:00:00+02:00"
