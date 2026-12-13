{
    "name": "Tanzania - Fixed Asset Register Report",
    "version": "18.0.1.1.0",
    "category": "Accounting/Localizations/Reporting",
    "author": "Zahidah Murira",
    "website": "https://github.com/Chezhira/l10n-tanzania",
    "license": "LGPL-3",
    "description": """
Tanzania Fixed Asset Register Report
======================================
Produces a full fixed asset register in the format required for
Tanzanian statutory accounts and TRA audit purposes.

Report covers:
- Asset schedule by category (PPE class)
- Opening cost, additions, disposals, closing cost
- Opening accumulated depreciation, charge for period, disposals, closing acc. dep.
- Net Book Value (NBV) opening and closing
- TRA depreciation rates per asset class
- IFRS useful life vs TRA rate comparison column
- Multi-company / multi-entity support
- Export to PDF and Excel
- As-at-date reporting (run for any period end)

Asset classes covered (aligned to l10n_tz chart of accounts):
- Land & Buildings
- Leasehold Improvements
- Plant & Machinery
- Motor Vehicles
- Office Equipment & Furniture
- Computer Equipment
- Generator & Power Equipment
- Cages & Aquaculture Infrastructure
- Processing Equipment
- Capital Work in Progress (CWIP)
""",
    "depends": [
        "account",
        "account_asset",
        "l10n_tz",
    ],
    "external_dependencies": {"python": ["xlsxwriter"]},
    "data": [
        "security/ir.model.access.csv",
        "wizard/asset_report_wizard_views.xml",
        "report/asset_register_report.xml",
        "report/asset_register_template.xml",
        "views/menu.xml",
    ],
    "auto_install": False,
    "installable": True,
}
