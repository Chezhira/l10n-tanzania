# l10n_tz_account_asset_report — Tanzania Fixed Asset Register for Odoo 18 & 19

[![License: LGPL-3](https://img.shields.io/badge/License-LGPL_3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0)
[![Odoo 18](https://img.shields.io/badge/Odoo-18.0-purple.svg)](https://www.odoo.com)
[![Odoo 19](https://img.shields.io/badge/Odoo-19.0-purple.svg)](https://www.odoo.com)

**Author:** Zahidah Murira
**GitHub:** https://github.com/Chezhira
**Part of:** Tanzania Odoo Localization suite

---

## Overview

Produces a full fixed asset register in the format required for Tanzanian statutory
accounts and TRA audit purposes. Accessible from **Accounting → Reporting → Fixed Asset Register (TZ)**.

---

## Report Structure

For each asset category the report shows:

| Section | Opening B/F | Movement | Closing C/F |
|---------|-------------|----------|-------------|
| **Cost** | Cost b/f | Additions / Disposals | Cost c/f |
| **Accumulated Depreciation** | Acc. dep b/f | Charge / On disposals | Acc. dep c/f |
| **Net Book Value** | NBV opening | | **NBV closing** |

Category subtotals and a grand total are shown at the end.

---

## TRA Depreciation Rates

The report shows both IFRS useful life and TRA allowable rates side by side,
supporting audit transparency and deferred tax calculations.

| Asset Class | TRA Rate | Basis |
|-------------|----------|-------|
| Buildings (Permanent) | 5% | Straight Line — Class 1 |
| Buildings (Temporary) | 10% | Straight Line — Class 1 |
| Leasehold Improvements | 20% | Declining Balance — Class 2 |
| Plant & Machinery | 20% | Declining Balance — Class 2 |
| Motor Vehicles | 25% | Declining Balance — Class 3 |
| Office Equipment & Furniture | 12.5% | Declining Balance — Class 2 |
| Computer Equipment | 33.3% | Declining Balance — Class 3 |
| Generator & Power Equipment | 20% | Declining Balance — Class 2 |
| Cages & Aquaculture Infrastructure | 20% | Declining Balance — Class 2 |
| Processing Equipment | 20% | Declining Balance — Class 2 |
| Software / Intangibles | 20% | Straight Line — Class 4 |
| Capital Work in Progress | 0% | Not depreciated |

> Rates per Income Tax Act 2004 as amended. Verify annually against Finance Act.

---

## Report Parameters

| Parameter | Description |
|-----------|-------------|
| Company | Single company or group entity |
| Period Start | Opening B/F date (usually year start) |
| As At Date | Closing C/F date (usually year end or month end) |
| Asset Status | All / Active / Fully Depreciated / Draft |
| Categories | Filter to specific asset classes |
| Show TRA Rates | Toggle TRA rate column on/off |
| Include Fully Depreciated | Show/hide zero-NBV assets |

---

## How to Use

1. Go to **Accounting → Reporting → Fixed Asset Register (TZ)**
2. Set the period (e.g. 01 Jan 2025 to 31 Dec 2025)
3. Select company
4. Click **Generate PDF Report** or **Export Excel**

The report produces a landscape PDF with asset detail by category,
subtotals per class, and a grand total summary. The Excel workbook contains an **Asset Detail**
worksheet and a **Category Totals** worksheet with the same filters and totals as the PDF.

---

## Group Excel Export

Select **Companies to Consolidate** and a **Consolidation Currency**, then click
**Export Group Excel**. Enable the companies in the Odoo company switcher first.
The selected report filters apply to each company. Selecting asset accounts
limits company detail to those selected accounts.

**Group Summary** shows the group total in the selected currency. Expand the
Excel row outline to see each company's converted totals and FX rate.
**Company Asset Detail** shows the supporting assets in their local currencies.

The export translates every movement and balance column using the period-end
Odoo FX rate for the source company. This keeps the roll-forward on one
translation basis and does not calculate a currency translation adjustment.
Each company total is rounded to the consolidation currency before aggregation.
The export requires a rate on or before the period end for cross-currency companies.

## Asset Categories Covered

Aligned to `l10n_tz` chart of accounts asset accounts (14xxxxxx series):

- Land & Buildings (14010001)
- Leasehold Improvements (14020001)
- Plant & Machinery (14030001)
- Motor Vehicles (14040001)
- Office Equipment & Furniture (14050001)
- Computer Equipment (14060001)
- Generator & Power Equipment (14070001)
- Cages & Aquaculture Infrastructure (14080001)
- Processing Equipment (14090001)
- Capital Work in Progress (17010001)

---

## Dependencies

- `account` — core accounting
- `account_asset` — Odoo asset management
- `l10n_tz` — Tanzania chart of accounts (recommended, not required)

---

## Roadmap

| Feature | Status |
|---------|--------|
| PDF asset register | ✅ Complete |
| TRA rate lookup | ✅ Complete |
| Category subtotals | ✅ Complete |
| Grand total | ✅ Complete |
| Excel export | ✅ Available |
| Multi-company consolidated view | ✅ Available in Excel |
| CWIP movement schedule | 📋 Planned |
| Disposal gain/loss schedule | 📋 Planned |

---

## License

LGPL-3.0
