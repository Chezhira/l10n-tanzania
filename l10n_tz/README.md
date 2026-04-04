# l10n_tz — Tanzania Accounting Localization for Odoo 18

[![License: LGPL-3](https://img.shields.io/badge/License-LGPL_3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0)
[![Odoo Version](https://img.shields.io/badge/Odoo-18.0-purple.svg)](https://www.odoo.com)

**Author:** Zahidah Murira  
**GitHub:** https://github.com/Chezhira  
**Contact:** ziddmurira@gmail.com  

---

## Overview

This module provides the official Tanzania fiscal localization for Odoo 18, covering the
requirements of the **Tanzania Revenue Authority (TRA)** and Tanzanian statutory bodies.

It is the first open-source Tanzania localization module for Odoo 18 and is designed for
Tanzanian businesses across industries including manufacturing, agri-processing, aquaculture,
honey production, and general trading.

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
| TRA - SDL | 21240001 | SDL Payable (4.5%) | 7th of following month |
| HESLB | 21250001 | HESLB Payable | Per payroll cycle |

### Fiscal Positions
- **Tanzania - VAT Registered (Domestic)** — auto-applies for VAT-registered local parties
- **Tanzania - Non-VAT Registered** — manual, for unregistered buyers/sellers
- **Export (Zero-Rated)** — remaps 18% to 0% for export sales
- **Non-Resident Service Provider** — remaps 5% WHT to 15% for non-residents
- **VAT Exempt (Government / NGO)** — remaps 18% to exempt for qualifying entities

---

## Companion Module: `l10n_tz_hr_payroll`

A separate payroll localization module (`l10n_tz_hr_payroll`) covering:
- PAYE tax bands (TRA 5-bracket scale)
- NSSF salary rule (employee 10% + employer 10%)
- WCF salary rule
- SDL salary rule (4.5% of gross, employer only)
- HESLB deduction
- Statutory payslip report format

**Status:** In development — contributions welcome.

---

## Installation

### Option A: Standalone (Developer Mode)
1. Copy the `l10n_tz` folder into your Odoo addons path
2. Update the module list: Settings → Technical → Update Module List
3. Install: search for "Tanzania" in Apps and install

### Option B: Via Git
```bash
cd /path/to/your/odoo/addons
git clone https://github.com/Chezhira/l10n-tanzania.git
# Then restart Odoo and update module list
```

### Odoo.sh / Odoo Cloud
Add this repository as an external dependency in your `.odoo-deps` or via the Odoo.sh
repository configuration.

---

## Configuration After Installation

### Step 1: Set Company Country
Ensure your company's country is set to **Tanzania**. This triggers automatic
installation of this localization when the Accounting module is installed.

### Step 2: Configure Your Banks
Rename/configure the generic bank accounts (CRDB, NBC, NMB) to match your actual
bank accounts. Add additional accounts as needed.

### Step 3: VAT Registration
If your company is VAT-registered with TRA:
- Go to Accounting → Configuration → Settings
- Enter your TRA VAT Registration Number
- Configure your EFD/VFD device settings (EFDMS integration — see roadmap)

### Step 4: Withholding Tax Setup
For each supplier subject to WHT:
- Open the supplier contact record
- Set the appropriate fiscal position (e.g., "Non-Resident Service Provider")
- WHT will apply automatically on purchase invoices

### Step 5: Payroll (Manual until l10n_tz_hr_payroll is released)
Configure salary rules manually using the statutory payable accounts provided:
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
| Payroll localization (l10n_tz_hr_payroll) | 🔄 In development |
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
