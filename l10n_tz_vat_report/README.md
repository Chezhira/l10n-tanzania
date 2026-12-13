# Tanzania VAT return working paper

This first release prepares a review workbook from a normalized export of Odoo
journal items. It runs outside Odoo and accepts a single selected company and
period in TZS. It uses posted company-currency balances and accounting dates.
It does not submit or populate the live IDRAS return.

## Prepare the journal-item CSV

Include the relevant sales and purchase base rows, posted tax rows, and review
items from the VAT accounts. Use one row per journal item and these headers:

```csv
Company,Currency,Date,State,Journal Entry,Line ID,Account,Role,Tax Codes,Balance
Demo,TZS,2026-06-03,posted,INV/2026/001,101,40000000,base,VAT18S,-100000
Demo,TZS,2026-06-03,posted,INV/2026/001,102,21110000,tax,VAT18S,-18000
```

Map Odoo’s applied taxes on base items and the tax that generated each tax item
to the repository’s tax codes. Write multiple codes separated by `|`. Use the
original journal item ID, ISO accounting dates and signed debit-minus-credit
balances without grouping separators. Set Role to `base` or `tax` from the
journal item. Leave a missing code blank for review. Do not duplicate lines to
assign several tax codes. Income withholding codes from the accounting add-on
are excluded.

```sh
python -m pip install XlsxWriter
python l10n_tz_vat_report/prepare_vat_return.py journals.csv vat-june.xlsx \
  --company Demo --start 2026-06-01 --end 2026-06-30
```

## Review the workbook

- **VAT Summary** separates standard sales, zero-rated exports, exempt sales,
  claimable-coded purchases, non-claimable purchases and zero-rated purchases.
  Refunds reduce the related category through the GL sign.
- **Journal Detail** traces each mapped value to the source entry and line.
- **Exceptions** lists unknown or missing codes, multiple VAT codes and
  unexpected tax postings. Review and resolve these before using the totals.
- **Tax GL Control** shows mapped and exception tax-role balances by account.
  Compare it with a separate full GL export for the period. The control covers
  only supplied tax-role lines and does not prove GL completeness.

Before filing, confirm tax timing, tax credit eligibility and the live IDRAS
return layout. Reconcile fiscal sales and supporting documents separately.
Imports, reverse charge, withholding VAT, advance VAT, carry-forwards and
filing adjustments require separate review. The working paper subtotal reflects
only coded output and claimable-coded input. See the [VAT Act](https://tanzlii.org/en/akn/tz/act/2014/5/eng@2026-07-01)
for the statutory calculation and applicable adjustments.
