"""Synthetic CRDB fixtures. No bank or Odoo connection required."""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reportlab.pdfgen import canvas

SCRIPT = Path(__file__).resolve().parents[1] / "l10n_tz_bank" / "crdb_to_odoo.py"
HEADER = "Date,Description,Debit,Credit,Balance\n"
CREDIT = "01/06/2026,Deposit,,120.25,220.25\n"
DEBIT = "02/06/2026,Fee,20.25,,200.00\n"


class BankControls(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "import.csv"

    def convert(self, source, opening="100", closing="200", *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(source), str(self.output),
             "--opening", opening, "--closing", closing, *extra],
            capture_output=True, text=True, timeout=15,
        )

    def statement(self, rows):
        path = self.output.with_name("statement.csv")
        path.write_text(HEADER + rows, encoding="utf-8")
        return path

    def verify_output(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.output.open(encoding="utf-8") as file:
            self.assertEqual(list(csv.reader(file)), [
                ["Date", "Label", "Amount"],
                ["2026-06-01", "Deposit", "120.25"],
                ["2026-06-02", "Fee", "-20.25"],
            ])

    def test_reverse_order_and_no_overwrite(self):
        source = self.statement(DEBIT + CREDIT)
        self.verify_output(self.convert(source, "100", "200", "--newest-first"))
        before = self.output.read_bytes()
        self.assertNotEqual(self.convert(self.statement(CREDIT + DEBIT)).returncode, 0)
        self.assertEqual(self.output.read_bytes(), before)

    def test_reject_unreconciled_or_ambiguous_csv(self):
        for rows, reason in [
            (CREDIT + CREDIT, "duplicate transaction"),
            (CREDIT.replace("220.25", "220.24") + DEBIT, "running balance"),
            (CREDIT, "closing balance"),
            (CREDIT.replace(",,", ",1,"), "exactly one"),
            (CREDIT + DEBIT.replace("02/06", "31/05"), "out of order"),
        ]:
            with self.subTest(reason=reason):
                result = self.convert(self.statement(rows))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertFalse(self.output.exists())

    def pdf(self, credit="120.25 TZS"):
        path = self.output.with_name("statement.pdf")
        doc = canvas.Canvas(str(path))
        for i, line in enumerate([
            "Posting Date    Details    Value Date    Debit    Credit    Book Balance",
            "01.06.2026    Deposit    01.06.2026    0.00    120.25    220.25",
            "02.06.2026    Fee        02.06.2026    20.25    0.00    200.00",
            "Total Value for Credit : " + credit,
            "Total Value for Debit : 20.25 TZS",
            "Summary of Book Balance as at 30/06/2026 : 200.00 TZS",
        ]):
            doc.setFont("Courier", 10)
            doc.drawString(35, 750 - i * 16, line)
        doc.save()
        return path

    def test_pdf_amounts_and_descriptions(self):
        self.verify_output(self.convert(self.pdf()))

    def test_pdf_summary_checks(self):
        for value, reason in [("120.26 TZS", "totals"), ("120.25 USD", "currencies")]:
            with self.subTest(value=value):
                result = self.convert(self.pdf(value))
                self.assertIn(reason, result.stderr)
                self.assertFalse(self.output.exists())
        self.assertIn("opening balance", self.convert(self.pdf(), "99").stderr)
        self.assertFalse(self.output.exists())
