{
    "name": "Tanzania - Payroll",
    "version": "19.0.1.1.0",
    "category": "Payroll/Localizations",
    "author": "Zahidah Murira",
    "website": "https://github.com/Chezhira/l10n-tanzania-payroll",
    "license": "LGPL-3",
    "description": """
Tanzania Payroll Localization
==============================
Statutory payroll compliance for Tanzania covering:

TRA:
- PAYE progressive 5-band scale (ITA 2004 as amended)
- SDL 4.5% employer levy
- Remittance: 7th of following month

NSSF:
- Employee 10% + Employer 10% = 20% total
- Remittance: 30th of following month

WCF:
- Industry-specific rate configured per contract
- Employer only

HESLB:
- Conditional — only where employee has active loan

Loans & Advances:
- Staff loan issuance and monthly recovery tracking
- Salary advance (mid-month or start-of-month)
- End-of-month deduction from payslip
- Loan balance tracking on contract
""",
    "depends": [
        "hr_payroll",
        "hr_payroll_account",
        "l10n_tz",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/hr.salary.rule.category.csv",
        "data/hr.payroll.structure.type.xml",
        "data/hr.payroll.structure.xml",
        "data/hr.salary.rule.xml",
        "views/hr_contract_views.xml",
        "views/hr_loan_views.xml",
        "views/hr_payslip_views.xml",
    ],
    "auto_install": False,
    "installable": True,
}
