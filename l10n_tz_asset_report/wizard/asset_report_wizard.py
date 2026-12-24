from base64 import b64encode
from collections import defaultdict
from io import BytesIO

from xlsxwriter import Workbook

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

    xlsx_file = fields.Binary(readonly=True, attachment=False)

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
        # Expense credits reverse prior charges. Preserve their sign.
        return sum(line.balance for line in lines)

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
                if disposal_date < self.date_from:
                    continue
                if disposal_date <= self.date_to:
                    cost_disposals = asset.original_value

            cost_closing = cost_opening + cost_additions - cost_disposals

            # ── Accumulated Depreciation Movement ─────────────────
            acc_dep_opening = self._get_depreciation_before(asset, self.date_from)

            # Depreciation charge in the period
            period_lines = self._get_depreciation_lines(
                asset, self.date_from, self.date_to
            )
            dep_charge = sum(line.balance for line in period_lines)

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

    def _prepare_report(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_("Period Start must be before Period End."))
        self._compute_report_lines()

    def action_generate_report(self):
        """Compute data and render the PDF report."""
        self._prepare_report()
        return self.env.ref(
            "l10n_tz_asset_report.action_tz_asset_register_report"
        ).report_action(self)

    def action_preview(self):
        """Compute and show the wizard with populated lines (screen view)."""
        self._prepare_report()
        return {
            "type": "ir.actions.act_window",
            "res_model": "tz.asset.report.wizard",
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_export_xlsx(self):
        """Generate an Excel workbook using the same data as the PDF."""
        self._prepare_report()
        self.xlsx_file = b64encode(self._build_xlsx())
        filename = f"Fixed-Asset-Register-{self.date_to}.xlsx"
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{self._name}/{self.id}/xlsx_file?download=true&filename={filename}",
            "target": "download",
        }

    def _build_xlsx(self):
        """Write asset detail and category totals to separate worksheets."""
        amounts = (
            ("cost_opening", _("Opening Cost"), 1),
            ("cost_additions", _("Additions"), 1),
            ("cost_disposals", _("Cost Disposals"), -1),
            ("cost_closing", _("Closing Cost"), 1),
            ("acc_dep_opening", _("Opening Accumulated Depreciation"), -1),
            ("dep_charge", _("Depreciation Charge"), -1),
            ("dep_disposals", _("Depreciation on Disposals"), 1),
            ("acc_dep_closing", _("Closing Accumulated Depreciation"), -1),
            ("nbv_opening", _("Opening NBV"), 1),
            ("nbv_closing", _("Closing NBV"), 1),
        )
        amount_headers = [label for _, label, _ in amounts]
        detail_headers = [_("Category"), _("Asset"), _("Acquisition Date"), *amount_headers]
        if self.show_tra_rates:
            detail_headers.append(_("TRA Rate"))
        detail_headers.extend([_("IFRS Useful Life"), _("Status")])

        output = BytesIO()
        with Workbook(output, {"in_memory": True, "strings_to_formulas": False,
                               "strings_to_urls": False}) as workbook:
            title_format = workbook.add_format({"bold": True, "font_size": 14})
            header_format = workbook.add_format({
                "bold": True, "bg_color": "#E3EBF4", "text_wrap": True,
                "valign": "vcenter",
            })
            date_format = workbook.add_format({"num_format": "yyyy-mm-dd"})
            amount_format = workbook.add_format({"num_format": "#,##0.00;(#,##0.00)"})
            total_format = workbook.add_format({
                "bold": True, "top": 1, "num_format": "#,##0.00;(#,##0.00)",
            })
            rate_format = workbook.add_format({"num_format": "0.0%"})

            detail = workbook.add_worksheet("Asset Detail")
            summary = workbook.add_worksheet("Category Totals")
            header_row = 5
            for sheet, headers in (
                (detail, detail_headers),
                (summary, [_("Category"), *amount_headers]),
            ):
                sheet.write(0, 0, _("Fixed Asset Register"), title_format)
                sheet.write(1, 0, self.company_id.name)
                sheet.write(2, 0, _("Period Start"))
                sheet.write_datetime(2, 1, self.date_from, date_format)
                sheet.write(3, 0, _("Period End"))
                sheet.write_datetime(3, 1, self.date_to, date_format)
                sheet.write(4, 0, _("Currency"))
                sheet.write(4, 1, self.company_id.currency_id.name)
                sheet.write_row(header_row, 0, headers, header_format)
                sheet.set_row(header_row, 36)
                sheet.set_column(0, 0, 28)
                sheet.set_column(1, len(headers) - 1, 18)
                sheet.freeze_panes(header_row + 1, 1)
            detail.set_column(1, 1, 34)

            detail_row = header_row + 1
            for line in self.line_ids.sorted(lambda item: (
                item.asset_category_name or "", item.asset_name or "", item.id
            )):
                detail.write_row(detail_row, 0, [line.asset_category_name, line.asset_name])
                if line.acquisition_date:
                    detail.write_datetime(detail_row, 2, line.acquisition_date, date_format)
                detail.write_row(detail_row, 3, [
                    sign * line[field] for field, _, sign in amounts
                ], amount_format)
                next_column = 3 + len(amounts)
                if self.show_tra_rates:
                    if line.tra_rate:
                        detail.write_number(detail_row, next_column, line.tra_rate / 100, rate_format)
                    next_column += 1
                detail.write_row(detail_row, next_column, [line.ifrs_useful_life, line.asset_state])
                detail_row += 1
            detail.autofilter(header_row, 0, detail_row - 1, len(detail_headers) - 1)

            summary_row = header_row + 1
            for category in self.category_ids_result.sorted("category_name"):
                summary.write(summary_row, 0, category.category_name)
                summary.write_row(summary_row, 1, [
                    sign * category[field] for field, _, sign in amounts
                ], amount_format)
                summary_row += 1
            summary.write(summary_row, 0, _("Grand Total"), total_format)
            summary.write_row(summary_row, 1, [
                sign * self[f"total_{field}"] for field, _, sign in amounts
            ], total_format)

        return output.getvalue()
