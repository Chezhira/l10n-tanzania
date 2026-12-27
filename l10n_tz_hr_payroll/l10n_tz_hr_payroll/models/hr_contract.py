from decimal import Decimal, ROUND_HALF_UP

from odoo import api, fields, models


class HrContract(models.Model):
    """Tanzania contract extensions for statutory payroll configuration."""

    _inherit = "hr.contract"

    # ── WCF ──────────────────────────────────────────────────────────
    tz_wcf_rate = fields.Float(
        string="WCF Rate (%)",
        default=0.5,
        help="Workers Compensation Fund rate for this employee's industry.\n"
             "Default: 0.5% (clerical/office — low risk)\n"
             "Manufacturing: ~1.0%\n"
             "Construction/Mining: ~2.0%\n"
             "Contact WCF Tanzania for exact industry classification.",
    )

    # ── HESLB ─────────────────────────────────────────────────────────
    tz_heslb_active = fields.Boolean(
        string="HESLB Loan Active",
        default=False,
        help="Tick if this employee has an active HESLB loan deduction.\n"
             "Deduction = 15% of basic salary, per HESLB Act.\n"
             "No manual amount needed — calculated automatically.",
    )

    # ── Optional Allowances ───────────────────────────────────────────
    tz_housing_allowance = fields.Float(
        string="Housing Allowance (TZS)",
        default=0.0,
        help="Monthly housing allowance. Taxable — included in gross for PAYE.",
    )
    tz_transport_allowance = fields.Float(
        string="Transport Allowance (TZS)",
        default=0.0,
        help="Monthly transport allowance. Taxable per TRA — included in gross.",
    )

    # ── Loan / Advance Summary (computed) ────────────────────────────
    tz_active_loan_ids = fields.One2many(
        "hr.loan",
        "contract_id",
        string="Active Loans & Advances",
        domain=[("state", "in", ["approved", "active"])],
    )
    tz_total_loan_balance = fields.Float(
        string="Total Loan Balance Outstanding (TZS)",
        compute="_compute_loan_balance",
        help="Sum of all outstanding loan and advance balances for this employee.",
    )
    tz_monthly_loan_deduction = fields.Float(
        string="Total Monthly Loan Deduction (TZS)",
        compute="_compute_loan_balance",
        help="Total amount that will be deducted from next payslip for loans/advances.",
    )

    def _tz_wcf_gross_amount(self, gross):
        """Preserve the existing gross basis. Review against the separate payroll add-on."""
        self.ensure_one()
        base = Decimal(str(gross))
        rate = Decimal(str(self.tz_wcf_rate or 0.5))
        if not base.is_finite() or not rate.is_finite() or not 0 < rate <= 100:
            raise ValueError("Review the gross basis and WCF percentage")
        return float((base * rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def _compute_loan_balance(self):
        for contract in self:
            active_loans = self.env["hr.loan"].search([
                ("employee_id", "=", contract.employee_id.id),
                ("state", "in", ["approved", "active"]),
            ])
            contract.tz_total_loan_balance = sum(
                l.balance_outstanding for l in active_loans
            )
            # Total loan/advance deduction for next payslip
            contract.tz_monthly_loan_deduction = sum(
                l._get_instalment_for_month(fields.Date.today())
                for l in active_loans
            )
