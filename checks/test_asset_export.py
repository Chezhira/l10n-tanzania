"""Exercise the actual register calculator and Excel writer with an in-memory ORM stand-in.

These tests do not cover Odoo installation, record rules or live journal queries.
"""
import importlib.util
import sys
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree

from openpyxl import load_workbook

WIZARD = Path(__file__).resolve().parents[1] / "l10n_tz_asset_report" / "wizard"
START, END = date(2026, 1, 1), date(2026, 12, 31)


class Record(SimpleNamespace):
    def __getitem__(self, key):
        return getattr(self, key)


class Rows(list):
    def sorted(self, key):
        return sorted(self, key=key if callable(key) else lambda item: item[key])

    def unlink(self):
        self.clear()

    def create(self, values):
        if "asset_id" in values:
            for phase in ("opening", "closing"):
                values["nbv_" + phase] = values["cost_" + phase] - values["acc_dep_" + phase]
        self.append(Record(id=len(self) + 1, **values))


def load_wizard():
    spec = importlib.util.spec_from_file_location(
        "tz_checks.wizard.asset_report_wizard", WIZARD / "asset_report_wizard.py")
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "odoo": Record(api=MagicMock(), models=Record(TransientModel=Record),
                       fields=MagicMock(), _=lambda message, **kw: message % kw),
        "odoo.exceptions": Record(UserError=ValueError),
        "tz_checks.models.asset_report": Record(TRA_DEPRECIATION_RATES={"Plant": 25}),
    }):
        spec.loader.exec_module(module)
    return module.TzAssetReportWizard


Wizard = load_wizard()


def asset(number, acquired, cost, disposed=None):
    return Record(account_depreciation_expense_id=Record(id=1), id=number, name="=Plant", account_asset_id=Record(name="Plant"),
                  acquisition_date=acquired, original_value=cost, disposal_date=disposed,
                  state="close" if disposed else "open", method_number=60,
                  _fields={"state": Record(selection=[("open", "Active"), ("close", "Closed")])})


def report(assets, opening=(), charges=(), company="Demo", currency="TZS"):
    lines, categories = Rows(), Rows()
    wizard = Wizard(id=1, date_from=START, date_to=END, show_tra_rates=True,
                    show_fully_depreciated=True, line_ids=lines, category_ids_result=categories,
                    company_id=Record(name=company, currency_id=Record(name=currency)))
    wizard.ensure_one = lambda: None
    wizard.write = lambda fields: vars(wizard).update(fields)
    wizard._get_assets = lambda: assets
    wizard.env = {"tz.asset.report.line": lines, "tz.asset.report.category": categories,
                  "account.move.line": Record(search=lambda domain: [
                      Record(balance=value) for value in
                      (opening if ("move_id.date", "<", START) in domain else charges)
                  ])}
    wizard._prepare_report()
    return wizard


class AssetControls(unittest.TestCase):
    def test_export_reconciles_across_sheets(self):
        register = report([asset(1, date(2025, 1, 1), 1000, END),
                           asset(2, START, 500)], charges=[50])
        book = load_workbook(BytesIO(register._build_xlsx()))
        self.addCleanup(book.close)
        detail, summary = book["Asset Detail"], book["Category Totals"]
        self.assertEqual(detail["B7"].data_type, "s")
        self.assertEqual(detail["C7"].value.date(), date(2025, 1, 1))
        self.assertEqual(detail["N7"].value, 0.25)
        expected = [1000, 500, -1000, 500, 0, -100, 50, -50, 1000, 450]
        for index, amount in enumerate(expected):
            self.assertEqual(sum(detail.cell(row, 4 + index).value for row in (7, 8)), amount)
            for row in (7, 8):
                self.assertEqual(summary.cell(row, 2 + index).value, amount)

    def test_posted_credits_reduce_depreciation(self):
        register = report([asset(1, date(2025, 1, 1), 1000)], [100, -25], [50, -10])
        self.assertEqual(register.total_nbv_opening, 925)
        self.assertEqual(register.total_nbv_closing, 885)

    def test_prior_disposal_excluded(self):
        register = report([asset(1, date(2024, 1, 1), 1000, date(2025, 12, 31))])
        self.assertEqual(register.total_cost_opening, 0)
        self.assertFalse(register.line_ids)

    def test_empty_rerun_and_invalid_period(self):
        assets = [asset(1, START, 1000)]
        register = report(assets)
        assets.clear()
        register._prepare_report()
        self.assertEqual(register.total_cost_closing, 0)
        self.assertEqual(register.total_nbv_closing, 0)
        self.assertFalse(register.category_ids_result)
        register.date_from = date(2027, 1, 1)
        with self.assertRaises(ValueError):
            register._prepare_report()

    def test_form_buttons_have_methods(self):
        form = ElementTree.parse(WIZARD / "asset_report_wizard_views.xml")
        buttons = form.findall(".//button[@type='object']")
        self.assertIn("action_export_xlsx", [b.get("name") for b in buttons])
        for button in buttons:
            self.assertTrue(callable(getattr(Wizard, button.get("name"))))
