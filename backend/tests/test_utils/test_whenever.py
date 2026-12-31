import pytest
from whenever import Instant, ZonedDateTime

from tests.helpers import freeze_time


def test_whenever__freeze_time__instant() -> None:
    with freeze_time("2024-01-01T12:00:00Z"):
        outer_time = Instant.now()
        assert outer_time.format_iso() == "2024-01-01T12:00:00Z"

        with freeze_time("2030-06-01T12:00:00Z"):
            inner_time = Instant.now()
            assert inner_time.format_iso() == "2030-06-01T12:00:00Z"

        restored_time = Instant.now()
        assert restored_time.format_iso() == "2024-01-01T12:00:00Z"


# The clocks move from 04:00 back to 03:00 at 01:00 UTC on 2026-10-25, so the hour from 03:00 to 04:00 occurs twice.
@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        ("2026-10-25T00:30:00Z", "2026-10-25T03:30:00+03:00[Europe/Helsinki]"),
        ("2026-10-25T01:30:00Z", "2026-10-25T03:30:00+02:00[Europe/Helsinki]"),
    ],
)
def test_whenever__freeze_time__repeated_autumn_hour(destination: str, expected: str) -> None:
    with freeze_time(destination):
        local_now = ZonedDateTime.now("Europe/Helsinki")
        assert local_now.format_iso() == expected
