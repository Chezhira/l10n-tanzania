from odoo import api, fields, models

# TRA Depreciation Rates (Income Tax Act 2004 as amended)
# These are the MAXIMUM rates allowable for tax purposes.
# IFRS useful lives may differ — both shown on report for audit transparency.
TRA_DEPRECIATION_RATES = {
    "Buildings (Permanent)": 5.0,           # 5% SL — Class 1
    "Buildings (Temporary)": 10.0,          # 10% SL — Class 1
    "Leasehold Improvements": 20.0,         # 20% DB — Class 2
    "Plant & Machinery": 20.0,              # 20% DB — Class 2
    "Motor Vehicles": 25.0,                 # 25% DB — Class 3
    "Office Equipment & Furniture": 12.5,   # 12.5% DB — Class 2
    "Computer Equipment": 33.3,             # 33.3% DB — Class 3
    "Generator & Power Equipment": 20.0,    # 20% DB — Class 2
    "Cages & Aquaculture Infrastructure": 20.0,  # 20% DB — Class 2
    "Processing Equipment": 20.0,           # 20% DB — Class 2
    "Intangible Assets - Software": 20.0,   # 20% SL — Class 4
    "Capital Work in Progress": 0.0,        # Not depreciated until in use
}


class TzAssetReportLine(models.TransientModel):
    """Single line in the Tanzania asset register report.

    Each line represents one asset at the reporting date,
    showing full movement: cost, accumulated depreciation, NBV.
    """

    _name = "tz.asset.report.line"
    _description = "Tanzania Asset Register Report Line"
    _order = "asset_category_name, asset_name"

    wizard_id = fields.Many2one("tz.asset.report.wizard", ondelete="cascade")

    # Asset identification
    asset_id = fields.Many2one("account.asset", string="Asset")
    asset_name = fields.Char(string="Asset Name")
    asset_code = fields.Char(string="Asset Code / Tag")
    asset_category_name = fields.Char(string="Category")
    acquisition_date = fields.Date(string="Acquisition Date")
    location = fields.Char(string="Location / Department")

    # Cost movement
    cost_opening = fields.Float(string="Cost B/F (TZS)", digits=(16, 2))
    cost_additions = fields.Float(string="Additions (TZS)", digits=(16, 2))
    cost_disposals = fields.Float(string="Disposals (TZS)", digits=(16, 2))
    cost_closing = fields.Float(string="Cost C/F (TZS)", digits=(16, 2))

    # Accumulated depreciation movement
    acc_dep_opening = fields.Float(string="Acc. Dep. B/F (TZS)", digits=(16, 2))
    dep_charge = fields.Float(string="Charge for Period (TZS)", digits=(16, 2))
    dep_disposals = fields.Float(string="Dep. on Disposals (TZS)", digits=(16, 2))
    acc_dep_closing = fields.Float(string="Acc. Dep. C/F (TZS)", digits=(16, 2))

    # Net Book Value
    nbv_opening = fields.Float(
        string="NBV Opening (TZS)",
        compute="_compute_nbv",
        digits=(16, 2),
    )
    nbv_closing = fields.Float(
        string="NBV Closing (TZS)",
        compute="_compute_nbv",
        digits=(16, 2),
    )

    # Depreciation rates
    ifrs_useful_life = fields.Char(string="IFRS Useful Life")
    ifrs_method = fields.Char(string="IFRS Method")
    tra_rate = fields.Float(string="TRA Rate (%)", digits=(5, 1))

    # Status
    asset_state = fields.Char(string="Status")
    salvage_value = fields.Float(string="Salvage Value (TZS)", digits=(16, 2))

    @api.depends("cost_opening", "acc_dep_opening", "cost_closing", "acc_dep_closing")
    def _compute_nbv(self):
        for line in self:
            line.nbv_opening = line.cost_opening - line.acc_dep_opening
            line.nbv_closing = line.cost_closing - line.acc_dep_closing


class TzAssetReportCategory(models.TransientModel):
    """Category subtotal row for the asset register report."""

    _name = "tz.asset.report.category"
    _description = "Asset Register Category Subtotal"

    wizard_id = fields.Many2one("tz.asset.report.wizard", ondelete="cascade")
    category_name = fields.Char(string="Category")

    # Cost subtotals
    cost_opening = fields.Float(digits=(16, 2))
    cost_additions = fields.Float(digits=(16, 2))
    cost_disposals = fields.Float(digits=(16, 2))
    cost_closing = fields.Float(digits=(16, 2))

    # Acc. dep subtotals
    acc_dep_opening = fields.Float(digits=(16, 2))
    dep_charge = fields.Float(digits=(16, 2))
    dep_disposals = fields.Float(digits=(16, 2))
    acc_dep_closing = fields.Float(digits=(16, 2))

    # NBV subtotals
    nbv_opening = fields.Float(digits=(16, 2))
    nbv_closing = fields.Float(digits=(16, 2))
