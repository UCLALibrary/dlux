from collections import Counter

from django.test import SimpleTestCase

from dlux import dlux_fields
from dlux.fields import DluxField
from dlux.models import Record


class TestBaseDluxRecord(SimpleTestCase):
    """Tests for custom functionality of BaseDluxRecord.

    Since django makes it awkward to declare new Models outside of models.py, this is tested using
    existing concrete subclasses.
    """

    maxDiff = None

    def test_get_dlux_fields(self) -> None:
        """BaseDluxModel.get_dlux_fields() returns DluxField objects for a model.

        The list of fields should be identical to the list of all DluxField objects defined in
        dlux_fields.py.
        """

        expected = {
            name: getattr(dlux_fields, name)
            for name in dir(dlux_fields)
            if isinstance(getattr(dlux_fields, name), DluxField)
        }
        result = Record.get_dlux_fields(by_base_class=False)
        self.assertEqual(expected, result)

    def test_get_dlux_fields_by_base_class_returns_all_abstract_models(self) -> None:
        """BaseDluxModel.get_dlux_fields(by_base_class=True) includes all abstract models."""

        expected = [
            "Record",
            "Basic Descriptive Fields",
            "Commonly Used Creators And Other Agents",
            "Manuscript-Focused Creators And Agents",
            "Additional Creators And Agents",
            "Date Info Fields",
            "Digital Asset Fields",
            "Geographic Fields",
            "Library Info Fields",
            "Physical Media Fields",
            "Extra Descriptive Fields",
            "Unsorted Fields",
        ]
        result = list(Record.get_dlux_fields(by_base_class=True).keys())
        self.assertEqual(expected, result)

    def test_get_dlux_fields_by_base_class_returns_all_fields_once_each(self) -> None:
        """get_dlux_fields(by_base_class=True) includes all fields, each appearing once."""

        expected = Counter(
            name for name in dir(dlux_fields) if isinstance(getattr(dlux_fields, name), DluxField)
        )

        result = Counter(
            field_name
            for model_fields in Record.get_dlux_fields(by_base_class=True).values()
            for field_name in model_fields
        )

        self.assertEqual(set(expected.keys()), set(result.keys()))
        self.assertTrue(all(count == 1 for count in result.values()))
