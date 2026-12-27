import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock


class GrossBasis(unittest.TestCase):
    def test_existing_rule(self):
        root = Path(__file__).resolve().parents[1] / "l10n_tz_hr_payroll" / "l10n_tz_hr_payroll"
        self.assertIn("contract._tz_wcf_gross_amount(categories.TZ_GROSS)",
                      (root / "data/hr.salary.rule.xml").read_text())
        spec = importlib.util.spec_from_file_location("contract", root / "models/hr_contract.py")
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"odoo": MagicMock(models=SimpleNamespace(Model=SimpleNamespace))}):
            spec.loader.exec_module(mod)
        contract = mod.HrContract(tz_wcf_rate=0.5, ensure_one=lambda: None)
        for gross, expected in [(1100000,5500),(1000001,5000.01),(-1000001,-5000.01)]:
            self.assertEqual(contract._tz_wcf_gross_amount(gross), expected)
        contract.tz_wcf_rate = -1
        with self.assertRaises(ValueError):
            contract._tz_wcf_gross_amount(1000000)
