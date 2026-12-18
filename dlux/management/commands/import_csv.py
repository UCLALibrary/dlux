"""Load metadata records from csv."""

from typing import TYPE_CHECKING, override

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
        parser.add_argument("files", nargs="+", type=int)

    @transaction.atomic
    @override
    def handle(self, *args: str, **options: object) -> None:
        for file in args:
            import_csv(file)
