from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.core.management import BaseCommand, CommandError
from django.db import connection, transaction

from tilavarauspalvelu.services.database_copy import scrub_database_copy

if TYPE_CHECKING:
    from django.core.management import CommandParser


class Command(BaseCommand):
    help = (
        "Removes the personal data from a restored copy of the production database. "
        "Never run it on the production database. It deletes and changes rows in every table with personal data. "
        'See "Anonymized database copy" in README.md.'
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--database-name",
            required=True,
            help="Name of the database to scrub. Must match the database of the current settings.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Scrub in a transaction, print the row counts and roll back.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DATABASE_COPY_SCRUB_ENABLED:
            msg = "DATABASE_COPY_SCRUB_ENABLED is not set. Set it only for the job that scrubs a database copy."
            raise CommandError(msg)

        database_name = connection.settings_dict["NAME"]
        if options["database_name"] != database_name:
            msg = f"The given database name does not match the database of the current settings: {database_name}"
            raise CommandError(msg)

        with transaction.atomic():
            changed_rows = scrub_database_copy()

            for label, count in changed_rows.items():
                self.stdout.write(f"{label}: {count} rows")

            if options["dry_run"]:
                transaction.set_rollback(True)
                self.stdout.write("Dry run. Rolled back.")
                return

        self.stdout.write("Done.")
