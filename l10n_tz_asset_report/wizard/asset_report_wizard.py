from collections import defaultdict
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from ..models.asset_report import TRA_DEPRECIATION_RATES


class TzAssetReportWizard(models.TransientModel):
    """Tanzania Fixed Asset Register Report Wizard.

    Computes the full asset register for a given period and company,
    then renders it as a PDF report.

    Report structure (per asset category):
        Cost:           Opening B/F | Additions | Disposals | Closing C/F
        Acc. Dep.:      Opening B/F | Charge     | Disposals | Closing C/F
        NBV:            Opening     |            |           | Closing
    """

    _name = "tz.asset.report.wizard"
    _description = "Tanzania Asset Register Report Wizard"

    # ── Report Parameters ─────────────────────────────────────────────
    date_from = fields.Date(
        string="Period Start",
        required=True,
        default=lambda self: fields.Date.today().replace(month=1, day=1),
        help="Start of the reporting period (usually financial year start).",
    )
    date_to = fields.Date(
        string="Period End (As At Date)",
        required=True,
        default=fields.Date.today,
        help="As-at date for the report. Assets are shown as at this date.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    asset_state_filter = fields.Selection(
        [
            ("all", "All Assets"),
            ("open", "Active (Running)"),
            ("close", "Fully Depreciated"),
            ("draft", "Draft Only"),
        ],
        string="Asset Status",
        default="open",
        required=True,
    )
    category_ids = fields.Many2many(
        "account.account",
        string="Asset Accounts (Categories)",
        domain=[("account_type", "in", ["asset_fixed", "asset_non_current"])],
        help="Filter by asset GL account (used as category). Leave blank to include all.",
    )
    show_fully_depreciated = fields.Boolean(
        string="Include Fully Depreciated Assets",
        default=True,
        help="Include assets with NBV = 0 or salvage value only.",
    )
    show_tra_rates = fields.Boolean(
        string="Show TRA Depreciation Rates",
        default=True,
        help="Display TRA allowable depreciation rates alongside IFRS rates.",
    )

    # ── Computed Report Lines ─────────────────────────────────────────
    line_ids = fields.One2many(
        "tz.asset.report.line",
        "wizard_id",
        string="Report Lines",
    )
    category_ids_result = fields.One2many(
        "tz.asset.report.category",
        "wizard_id",
        string="Category Subtotals",
    )

    # ── Grand Totals ──────────────────────────────────────────────────
    total_cost_opening = fields.Float(digits=(16, 2))
    total_cost_additions = fields.Float(digits=(16, 2))
    total_cost_disposals = fields.Float(digits=(16, 2))
    total_cost_closing = fields.Float(digits=(16, 2))
    total_acc_dep_opening = fields.Float(digits=(16, 2))
    total_dep_charge = fields.Float(digits=(16, 2))
    total_dep_disposals = fields.Float(digits=(16, 2))
    total_acc_dep_closing = fields.Float(digits=(16, 2))
    total_nbv_opening = fields.Float(digits=(16, 2))
    total_nbv_closing = fields.Float(digits=(16, 2))

    def _get_assets(self):
        """Fetch assets matching the wizard filters."""
        domain = [("company_id", "=", self.company_id.id)]

        if self.asset_state_filter != "all":
            domain.append(("state", "=", self.asset_state_filter))

        if self.category_ids:
            domain.append(("account_asset_id", "in", self.category_ids.ids))

        # Only assets acquired on or before the report date
        domain.append(("acquisition_date", "<=", self.date_to))

        return self.env["account.asset"].search(domain)

    def _get_depreciation_lines(self, asset, date_from, date_to):
        """Get posted depreciation lines for an asset within a date range."""
        return self.env["account.move.line"].search([
            ("asset_id", "=", asset.id),
            ("move_id.state", "=", "posted"),
            ("move_id.date", ">=", date_from),
            ("move_id.date", "<=", date_to),
            ("account_id", "=", asset.account_depreciation_expense_id.id),
        ])

    def _get_depreciation_before(self, asset, date):
        """Get total accumulated depreciation posted before a given date."""
        lines = self.env["account.move.line"].search([
            ("asset_id", "=", asset.id),
            ("move_id.state", "=", "posted"),
            ("move_id.date", "<", date),
            ("account_id", "=", asset.account_depreciation_expense_id.id),
        ])
        return sum(abs(l.balance) for l in lines)

    def _get_tra_rate(self, category_name):
        """Look up TRA depreciation rate by category name."""
        for key, rate in TRA_DEPRECIATION_RATES.items():
            if key.lower() in category_name.lower() or category_name.lower() in key.lower():
                return rate
        return 0.0

    def _compute_report_lines(self):
        """Main computation engine — builds all report lines."""
        self.line_ids.unlink()
        self.category_ids_result.unlink()

        assets = self._get_assets()
        if not assets:
            return

        Line = self.env["tz.asset.report.line"]
        CategoryLine = self.env["tz.asset.report.category"]

        # Group assets by category
        category_data = defaultdict(lambda: {
            "cost_opening": 0, "cost_additions": 0,
            "cost_disposals": 0, "cost_closing": 0,
            "acc_dep_opening": 0, "dep_charge": 0,
            "dep_disposals": 0, "acc_dep_closing": 0,
        })

        grand = defaultdict(float)

        for asset in assets:
            # In Odoo 17+, account.asset.category was removed.
            # Assets are now grouped by their asset GL account (account_asset_id).
            category_name = (
                asset.account_asset_id.name
                if asset.account_asset_id
                else "Uncategorised"
            )

            # ── Cost Movement ──────────────────────────────────────
            # Opening cost = original value if acquired before period start
            if asset.acquisition_date and asset.acquisition_date < self.date_from:
                cost_opening = asset.original_value
                cost_additions = 0.0
            else:
                # Acquired during the period
                cost_opening = 0.0
                cost_additions = asset.original_value

            # Disposals during period (if asset disposed in period)
            # disposal_date is set by Odoo when an asset is sold/disposed
            cost_disposals = 0.0
            disposal_date = getattr(asset, "disposal_date", None)
            if asset.state == "close" and disposal_date:
                if self.date_from <= disposal_date <= self.date_to:
                    cost_disposals = asset.original_value

            cost_closing = cost_opening + cost_additions - cost_disposals

            # ── Accumulated Depreciation Movement ─────────────────
            acc_dep_opening = self._get_depreciation_before(asset, self.date_from)

            # Depreciation charge in the period
            period_lines = self._get_depreciation_lines(
                asset, self.date_from, self.date_to
            )
            dep_charge = sum(abs(l.balance) for l in period_lines)

            # Depreciation on disposed assets
            dep_disposals = 0.0
            if cost_disposals > 0:
                dep_disposals = acc_dep_opening + dep_charge

            acc_dep_closing = acc_dep_opening + dep_charge - dep_disposals

            # Skip fully depreciated if not requested
            nbv_closing = cost_closing - acc_dep_closing
            if not self.show_fully_depreciated and nbv_closing <= 0:
                continue

            # ── TRA Rate Lookup ────────────────────────────────────
            tra_rate = self._get_tra_rate(category_name)

            # ── IFRS Method ────────────────────────────────────────
            method_map = {
                "linear": "Straight Line",
                "degressive": "Declining Balance",
                "degressive_then_linear": "Declining then SL",
            }
            ifrs_method = method_map.get(
                asset.method if hasattr(asset, "method") else "", "Straight Line"
            )
            ifrs_life = (
                f"{asset.method_number} months"
                if hasattr(asset, "method_number") and asset.method_number
                else "—"
            )

            # ── Create Report Line ─────────────────────────────────
            Line.create({
                "wizard_id": self.id,
                "asset_id": asset.id,
                "asset_name": asset.name,
                "asset_code": asset.code if hasattr(asset, "code") else "",
                "asset_category_name": category_name,
                "acquisition_date": asset.acquisition_date,
                "cost_opening": cost_opening,
                "cost_additions": cost_additions,
                "cost_disposals": cost_disposals,
                "cost_closing": cost_closing,
                "acc_dep_opening": acc_dep_opening,
                "dep_charge": dep_charge,
                "dep_disposals": dep_disposals,
                "acc_dep_closing": acc_dep_closing,
                "ifrs_useful_life": ifrs_life,
                "ifrs_method": ifrs_method,
                "tra_rate": tra_rate,
                "asset_state": dict(asset._fields["state"].selection).get(
                    asset.state, asset.state
                ),
                "salvage_value": asset.salvage_value if hasattr(asset, "salvage_value") else 0.0,
            })

            # ── Accumulate category totals ─────────────────────────
            cat = category_data[category_name]
            cat["cost_opening"] += cost_opening
            cat["cost_additions"] += cost_additions
            cat["cost_disposals"] += cost_disposals
            cat["cost_closing"] += cost_closing
            cat["acc_dep_opening"] += acc_dep_opening
            cat["dep_charge"] += dep_charge
            cat["dep_disposals"] += dep_disposals
            cat["acc_dep_closing"] += acc_dep_closing

            # ── Grand totals ───────────────────────────────────────
            grand["cost_opening"] += cost_opening
            grand["cost_additions"] += cost_additions
            grand["cost_disposals"] += cost_disposals
            grand["cost_closing"] += cost_closing
            grand["acc_dep_opening"] += acc_dep_opening
            grand["dep_charge"] += dep_charge
            grand["dep_disposals"] += dep_disposals
            grand["acc_dep_closing"] += acc_dep_closing

        # ── Create category subtotal rows ──────────────────────────
        for cat_name, totals in category_data.items():
            CategoryLine.create({
                "wizard_id": self.id,
                "category_name": cat_name,
                "cost_opening": totals["cost_opening"],
                "cost_additions": totals["cost_additions"],
                "cost_disposals": totals["cost_disposals"],
                "cost_closing": totals["cost_closing"],
                "acc_dep_opening": totals["acc_dep_opening"],
                "dep_charge": totals["dep_charge"],
                "dep_disposals": totals["dep_disposals"],
                "acc_dep_closing": totals["acc_dep_closing"],
                "nbv_opening": totals["cost_opening"] - totals["acc_dep_opening"],
                "nbv_closing": totals["cost_closing"] - totals["acc_dep_closing"],
            })

        # ── Write grand totals ─────────────────────────────────────
        self.write({
            "total_cost_opening": grand["cost_opening"],
            "total_cost_additions": grand["cost_additions"],
            "total_cost_disposals": grand["cost_disposals"],
            "total_cost_closing": grand["cost_closing"],
            "total_acc_dep_opening": grand["acc_dep_opening"],
            "total_dep_charge": grand["dep_charge"],
            "total_dep_disposals": grand["dep_disposals"],
            "total_acc_dep_closing": grand["acc_dep_closing"],
            "total_nbv_opening": grand["cost_opening"] - grand["acc_dep_opening"],
            "total_nbv_closing": grand["cost_closing"] - grand["acc_dep_closing"],
        })

    def action_generate_report(self):
        """Compute data and render the PDF report."""
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_("Period Start must be before Period End."))
        self._compute_report_lines()
        return self.env.ref(
            "l10n_tz_asset_report.action_tz_asset_register_report"
        ).report_action(self)

    def action_preview(self):
        """Compute and show the wizard with populated lines (screen view)."""
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_("Period Start must be before Period End."))
        self._compute_report_lines()
        return {
            "type": "ir.actions.act_window",
            "res_model": "tz.asset.report.wizard",
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }
