from odoo import api, fields, models


class HrPayslip(models.Model):
    """Tanzania Payslip — auto-recovers loans and advances on confirmation."""

    _inherit = "hr.payslip"

    def action_payslip_done(self):
        """On payslip confirmation, create loan recovery lines
        and close fully-recovered loans/advances."""
        res = super().action_payslip_done()
        for payslip in self.filtered(lambda p: p.state == "done"):
            payslip._tz_process_loan_recovery()
        return res

    def _tz_process_loan_recovery(self):
        """Create recovery lines for all active loans/advances
        matching the payslip deduction lines."""
        self.ensure_one()
        LoanLine = self.env["hr.loan.line"]
        Loan = self.env["hr.loan"]

        # Find the loan/advance deduction line on the payslip
        deduction_line = self.line_ids.filtered(
            lambda l: l.code == "TZ_LOAN_DED" and l.total != 0
        )
        if not deduction_line:
            return

        total_deducted = abs(deduction_line.total)
        if total_deducted <= 0:
            return

        # Get active loans for this employee, ordered oldest first
        active_loans = Loan.search([
            ("employee_id", "=", self.employee_id.id),
            ("state", "in", ["approved", "active"]),
        ], order="date_issued asc")

        remaining = total_deducted
        for loan in active_loans:
            if remaining <= 0:
                break
            instalment = loan._get_instalment_for_month(self.date_to)
            recovered = min(instalment, remaining, loan.balance_outstanding)
            if recovered <= 0:
                continue

            # Activate if still approved
            if loan.state == "approved":
                loan.state = "active"

            # Create recovery line
            LoanLine.create({
                "loan_id": loan.id,
                "date": self.date_to,
                "payslip_id": self.id,
                "amount_recovered": recovered,
                "state": "done",
            })
            remaining -= recovered

            # Auto-close if fully recovered
            loan._compute_recovery()
            if loan.balance_outstanding <= 0.01:  # tolerance for rounding
                loan.state = "closed"

    @staticmethod
    def _tz_compute_paye(gross):
        """Tanzania PAYE computation — progressive 5-band scale.

        Mirrors the standard TRA Excel formula:
        =IF(gross<=270000, 0,
            IF(gross<=520000, (gross-270000)*0.08,
                IF(gross<=760000, (gross-520000)*0.20 + 20000,
                    IF(gross<=1000000, (gross-760000)*0.25 + 68000,
                        (gross-1000000)*0.30 + 128000))))

        Band boundary constants:
            20,000  = max tax in band 2 (270k-520k at 8%)
            68,000  = 20,000 + max tax in band 3 (520k-760k at 20%)
            128,000 = 68,000 + max tax in band 4 (760k-1M at 25%)

        Args:
            gross: Monthly gross salary in TZS

        Returns:
            float: PAYE amount (positive — rule applies negative sign)

        NOTE: Verify bands annually against TRA Finance Act amendments.
        Last confirmed: Finance Act 2023/2024.
        """
        if gross <= 270_000:
            return 0.0
        elif gross <= 520_000:
            return round((gross - 270_000) * 0.08, 2)
        elif gross <= 760_000:
            return round((gross - 520_000) * 0.20 + 20_000, 2)
        elif gross <= 1_000_000:
            return round((gross - 760_000) * 0.25 + 68_000, 2)
        else:
            return round((gross - 1_000_000) * 0.30 + 128_000, 2)
