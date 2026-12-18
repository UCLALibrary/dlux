from unittest.mock import Mock, call, patch

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import SimpleTestCase, TransactionTestCase

from dlux import dlux_fields
from dlux.importer import (
    CREATED_RECORD_DEFAULTS,
    import_csv,
    import_record,
    map_field,
    parse_string,
)
from dlux.models import Collection, Record, Work


class TestImportCsvCommand(TransactionTestCase):
    @patch("dlux.management.commands.import_csv.import_csv")
    def test_imports_each_file_argument(self, mock_import_csv: Mock) -> None:
        call_command("import_csv", "first.csv", "second.csv")

        mock_import_csv.assert_has_calls([call("first.csv"), call("second.csv")])
        self.assertEqual(mock_import_csv.call_count, 2)


class TestImportCsv(TransactionTestCase):
    def test_imports_capostcards_csvs(self) -> None:
        import_csv(str(settings.BASE_DIR / "fixtures/capostcards-collection.csv"))
        import_csv(str(settings.BASE_DIR / "fixtures/capostcards-simple.csv"))

        self.assertEqual(Collection.objects.count(), 1)
        self.assertEqual(Work.objects.count(), 20)
        self.assertEqual(Record.objects.count(), 21)

        collection = Collection.objects.get(ark="ark:/21198/zz0008hs73")
        self.assertEqual(collection.title, "Collection of California Postcards")

        work = Work.objects.get(ark="ark:/21198/zz00090nmj")
        self.assertEqual(work.title, "Broadway at 7th St. looking South Los Angeles, Calif.")
        self.assertEqual(work.parent, collection)
        self.assertEqual(
            work.subject,
            ["City & town life--California--Los Angeles"],
        )


class TestImportRecord(TransactionTestCase):
    def test_imports_work_new(self) -> None:
        row = {
            "Object Type": "Work",
            "Item ARK": "ark:/123/abc",
            "Parent ARK": "ark:/123/parent",
            "Title": "Test Work",
        }

        import_record(row)
        result = Record.objects.get(ark=row["Item ARK"])

        self.assertEqual(result, result)
        self.assertIsInstance(result, Work)
        self.assertEqual(result.title, row["Title"])

    def test_imports_work_existing(self) -> None:
        row = {
            "Object Type": "Work",
            "Item ARK": "ark:/123/abc",
            "Parent ARK": "ark:/123/parent",
            "Title": "New Title",
        }

        Record.objects.create(ark="ark:/123/abc", title="Old Title")

        import_record(row)
        result = Record.objects.get(ark=row["Item ARK"])

        self.assertEqual(result, result)
        self.assertIsInstance(result, Work)
        self.assertEqual(result.title, "New Title")


class TestMapFieldSimple(SimpleTestCase):
    def test_map_charfield(self) -> None:
        self.assertEqual(
            map_field(dlux_fields.title.django, "Sample $d Title"),
            "Sample Title",
        )

    def test_map_arrayfield(self) -> None:
        self.assertEqual(
            map_field(dlux_fields.subject.django, "Test Subject 1|~|Test $t Subject 2"),
            ["Test Subject 1", "Test--Subject 2"],
        )


class TestMapFieldRelations(TransactionTestCase):
    def test_map_foreignkey_exists(self) -> None:
        parent_record = Record.objects.create(ark="ark:/123/parent", title="Existing Record")
        result = map_field(dlux_fields.parent.django, "ark:/123/parent")

        self.assertEqual(result, parent_record)
        assert isinstance(result, Record)  # to narrow type checking
        self.assertEqual(result.title, "Existing Record")

    def test_map_foreignkey_created(self) -> None:
        result = map_field(dlux_fields.parent.django, "ark:/123/parent")

        self.assertIsInstance(result, Record)
        assert isinstance(result, Record)  # to narrow type checking

        self.assertEqual(result.ark, "ark:/123/parent")
        self.assertEqual(result.title, CREATED_RECORD_DEFAULTS["title"])

    def test_map_object_type(self) -> None:
        result = map_field(dlux_fields.polymorphic_ctype.django, "Work")
        expected = ContentType.objects.get_for_model(Work, for_concrete_model=False)
        self.assertIs(result, expected)

    def test_map_manytomanyfield_to_record(self) -> None:
        result = map_field(
            dlux_fields.related_record.django,
            "ark:/123/abc|~|ark:/123/def",
        )
        expected = [Record.objects.get(ark="ark:/123/abc"), Record.objects.get(ark="ark:/123/def")]

        self.assertEqual(result, expected)


class TestParseString(SimpleTestCase):
    def test_no_marc(self) -> None:
        input = "Test string"
        expected = "Test string"
        self.assertEqual(parse_string(dlux_fields.title.django, input), expected)

    def test_marc(self) -> None:
        input = "Test $d String"
        expected = "Test String"
        self.assertEqual(parse_string(dlux_fields.title.django, input), expected)

    def test_initial_marc(self) -> None:
        input = "$d Test String"
        expected = "Test String"
        self.assertEqual(parse_string(dlux_fields.title.django, input), expected)

    def test_final_marc(self) -> None:
        input = "Test String $d"
        expected = "Test String"
        self.assertEqual(parse_string(dlux_fields.title.django, input), expected)

    def test_marc_subject(self) -> None:
        input = "Test $d String"
        expected = "Test--String"
        self.assertEqual(parse_string(dlux_fields.subject.django, input), expected)

    def test_initial_marc_subject(self) -> None:
        input = "$d Test String"
        expected = "Test String"
        self.assertEqual(parse_string(dlux_fields.subject.django, input), expected)

    def test_final_marc_subject(self) -> None:
        input = "Test String $d"
        expected = "Test String"
        self.assertEqual(parse_string(dlux_fields.subject.django, input), expected)
