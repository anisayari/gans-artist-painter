import csv
import io
from pathlib import Path
import unittest

from catalog import FIELDS, rows, split_for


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


if __name__ == "__main__":
    unittest.main()
