import pytest
from freezegun import freeze_time
from helusers.models import OIDCBackChannelLogoutEvent

from tilavarauspalvelu.tasks import delete_old_oidc_logout_events_task

pytestmark = [
    pytest.mark.django_db,
]


def test_delete_old_oidc_logout_events__deletes_events_older_than_retention_and_keeps_newer() -> None:
    with freeze_time("2024-01-01 10:00"):
        OIDCBackChannelLogoutEvent.objects.create(iss="issuer", sub="old", sid="old-session")
    with freeze_time("2024-01-03 10:00"):
        new_event = OIDCBackChannelLogoutEvent.objects.create(iss="issuer", sub="new", sid="new-session")

    with freeze_time("2024-02-01 06:00"):
        delete_old_oidc_logout_events_task()

    assert list(OIDCBackChannelLogoutEvent.objects.all()) == [new_event]
