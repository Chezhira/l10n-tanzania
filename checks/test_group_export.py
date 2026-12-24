"""Consolidated workbook controls using fictitious companies and FX rates."""
import unittest
from io import BytesIO
from unittest.mock import Mock

from openpyxl import load_workbook
from test_asset_export import END, START, Record, asset, report


class GroupControls(unittest.TestCase):
    def setUp(self):
        self.currency = Record(id=10, name="USD", decimal_places=2, round=lambda x: round(x, 2))
        self.tz = report([asset(1, START, 2500000)], charges=[250000], company="A")
        self.us = report([asset(2, START, 500)], charges=[50], company="B", currency="USD")

    def test_group_total_and_native_detail(self):
        data = self.tz._build_group_xlsx([(self.tz, 0.0004), (self.us, 1)], self.currency)
        book = load_workbook(BytesIO(data))
        self.addCleanup(book.close)
        summary, detail = book["Group Summary"], book["Company Asset Detail"]
        self.assertEqual(summary["B7"].value, "USD")
        for column in range(4, 14):
            self.assertEqual(summary.cell(7, column).value,
                             sum(summary.cell(row, column).value for row in (8, 9)))
        self.assertEqual(summary["G7"].value, 1500)
        self.assertEqual(summary["K7"].value, -150)
        self.assertEqual(summary["M7"].value, 1350)
        self.assertTrue(summary.row_dimensions[7].collapsed)
        self.assertTrue(summary.row_dimensions[8].hidden)
        self.assertEqual(summary.row_dimensions[9].outlineLevel, 1)
        self.assertEqual(detail["B2"].value, "TZS")
        self.assertEqual(detail["O2"].value, 2250000)
        self.assertEqual(detail["B3"].value, "USD")
        self.assertEqual(detail["O3"].value, 450)

    def test_no_fallback_when_history_is_missing(self):
        company = self.tz.company_id
        company.root_id = Record(id=77)
        source = company.currency_id
        source._convert = Mock(return_value=0.0004)
        rates = Mock()
        self.tz.env["res.currency.rate"] = rates
        rates.search_count.return_value = 0
        self.assertEqual(self.tz._get_consolidation_rate(company, source), 1)
        rates.search_count.assert_not_called()
        with self.assertRaisesRegex(ValueError, "No USD"):
            self.tz._get_consolidation_rate(company, self.currency)
        source._convert.assert_not_called()
        filters = rates.search_count.call_args.args[0]
        self.assertIn(("name", "<=", END), filters)
        self.assertIn(("company_id", "in", [False, 77]), filters)
        self.assertIn(("currency_id", "=", 10), filters)
        rates.search_count.return_value = 1
        self.assertEqual(self.tz._get_consolidation_rate(company, self.currency), 0.0004)
        source._convert.assert_called_once_with(1.0, self.currency, company, END, round=False)

    def test_disabled_company_is_rejected_before_export(self):
        self.tz.consolidation_company_ids = {1, 2}
        self.tz.consolidation_currency_id = self.currency
        self.tz.env = Record(companies={1})
        with self.assertRaisesRegex(ValueError, "enabled"):
            self.tz.action_export_group_xlsx()
