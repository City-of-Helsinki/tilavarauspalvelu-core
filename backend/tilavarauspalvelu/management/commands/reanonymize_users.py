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

        failed_user_pks: list[int] = []

        for number, user in enumerate(users.iterator(chunk_size=100), start=1):
            # One failing user must not stop the run. Its transaction is rolled back, and the next run tries it again.
            try:
                user.actions.anonymize()
            except Exception as error:  # noqa: BLE001
                # Only the error type is printed, because the message can contain personal data.
                self.stderr.write(f"Failed to anonymize user {user.pk}: {type(error).__name__}")
                failed_user_pks.append(user.pk)

            if number % 100 == 0:
                self.stdout.write(f"Processed {number} of {total} users.")

        self.stdout.write(f"Done. Anonymized {total - len(failed_user_pks)} of {total} users.")

        if failed_user_pks:
            self.stdout.write(f"Failed users: {', '.join(str(pk) for pk in failed_user_pks)}")
