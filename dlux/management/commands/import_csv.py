"""Load metadata records from csv."""

from typing import TYPE_CHECKING, cast, override

from django.core.management.base import BaseCommand
from django.db import transaction

from dlux.importer import import_csv

if TYPE_CHECKING:
    from django.core.management.base import CommandParser


class Command(BaseCommand):
    """Django ./manage.py command.

    see https://docs.djangoproject.com/en/5.2/howto/custom-management-commands/
    """

    help = "Load metadata records from csv."

    @override
    def add_arguments(self, parser: "CommandParser") -> None:
        parser.add_argument("files", nargs="+", type=str)

    @transaction.atomic
    @override
    def handle(self, *args: object, **options: object) -> None:
        files = cast(list[str], options["files"])
        for file in files:
            import_csv(file)
