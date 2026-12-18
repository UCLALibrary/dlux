"""Import records from CSV files."""

import csv
import re
from collections.abc import Callable
from typing import Any

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db.models import CharField, Field, ForeignKey, ManyToManyField, TextField
from polymorphic.models import PolymorphicModel

from dlux.fields import ArrayField
from dlux.models import Record

# used in parse_marc
MARC_SYMBOL = re.compile(r" \$[a-z] ")
MARC_SYMBOL_INITIAL_OR_FINAL = re.compile(r"(^\$[a-z] )|( \$[a-z]$)")

DLUX_FIELDS = Record.get_dlux_fields()
CSV_ALIAS_MAP: dict[str, str] = {
    alias: field_name
    for field_name, dlux_field in DLUX_FIELDS.items()
    if not isinstance(dlux_field.csv, Callable)
    for alias in dlux_field.csv
}
CREATED_RECORD_DEFAULTS = {
    "title": "Missing Record",
    "description": [
        "Another record referred to this ARK, but no such record has been imported. "
        + "This may indicate a data entry error, or the record may not have been created yet."
    ],
}


def import_csv(csv_path: str) -> None:
    """Import records from a CSV file.

    Args:
        csv_path: Path to the CSV file to import.

    Returns:
        None.
    """
    with open(csv_path, mode="r", encoding="utf-8") as file:
        # TODO: check for duplicate headers (check if duplicate *after* mapping, but report headers
        # from *before* mapping)

        for record in csv.DictReader(file):
            import_record(record)


def import_record(row: dict[str | Any, str | Any]) -> None:
    """Import one mapped CSV record, creating or updating it by ARK.

    Args:
        row: A CSV row, represented as a dict mapping headers to string values.

    Returns:
        None.
    """
    mapped_data: dict[str, Any] = {}
    unprocessed = {}
    for column_header, input in row.items():
        try:
            field_name = CSV_ALIAS_MAP[column_header]
            mapped_data[field_name] = map_field(
                django_field=DLUX_FIELDS[field_name].django,
                input=input,
            )

        except Exception as e:
            unprocessed[column_header] = input, e
    Record.objects.update_or_create(ark=mapped_data.pop("ark"), defaults=mapped_data)


def map_field(
    django_field: Field[Any, Any],
    input: str,
) -> str | Record | None | list[str] | list[Record] | ContentType:
    """Parse UCLA-specific formatting of input strings.

    Args:
        django_field: A django field object. Used to determine the correct parsing rules.

        input: The string to be parsed, from a csv cell.

    Returns:
        For single-valued fields, a string in which UCLA representations of MARC symbols have been
        replaced with a space (most fields) or a double-dash separator (subject fields).

        For multi-valued fields, a list of such strings.
    """
    match django_field:
        case TextField() | CharField():
            return parse_string(django_field, input)

        case ArrayField():
            if not input:
                return []
            return [parse_string(django_field, item) for item in input.split("|~|")]

        # For relational fields, the csv cell is assumed to contain a unique identifier used to look
        # up (or create) related records. How to interpret that identifier and perform the lookup
        # depends on the type of the .

        case ForeignKey() as field if issubclass(field.related_model, Record):
            # If the related_model is another Record (e.g. ark), assume
            # then look up or create the linked record by ark.

            if not input:
                return None
            return Record.objects.get_or_create(ark=input, defaults=CREATED_RECORD_DEFAULTS)[0]

        case PolymorphicModel.polymorphic_ctype:
            # polymorphic_ctype is a ForeignKey to Django's ContentType model. ContentTypes are
            # database records that django creates for each model (including proxy models) in our
            # site. Look up by class name.

            if not input:
                return None

            model = apps.get_model(app_label="dlux", model_name=input)
            return ContentType.objects.get_for_model(model=model, for_concrete_model=False)

        case ManyToManyField() as field if (
            # We use this early in the lifecycle where related_model can still be "self", but
            # pyright assumes django has already mapped that onto an actual Model class.
            field.related_model == "self"  # pyright: ignore[reportUnnecessaryComparison]
            or issubclass(field.related_model, Record)
        ):
            # E.g. parent_ark, related_record; look up by ark. Similar to the case statement above
            # for a ForeignKey to Record.

            if not input:
                return []
            return [
                Record.objects.get_or_create(
                    ark=item,
                    defaults=CREATED_RECORD_DEFAULTS,
                )[0]
                for item in input.split("|~|")
            ]

        case _:
            raise ValueError(f"Unable to map field {django_field}: unknown field type.")


def parse_string(django_field: Field[str, str], input: str) -> str:
    """Parse UCLA-specific formatting of input strings.

    Args:
        django_field: A django field object. Used to determine the correct parsing rules.

        input: The string to be parsed, from a csv cell.

    Returns:
        For single-valued fields, a string in which UCLA representations of MARC symbols have been
        replaced with a space (most fields) or a double-dash separator (subject fields).

        For multi-valued fields, a list of such strings.
    """
    marc_symbol_replacement = "--" if "subject" in django_field.name else " "
    parsed = MARC_SYMBOL.sub(marc_symbol_replacement, input)
    parsed = MARC_SYMBOL_INITIAL_OR_FINAL.sub("", parsed).strip()

    return parsed
