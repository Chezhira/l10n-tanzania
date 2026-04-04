{
    "name": "Tanzania - Accounting",
    "version": "18.0.1.0.0",
    "category": "Accounting/Localizations/Account Charts",
    "author": "Zahidah Murira",
    "website": "https://github.com/Chezhira/l10n-tanzania",
    "license": "LGPL-3",
    "description": """
Tanzania Accounting Localization
=================================
This module provides the Tanzania accounting localization including:
- Chart of Accounts aligned with TRA requirements
- VAT taxes (18%, 0%, exempt)
- Withholding tax types (WHT)
- Fiscal positions
- Currency: Tanzanian Shilling (TZS)

Statutory compliance covered:
- Tanzania Revenue Authority (TRA) VAT
- Electronic Fiscal Device Management System (EFDMS/VFD) ready
- Withholding Tax on services, rent, dividends, interest
""",
    "depends": [
        "account",
    ],
    "data": [
        # Chart of Accounts
        "data/template/account.group-tz.csv",
        "data/template/account.account-tz.csv",
        # Taxes
        "data/template/account.tax.group-tz.csv",
        "data/template/account.tax-tz.xml",
        # Fiscal positions
        "data/template/account.fiscal.position-tz.xml",
        # Chart template loader (must be last)
        "data/template/res.company-tz.xml",
    ],
    "demo": [
        "demo/demo_company.xml",
    ],
    "post_init_hook": "_preserve_tag_on_taxes",
    "auto_install": False,
    "installable": True,
}
