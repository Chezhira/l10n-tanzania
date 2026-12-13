# l10n_tz — Tanzania Accounting Localization for Odoo 18

[![License: LGPL-3](https://img.shields.io/badge/License-LGPL_3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0)
[![Odoo Version](https://img.shields.io/badge/Odoo-18.0-purple.svg)](https://www.odoo.com)

**Author:** Zahidah Murira  
**GitHub:** https://github.com/Chezhira  
**Contact:** ziddmurira@gmail.com  

---

## Overview

This module provides accounting templates for Tanzanian businesses using Odoo 18, including manufacturing, agri-processing, aquaculture, honey production and general trading.

---

## What's Included

### Chart of Accounts
- ~120 accounts structured across Assets, Liabilities, Equity, Income, Expenses
- 8-digit account codes (customisable)
- Industry-specific accounts for:
  - **Aquaculture / fishing** (biological assets per IAS 41, cage infrastructure)
  - **Honey / agri-processing** (biological assets, processing equipment)
  - **Multi-entity / intercompany** (intercompany receivables/payables)
  - **Carbon credits** (grant income, WIP)
- Separate accumulated depreciation accounts per asset class
- Capital WIP account
- Foreign currency accounts (TZS + USD)
- M-Pesa / mobile money account

### VAT Configuration (VAT Act Cap 148 R.E 2019)
| Tax | Code | Description |
|-----|------|-------------|
| VAT 18% (Sales) | VAT18S | Standard-rated output tax |
| VAT 0% Export (Sales) | VAT0E | Zero-rated export sales |
| VAT Exempt (Sales) | VATEX | Exempt supplies |
| VAT 18% (Purchases - Claimable) | VAT18P | Input tax — to VAT Input account |
| VAT 18% (Purchases - Non-Claimable) | VAT18PN | Input tax — expensed to P&L |
| VAT 0% (Purchases) | VAT0P | Zero-rated purchases |

### Withholding Tax (Income Tax Act 2004 as amended)
| Tax | Code | Rate | Account |
|-----|------|------|---------|
| WHT - Resident Services | WHT5S | 5% | 21260001 |
| WHT - Rent (Resident) | WHT10R | 10% | 21260002 |
| WHT - Dividends (Resident) | WHT10D | 10% | 21260003 |
| WHT - Interest (Resident) | WHT10I | 10% | 21260004 |
| WHT - Non-Resident Services | WHT15NR | 15% | 21260005 |

> **Note:** WHT is configured as a negative purchase tax. When posting a supplier bill
> with WHT, the system will credit the WHT Payable account and reduce the net amount due
> to the supplier. Remit to TRA by the 7th of the following month.

### Statutory Payables Accounts
| Statutory Body | Account | Code | Due Date |
|---------------|---------|------|----------|
| TRA - PAYE | 21210001 | PAYE Payable | 7th of following month |
| NSSF | 21220001 | NSSF Payable (20% total) | 30th of following month |
| WCF | 21230001 | WCF Payable | Per WCF schedule |
| TRA - SDL | 21240001 | SDL Payable | 7th of following month |
| HESLB | 21250001 | HESLB Payable | Per payroll cycle |

### Fiscal Positions
- **Tanzania - VAT Registered (Domestic)** — auto-applies for VAT-registered local parties
- **Tanzania - Non-VAT Registered** — manual, for unregistered buyers/sellers
- **Export (Zero-Rated)** — remaps 18% to 0% for export sales
- **Non-Resident Service Provider** — remaps 5% WHT to 15% for non-residents
- **VAT Exempt (Government / NGO)** — remaps 18% to exempt for qualifying entities

---

## Companion Module: `l10n_tz_hr_payroll`

The companion [Tanzania Payroll module](https://github.com/Chezhira/l10n-tanzania-payroll) is available in a separate repository and requires `l10n_tz`. It includes PAYE, NSSF, SDL, WCF, HESLB and staff loan rules. Section 14 of the [Vocational Education and Training Act, Cap. 82](https://repository.mof.go.tz/server/api/core/bitstreams/c6b348c9-ef60-4a26-b685-d4f874e2f13f/content#page=12) sets SDL at 3.5% of gross monthly emoluments for employers within scope. Verify the installed payroll rules before use.

---

## Installation

See the [suite installation guide](../README.md#compatibility-and-installation) for self-hosted Odoo and Odoo.sh. This module requires `account`. Its manifest targets Odoo 18.

---

## Configuration After Installation

### Step 1: Set Company Country
Set the company's country to **Tanzania** and install the module from Apps. Verify the chart of accounts and taxes in the company before posting transactions.

### Step 2: Configure Your Banks
Rename/configure the generic bank accounts (CRDB, NBC, NMB) to match your actual
bank accounts. Add additional accounts as needed.

### Step 3: VAT Registration
If your company is VAT-registered with TRA:
- Go to Accounting → Configuration → Settings
- Enter your TRA VAT Registration Number
- EFDMS/VFD integration is planned.

### Step 4: Withholding Tax Setup
For each supplier subject to WHT:
- Open the supplier contact record
- Set the appropriate fiscal position (e.g., "Non-Resident Service Provider")
- WHT will apply automatically on purchase invoices

### Step 5: Payroll posting accounts
If you configure salary rules manually, use these statutory payable accounts:
- PAYE → account 21210001
- NSSF Employee → account 21220001
- NSSF Employer → accounts 21220001 (payable) + 52030001 (expense)
- SDL → accounts 21240001 (payable) + 52050001 (expense)
- HESLB → account 21250001

---

## Known Limitations / Roadmap

| Feature | Status |
|---------|--------|
| Chart of Accounts | ✅ Complete |
| VAT taxes | ✅ Complete |
| Withholding taxes | ✅ Complete |
| Fiscal positions | ✅ Complete |
| Payroll localization (l10n_tz_hr_payroll) | Available in a separate repository |
| EFDMS/VFD integration | 📋 Planned |
| TRA VAT return report | 📋 Planned |
| SDL/PAYE statutory reports | 📋 Planned |
| Odoo 17 backport | 📋 Planned |

---

## Contributing

Contributions are very welcome. If you are a Tanzanian accountant, Odoo partner,
or developer who wants to improve this module:

1. Fork the repository
2. Create a feature branch
3. Submit a pull request with a clear description of the change

Please ensure any changes to tax rates or accounts are referenced against the
relevant TRA publication or legislation.

---

## Legal Disclaimer

This module is provided as-is for reference and implementation purposes.
Tax rates and statutory contribution rates change periodically. Always verify
current rates with TRA, NSSF, WCF, and other relevant authorities before
relying on this module for statutory compliance.

---

## License

LGPL-3.0 — See [LICENSE](LICENSE) file for details.
