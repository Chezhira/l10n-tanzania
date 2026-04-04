from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrLoan(models.Model):
    """Tanzania Staff Loan and Salary Advance Management.

    Handles two transaction types:
    1. LOAN — Formal staff loan, recovered in monthly instalments over a set period
    2. ADVANCE — Salary advance (issued mid-month or start-of-month),
                 recovered in full at end-of-month payroll

    Workflow:
        Draft → Approved → Active (being recovered) → Closed (fully recovered)
    """

    _name = "hr.loan"
    _description = "Tanzania Staff Loan / Salary Advance"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_issued desc, id desc"

    name = fields.Char(
        string="Reference",
        required=True,
        readonly=True,
        default="New",
        copy=False,
        tracking=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        tracking=True,
        index=True,
    )
    loan_type = fields.Selection(
        [
            ("loan", "Staff Loan"),
            ("advance", "Salary Advance"),
        ],
        string="Type",
        required=True,
        default="advance",
        tracking=True,
        help="Loan: recovered in monthly instalments.\n"
             "Advance: issued mid/start of month, recovered in full at month-end payroll.",
    )
    amount = fields.Float(
        string="Amount Issued (TZS)",
        required=True,
        tracking=True,
        help="Total amount of loan or advance issued to employee.",
    )
    date_issued = fields.Date(
        string="Date Issued",
        required=True,
        default=fields.Date.today,
        tracking=True,
    )

    # Loan-specific fields
    instalment_amount = fields.Float(
        string="Monthly Instalment (TZS)",
        help="Fixed monthly deduction from payslip. For loans only.\n"
             "For advances, the full amount is recovered in the next payroll run.",
    )
    num_instalments = fields.Integer(
        string="Number of Instalments",
        help="Total number of monthly deductions to fully recover the loan.",
    )

    # Recovery tracking
    amount_recovered = fields.Float(
        string="Amount Recovered (TZS)",
        compute="_compute_recovery",
        store=True,
        help="Total amount recovered so far via payslip deductions.",
    )
    balance_outstanding = fields.Float(
        string="Balance Outstanding (TZS)",
        compute="_compute_recovery",
        store=True,
        help="Remaining amount to be recovered.",
    )
    loan_line_ids = fields.One2many(
        "hr.loan.line",
        "loan_id",
        string="Recovery Lines",
    )

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("approved", "Approved"),
            ("active", "Active (Recovering)"),
            ("closed", "Closed"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        tracking=True,
        index=True,
    )

    # Link to contract for easy access in salary rules
    contract_id = fields.Many2one(
        "hr.contract",
        string="Contract",
        related="employee_id.contract_id",
        store=True,
    )

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
    )

    notes = fields.Text(string="Notes / Authorisation")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                prefix = "ADV" if vals.get("loan_type") == "advance" else "LOAN"
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "hr.loan"
                ) or f"{prefix}/NEW"
        return super().create(vals_list)

    @api.depends("loan_line_ids.amount_recovered", "loan_line_ids.state")
    def _compute_recovery(self):
        for loan in self:
            recovered = sum(
                line.amount_recovered
                for line in loan.loan_line_ids
                if line.state == "done"
            )
            loan.amount_recovered = recovered
            loan.balance_outstanding = loan.amount - recovered

    def action_approve(self):
        for loan in self:
            if loan.state != "draft":
                raise UserError(_("Only draft loans can be approved."))
            if loan.amount <= 0:
                raise UserError(_("Loan amount must be greater than zero."))
            loan.state = "approved"

    def action_activate(self):
        """Activate loan — called when first payslip deduction is posted."""
        for loan in self:
            if loan.state not in ("approved",):
                raise UserError(_("Only approved loans can be activated."))
            loan.state = "active"

    def action_close(self):
        """Close loan — called automatically when balance reaches zero."""
        for loan in self:
            loan.state = "closed"

    def action_cancel(self):
        for loan in self:
            if loan.state in ("closed",):
                raise UserError(_("Cannot cancel a fully recovered loan."))
            loan.state = "cancelled"

    def _get_instalment_for_month(self, payslip_date):
        """Return the deduction amount for a given payslip month.

        For advances: full amount if not yet recovered.
        For loans: monthly instalment if balance remains.
        """
        self.ensure_one()
        if self.state not in ("approved", "active"):
            return 0.0
        if self.balance_outstanding <= 0:
            return 0.0

        if self.loan_type == "advance":
            # Advance: recover in full in the next payroll after issuance
            return min(self.amount, self.balance_outstanding)
        else:
            # Loan: recover fixed instalment, capped at outstanding balance
            return min(self.instalment_amount, self.balance_outstanding)


class HrLoanLine(models.Model):
    """Individual recovery line per payslip for a loan or advance."""

    _name = "hr.loan.line"
    _description = "Loan Recovery Line"
    _order = "date desc"

    loan_id = fields.Many2one(
        "hr.loan",
        string="Loan / Advance",
        required=True,
        ondelete="cascade",
        index=True,
    )
    employee_id = fields.Many2one(
        related="loan_id.employee_id",
        store=True,
        string="Employee",
    )
    date = fields.Date(string="Payslip Date", required=True)
    payslip_id = fields.Many2one(
        "hr.payslip",
        string="Payslip",
        ondelete="set null",
    )
    amount_recovered = fields.Float(
        string="Amount Recovered (TZS)",
        required=True,
    )
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Done")],
        default="draft",
    )
