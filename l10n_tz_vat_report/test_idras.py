"""Regression tests using fictitious journal lines only."""

import csv
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from idras import BASE_ONLY, HAS_BASE, INPUT, LINES, OUTPUT, read_schedule, summarize
from prepare_vat_return import COLUMNS, read_journal_items, write_workbook


class ReturnTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.scope = ("Demo", date(2026, 6, 1), date(2026, 6, 30))

    def data(self, rows):
        path = self.folder / "journal.csv"
        with path.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow([*COLUMNS, "Return Line"])
            for i, (entry, code, key, role, balance) in enumerate(rows):
                writer.writerow(["Demo", "TZS", self.scope[1], "posted", entry, i,
                                 "Account", role, code, balance, key])
        return read_journal_items(path, *self.scope)

    def schedule(self, rows, filed=False):
        path = self.folder / "schedule.csv"
        with path.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Company", "Start", "End", "Line", "Base", "VAT", "Evidence"])
            for row in rows:
                writer.writerow([*self.scope, *row])
        return read_schedule(path, *self.scope, filed=filed)

    def test_categories_and_credit_note(self):
        rows = []
        for key, code, base, tax in [
            ("S1", "VAT18S", -100, -18), ("S2", "VAT18S", -200, -36),
            ("S3", "SPECIAL_S", -100, -16), ("S4", "RELIEF_S", -60, 0),
            ("P1", "VAT18P", 50, 9), ("P2", "VAT18P", 100, 18),
            ("P5", "VAT18PN", 100, 18), ("P6", "VAT18PN", 100, 18),
        ]:
            rows.extend([(key, code, key, "base", base), (key, code, key, "tax", tax)])
        rows.extend([("CN", "VAT18S", "S1", "base", 50), ("CN", "VAT18S", "S1", "tax", 9),
                     ("X", "VAT0E", "", "base", -10), ("Y", "VATEX", "", "base", -20),
                     ("A", "EXEMPT_P", "P3", "base", 30), ("B", "EXEMPT_P", "P4", "base", 40)])
        detail, errors = self.data(rows)
        self.assertFalse(errors)
        self.assertTrue(all(r[11] for r in detail))
        result = summarize(detail, {})
        self.assertEqual(result["S1"], [50, 9])
        self.assertEqual(result["ST"], [440, 61])
        self.assertEqual(result["PT"], [420, 27])
        self.assertEqual(result["C5"][1], 34)

    def test_uncertain_classification_and_wht(self):
        rows = [("A", "VAT18S", "S1", "base", -100), ("A", "VAT18S", "", "tax", -18),
                ("B", "VAT0P", "", "base", 2), ("C", "VAT18P", "S1", "tax", 4),
                ("D", "VAT18S", "S2", "tax", -8), ("E", "WHT5S", "", "tax", 1),
                ("F", "UNKNOWN", "S1", "tax", -9)]
        detail, errors = self.data(rows)
        self.assertEqual(len(errors), 1)
        self.assertEqual(len(detail), 5)
        self.assertTrue(all(not r[11] and r[12] for r in detail))
        self.assertEqual(summarize(detail, {})["C5"][1], 0)

    def test_manual_effects_and_prior_credit(self):
        manual = self.schedule([("I1", -10, "-1.80", "Adjustment"),
                                ("I9", "", 2, "Goods"), ("I10", "", 3, "Services"),
                                ("O6", "", 4, "Correction"), ("C4", "", 5, "Prior return")])
        result = summarize([], manual)
        self.assertEqual(result["C3"][1], Decimal("0.80"))
        self.assertEqual(result["C5"][1], Decimal("-4.20"))
        self.assertEqual(len(OUTPUT), 9)
        self.assertEqual(len(INPUT), 11)

    def test_invalid_schedules(self):
        for row in [("C4", "", -1, "Credit"), ("O1", "", "NaN", "Bad"),
                    ("S1", 1, 1, "Sale"), ("I9", "", 1, ""), ("I1", "", 1, "Base missing")]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.schedule([row])
        with self.assertRaises(ValueError):
            self.schedule([("C4", "", 1, "A")] * 2)
        with self.assertRaises(ValueError):
            self.schedule([("C5", "", 1, "")], filed=True)

    def test_workbook_and_variances(self):
        detail, exceptions = self.data([("J", "VAT18S", "S1", "base", -100),
                                        ("J", "VAT18S", "S1", "tax", -18)])
        rows = [(k, 0 if k in HAS_BASE else "", "" if k in BASE_ONLY else 0, "") for k in LINES]
        filed = self.schedule(rows, filed=True)
        path = self.folder / "report.xlsx"
        write_workbook(path, *self.scope, detail, exceptions, {}, filed)
        with ZipFile(path) as archive:
            root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            cells = {c.get("r"): c for c in root.iterfind(".//{*}c")}
            self.assertEqual(len(LINES), 43)
            self.assertEqual(sum(c[0] in "EF" for c in cells if c[1:].isdigit()
                                 and int(c[1:]) > 6 and cells[c].find("{*}v") is not None), 55)
            self.assertEqual(cells["D54"].findtext("{*}f"), "D52-D53")
            self.assertEqual(cells["H54"].findtext("{*}v"), "18")
            self.assertEqual(cells["G8"].findtext("{*}v"), "100")
            self.assertNotIn("D32", cells)
        with self.assertRaises(FileExistsError):
            write_workbook(path, *self.scope, detail, exceptions)


    def test_unmapped_or_partial_export_cannot_report_zero_due(self):
        valid = [("J", "VAT18S", "S1", "base", -100), ("J", "VAT18S", "S1", "tax", -18)]
        unknown = [("B", "", "", "review", 50)]
        held = [("X", "VAT18P", "", "base", 50)]
        only_wht = [("W", "WHT5S", "", "tax", -5)]
        filed = self.schedule([(k, 0 if k in HAS_BASE else "",
                                "" if k in BASE_ONLY else 0, "") for k in LINES], filed=True)
        for i, rows in enumerate([unknown, only_wht, valid + unknown, valid + held]):
            with self.subTest(case=i):
                detail, errors = self.data(rows)
                path = self.folder / f"incomplete{i}.xlsx"
                write_workbook(path, *self.scope, detail, errors, {}, filed)
                with ZipFile(path) as archive:
                    sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
                    cells = {c.get("r"): c for c in sheet.iterfind(".//{*}c")}
                    self.assertEqual(cells["F54"].findtext("{*}v"), "0")
                    self.assertTrue({"D54", "D52", "D50", "D51", "H54", "G8"}.isdisjoint(cells))
                    self.assertEqual("D8" in cells, i >= 2)
                    self.assertIn(b"INCOMPLETE", archive.read("xl/sharedStrings.xml"))

    def test_all_adjustment_lines_are_separate(self):
        rows = [(k, "", n, "Correction") for n, k in enumerate(OUTPUT, 1)]
        rows += [(k, -20 if k == "I1" else "", -1 if k == "I1" else n, "Reference")
                 for n, k in enumerate(INPUT, 1)]
        manual = self.schedule(rows + [("C4", "", 8, "Prior period")])
        detail, errors = self.data([("A", "VAT18S", "S2", "base", -1000),
                                    ("A", "VAT18S", "S2", "tax", -180),
                                    ("B", "VAT18P", "P1", "base", 500),
                                    ("B", "VAT18P", "P1", "tax", 90)])
        self.assertFalse(errors)
        result = summarize(detail, manual)
        self.assertEqual(result["OUT"][1], 225)
        self.assertEqual(result["IN"], [480, 154])
        self.assertEqual(result["C5"][1], 63)
        path = self.folder / "adjusted.xlsx"
        write_workbook(path, *self.scope, detail, errors, manual)
        with ZipFile(path) as archive:
            root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            cells = {c.get("r"): c for c in root.iterfind(".//{*}c")}
            self.assertEqual(cells["D54"].findtext("{*}v"), "63")
            self.assertEqual(cells["D25"].findtext("{*}f"), "SUM(D16:D24)")
            self.assertEqual(cells["D47"].findtext("{*}f"), "SUM(D36:D46)")


if __name__ == "__main__":
    unittest.main()
