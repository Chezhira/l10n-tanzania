from odoo import models


class AccountChartTemplate(models.AbstractModel):
    """Tanzania Chart of Accounts Template.

    Defines the chart template configuration for Tanzania (TZ).
    Currency: Tanzanian Shilling (TZS)
    Tax authority: Tanzania Revenue Authority (TRA)
    """

    _inherit = "account.chart.template"

    def _get_tz_template_data(self):
        return {
            "code_digits": 8,
            "currency_id": "base.TZS",
            "country_id": "base.tz",
            # Standard Tanzanian bank/cash account prefixes
            # Adjust these to match your preferred chart structure
            "bank_account_code_prefix": "11020",
            "cash_account_code_prefix": "11010",
            "transfer_account_code_prefix": "11030",
            "property_account_receivable_id": "l10n_tz.account_account_110100",
            "property_account_payable_id": "l10n_tz.account_account_210100",
            "property_account_expense_categ_id": "l10n_tz.account_account_510100",
            "property_account_income_categ_id": "l10n_tz.account_account_410100",
            "property_stock_valuation_account_id": "l10n_tz.account_account_130100",
            "property_stock_account_input_categ_id": "l10n_tz.account_account_210200",
            "property_stock_account_output_categ_id": "l10n_tz.account_account_510100",
        }

    def _get_tz_res_company(self):
        return {
            "account_fiscal_country_id": "base.tz",
            "anglo_saxon_accounting": True,  # Recommended for inventory-heavy Tanzanian businesses
        }
