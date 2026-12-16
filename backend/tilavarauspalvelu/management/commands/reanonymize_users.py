from typing import TYPE_CHECKING, Any

from django.core.management import BaseCommand

from tilavarauspalvelu.constants import ANONYMIZED_FIRST_NAME, ANONYMIZED_LAST_NAME, ANONYMIZED_USER_USERNAME
from tilavarauspalvelu.models import User

if TYPE_CHECKING:
    from django.core.management import CommandParser


class Command(BaseCommand):
    help = (
        "Anonymizes again the users that were anonymized before TILA-4619. Each user is done in its own "
        "transaction and then deleted, so the command can be stopped and run again."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Print the number of users and stop.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        users = (
            User.objects
            .filter(first_name=ANONYMIZED_FIRST_NAME, last_name=ANONYMIZED_LAST_NAME)
            .exclude(username=ANONYMIZED_USER_USERNAME)
            .order_by("pk")
        )
        total = users.count()
        self.stdout.write(f"Found {total} anonymized users.")

        if options["dry_run"]:
            return

        for number, user in enumerate(users.iterator(chunk_size=100), start=1):
            user.actions.anonymize()

            if number % 100 == 0:
                self.stdout.write(f"Anonymized {number} of {total} users.")

        self.stdout.write(f"Done. Anonymized {total} users again.")
