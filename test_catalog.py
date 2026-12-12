import csv
import io
from contextlib import redirect_stderr, redirect_stdout
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from catalog import FIELDS, main, rows, split_for


class CatalogTest(unittest.TestCase):
    def test_original_catalog(self):
        with Path(__file__).with_name("catalog.csv").open(encoding="utf-8-sig", newline="") as source:
            forms = [row["FORM"] for row in rows(source)]
        self.assertEqual(len(forms), 51459)
        self.assertEqual(forms.count("painting"), 32112)

    def test_grouping_is_stable(self):
        self.assertEqual(split_for("DÜRER, Albrecht"), split_for("du\u0308rer,   albrecht "))
        self.assertEqual(split_for("DÜRER, Albrecht", 0), "train")
        self.assertEqual(split_for("DÜRER, Albrecht", 100), "validation")

    def test_bad_rows(self):
        for bad in [FIELDS[:-1], (*FIELDS, "extra"), FIELDS]:
            source = io.StringIO()
            writer = csv.writer(source, delimiter=";")
            writer.writerows([FIELDS, FIELDS, bad])
            source.seek(0)
            with self.assertRaisesRegex(ValueError, "line 3"):
                list(rows(source))


class ExportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "source.csv"
        self.target = self.root / "manifest.csv"
        with self.source.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter=";")
            writer.writeheader()
            for index, name in enumerate(("MÉLIE", "me\u0301lie", "Other")):
                row = dict.fromkeys(FIELDS, "unknown")
                row.update(AUTHOR=name, TITLE='A;"B"\nC', URL=f"work/{index}",
                           FORM="Painting" if index < 2 else "Drawing")
                writer.writerow(row)

    def run_export(self, *args):
        argv = ["catalog.py", "--catalog", str(self.source), "--output", str(self.target), *args]
        with patch.object(sys, "argv", argv), redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            main()

    def test_round_trip_with_filters_and_multiline_titles(self):
        self.run_export("--form", "painting")
        with self.target.open(encoding="utf-8", newline="") as result:
            reader = csv.DictReader(result)
            self.assertEqual(reader.fieldnames, [*FIELDS, "split"])
            selected = list(reader)
        self.assertEqual([row["URL"] for row in selected], ["work/0", "work/1"])
        self.assertEqual(selected[0]["TITLE"], 'A;"B"\nC')
        self.assertEqual(selected[0]["split"], selected[1]["split"])

    def test_truncated_quoted_field_in_unselected_tail_rejects_whole_file(self):
        with self.source.open("a", encoding="utf-8") as stream:
            stream.write('Other;-;Title;-;-;-;work/no;Drawing;-;-;"truncated')
        with self.assertRaises(SystemExit):
            self.run_export("--form", "Painting")
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_interruption_after_header_leaves_no_partial_file(self):
        original = csv.DictWriter.writeheader

        def interrupt_after_header(writer):
            original(writer)
            raise KeyboardInterrupt

        with patch.object(csv.DictWriter, "writeheader", interrupt_after_header):
            with self.assertRaises(KeyboardInterrupt):
                self.run_export()
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_file_appearing_during_export_wins(self):
        link = os.link

        def publish(source, destination):
            self.target.write_bytes(b"other export")
            link(source, destination)

        with patch.object(os, "link", publish), self.assertRaises(SystemExit):
            self.run_export()
        self.assertEqual(self.target.read_bytes(), b"other export")
        self.assertEqual(set(self.root.iterdir()), {self.source, self.target})

    def test_empty_filter_and_existing_destination(self):
        with self.assertRaises(SystemExit):
            self.run_export("--school", "missing")
        self.assertFalse(self.target.exists())
        self.target.write_bytes(b"existing")
        with self.assertRaises(SystemExit):
            self.run_export()
        self.assertEqual(self.target.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
