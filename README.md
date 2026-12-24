# Tanzania Odoo Localization Suite

[![License: LGPL-3](https://img.shields.io/badge/License-LGPL_3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0)
[![Odoo 18](https://img.shields.io/badge/Odoo-18.0-purple.svg)](https://www.odoo.com)

**Author:** Zahidah Murira
**GitHub:** https://github.com/Chezhira
**Contact:** ziddmurira@gmail.com

An open-source Odoo accounting localization for Tanzania, with a chart of accounts covering agri-processing, aquaculture, intercompany transactions and mobile money, plus a companion fixed asset register.

---

## Financial verification

The [asset workbooks](l10n_tz_asset_report/README.md), [CRDB converter](l10n_tz_bank/README.md) and [IDRAS VAT working paper](l10n_tz_vat_report/README.md) are **ready for testing**. The last two run outside Odoo. No bank posting or statutory submission is automated.

[GitHub Actions](https://github.com/Chezhira/l10n-tanzania/actions/workflows/financial-controls.yml) runs synthetic checks on pull requests and updates to main. The asset tests use a stand-in for the Odoo database. To repeat the checks locally, install Poppler for `pdftotext`, then run these commands from the repository root in a Python virtual environment.

```sh
python -m pip install XlsxWriter==3.2.5 openpyxl==3.1.5 reportlab==4.4.4
python -m unittest discover -v -s l10n_tz_vat_report
python -m unittest discover -v -s checks
```

### Evidence to collect in a test environment

| Area | Check before operational use |
|---|---|
| Odoo 18 Enterprise | Install or upgrade the add-ons. Open both export actions and compare detail, category totals and PDF to the asset ledger. Include reversals, pre-period disposals and an empty period. |
| Group assets | Use two enabled companies in different currencies. Verify the period-end rates, rounded company totals and native detail. Check that missing rates block conversion and that disabled companies remain inaccessible. The workbook applies one closing rate to all movements and omits currency translation adjustments. |
| CRDB | Compare descriptions, transaction count and debit and credit totals to the statement. Reconcile opening plus net movement to closing. Check the Odoo import preview and verify that the statement has not already been imported. |
| VAT | Match a current return to journal items for the same period, including purchases, imports, adjustments and prior credit. Resolve unmapped entries and investigate differences before relying on the workbook. |

Retain the tested revision, period, source totals, differences and reviewer sign-off privately. Keep live bank, payroll and tax data out of this repository.

## Compatibility and installation

| Module | Version in the `main` manifest | Required Odoo modules |
|--------|----------------------------------|-----------------------|
| `l10n_tz` | 18.0.1.0.0 | `account` |
| `l10n_tz_asset_report` | 18.0.1.2.0 | `account`, `account_asset` (Enterprise asset management), `l10n_tz` |

The manifests target Odoo 18. Compatibility with Odoo 19 and 20 has yet to be verified for these modules.

1. On self-hosted Odoo, clone this repository and add its root to `addons_path`. Restart Odoo. On Odoo.sh, add the repository to a project branch or include it as a Git submodule.
2. In developer mode, go to **Apps → Update Apps List**.
3. Install **Tanzania - Accounting**. For asset reporting, install **Tanzania - Fixed Asset Register Report** on a database with `account_asset` available.
4. Review the company configuration in a test database before deploying. Generate the asset register from **Accounting → Reporting → Fixed Asset Register (TZ)**.

Odoo.sh and self-hosted Odoo support custom modules. Odoo Online does not. [Odoo hosting documentation](https://www.odoo.com/documentation/18.0/administration/odoo_sh/getting_started/create.html)

## Modules

### [`l10n_tz`](l10n_tz/) — Tanzania Accounting Localization

Accounting templates for Tanzanian companies, including a chart of accounts, VAT and withholding tax configurations, and fiscal positions.

| What's included | Detail |
|----------------|--------|
| Chart of Accounts | ~120 accounts, 8-digit codes, industry-specific (aquaculture, agri-processing, multi-entity, M-Pesa) |
| VAT | 18% standard, zero-rated exports, exempt, claimable/non-claimable input |
| Withholding Tax | 5% services, 10% rent/dividends/interest, 15% non-resident |
| Fiscal Positions | Domestic VAT-registered, non-VAT, export, non-resident, NGO/government |
| Currency | Tanzanian Shilling (TZS) |

→ [Full documentation](l10n_tz/README.md)

---

### [`l10n_tz_asset_report`](l10n_tz_asset_report/) — Fixed Asset Register Report

Tanzania-specific fixed asset register accessible from **Accounting → Reporting → Fixed Asset Register (TZ)**.

| What's included | Detail |
|----------------|--------|
| Cost schedule | Opening B/F, additions, disposals, closing C/F per asset |
| Depreciation schedule | Opening B/F, charge for period, on disposals, closing C/F |
| NBV | Opening and closing per asset and category |
| TRA rates | Allowable rates per ITA 2004 shown alongside IFRS useful life |
| Category subtotals | Per asset class with grand total |
| PDF output | Landscape register for review |

→ [Full documentation](l10n_tz_asset_report/README.md)

---

### [`l10n_tz_hr_payroll`](https://github.com/Chezhira/l10n-tanzania-payroll) — Tanzania Payroll Localization

*(Separate repository)*

| What's included | Detail |
|----------------|--------|
| PAYE | Progressive 5-band scale per ITA 2004 |
| NSSF | Employee 10% + Employer 10% = 20% total |
| SDL | Employer levy. See the statutory reference below and check the installed payroll rule before use. |
| WCF | Industry-specific rate per contract |
| HESLB | Conditional deduction for an active student loan |
| Loans & Advances | hr.loan model with instalment recovery and auto-close |
| LWOP | Automatic basic salary proration for unpaid leave |
| Termination pay | Notice, leave encashment, severance (ELRA 2004 s.42) |

→ [l10n-tanzania-payroll repository](https://github.com/Chezhira/l10n-tanzania-payroll)

---

## Statutory Reference

The statutory rate for Skills and Development Levy (SDL) is 3.5% of gross monthly emoluments for employers within scope. See [section 14 of the Vocational Education and Training Act, Cap. 82](https://repository.mof.go.tz/server/api/core/bitstreams/c6b348c9-ef60-4a26-b685-d4f874e2f13f/content#page=12). Review the installed payroll rules and current statutory requirements before processing payroll.

---

## Roadmap

| Module | Feature | Status |
|--------|---------|--------|
| l10n_tz | Chart of Accounts, VAT, WHT, Fiscal Positions | ✅ Complete |
| l10n_tz_asset_report | PDF Asset Register with TRA rates | ✅ Complete |
| l10n_tz_hr_payroll | PAYE, NSSF, SDL, WCF, HESLB, Loans | Available in the separate payroll repository |
| l10n_tz | EFDMS/VFD integration | 📋 Planned |
| l10n_tz_vat_report | IDRAS VAT working paper | Ready for testing |
| l10n_tz_asset_report | Excel export | Ready for testing |
| l10n_tz_asset_report | Multi-company consolidated view | Excel ready for testing |
| l10n_tz_hr_payroll | PAYE P9 annual report | 📋 Planned |
| l10n_tz_hr_payroll | Monthly NSSF and SDL, annual PAYE | [Review workbooks ready for testing](https://github.com/Chezhira/l10n-tanzania-payroll/tree/main/reporting) |
| l10n_tz_bank | CRDB PDF and CSV converter | Ready for testing |
| l10n_tz_bank | NMB and NBC importers | 📋 Planned |

---

## Contributing

Contributions welcome from Tanzanian accountants, Odoo partners, and developers.

1. Fork the repository
2. Create a feature branch
3. Submit a pull request referencing the relevant TRA publication or legislation

---

## Legal Disclaimer

Statutory rates change with each Finance Act. Always verify current rates with TRA, NSSF, WCF, and HESLB before relying on this module for compliance.

---

## License

LGPL-3.0
