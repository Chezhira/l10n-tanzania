# Tanzania monthly VAT working paper

Prepare a TZS review workbook outside Odoo. The first tab follows the numeric
sections of the IDRAS **Normal Businesses** monthly return, parts 2–4.
It does not populate a portal, sign a declaration or submit a return. The
short keys below are local to this tool. The taxpayer profile and declaration
stay outside the calculation.

## Quick start

Save this synthetic example as `journals.csv`.

```csv
Company,Currency,Date,State,Journal Entry,Line ID,Account,Role,Tax Codes,Balance,Return Line
Demo,TZS,2026-06-03,posted,INV/001,101,40000000,base,VAT18S,-100000,S1
Demo,TZS,2026-06-03,posted,INV/001,102,21110000,tax,VAT18S,-18000,S1
```

```sh
python -m pip install XlsxWriter
python l10n_tz_vat_report/prepare_vat_return.py journals.csv vat-june.xlsx \
  --company Demo --start 2026-06-01 --end 2026-06-30
python -m unittest discover -s l10n_tz_vat_report -v
```

Use a fresh output path. Keep real CSVs, workbooks and receipts outside Git.
For a return select one calendar month. Other periods are useful only for
internal GL review. Both optional schedules require a complete month.

## Journal mapping

Supply the full set of relevant base, tax and VAT control entries. Use
posted company-currency debit minus credit, ISO accounting dates, a unique
journal item ID and a unique journal entry reference per move. Credit notes
retain their original signs. Derive base codes from the applied taxes and
tax codes from the individual tax posting. Separate codes with `|`. Income
withholding is excluded. Report withheld VAT separately using I9 or I10.

| Normalized code | Return Line | Evidence to check |
| --- | --- | --- |
| VAT18S | S1 local EFD or S2 local non-EFD | Fiscal receipt and sales register |
| SPECIAL_S | S3 special-rate local sales | Rate and transaction support |
| RELIEF_S | S4 special relief sales | Relief documentation |
| VAT0E | S5 zero-rated sales | Export or other applicable evidence |
| VATEX | S6 exempt sales | Exemption support |
| VAT18P | P1 local or P2 import | Invoice or customs documentation |
| EXEMPT_P | P3 local or P4 import | Purchase and exemption evidence |
| VAT18PN | P5 local or P6 import | Base only, no VAT credit |
| VAT0P | Review | No distinct zero-rated purchase line on this layout |

SPECIAL_S, RELIEF_S and EXEMPT_P are extra normalization labels. They do
not install Odoo taxes. Select them only after checking supporting records.
A single possible key is inferred. For split categories provide the same key
on the base and corresponding tax rows. The tool cannot allocate one shared
tax line across several categories. Investigate those entries separately.

Older exports without the Return Line column still populate VAT Summary.
Missing or contradictory classifications hold the corresponding entry and
code out of the return. Standard and special-rate lines need both base and
tax roles. When there are unresolved lines or no mapped VAT lines, the workbook marks
the return incomplete, leaves final tax and differences blank and retains
any filed figures for reference. With partially classified data the category
totals cover only mapped items. An export containing only income withholding
cannot establish a nil VAT return. Correct source classifications in Return
Review and Exceptions, then regenerate.

## Adjustments and earlier credit

Optionally append `--adjustments adjustments.csv`. Supply one aggregated row
per relevant key and retain a separate schedule supporting each reference.

```csv
Company,Start,End,Line,Base,VAT,Evidence
Demo,2026-06-01,2026-06-30,O6,,100,Correction register 01
Demo,2026-06-01,2026-06-30,I1,-1000,-180,Eligibility review 02
Demo,2026-06-01,2026-06-30,I9,,300,Goods certificate register
Demo,2026-06-01,2026-06-30,C4,,1500,Previous return
```

- O1–O9 cover the nine output adjustments. I1–I11 cover the eleven input
  adjustments. See [the line definitions](idras.py) for their full labels.
- Supply the **signed effect** on output or input tax, independently for each
  side. For example, a reduction of input must be negative. Only I1 takes
  both a signed base and VAT. Avoid double counting amounts already split
  out to P5 or P6. No automatic pairing of imported services or deferred VAT.
- C4 is a positive prior credit or zero. C3 is output less input. C5 deducts
  C4 from C3. Negative C5 indicates a credit for review.
- Missing manual entries assume zero and are identified on the return.
  Confirm those assumptions and eligibility. The displayed final purchase
  base is provisionally PT plus the signed I1 base. Verify against IDRAS.
  The reference layout did not establish how a nonzero adjustment is entered
  in the live portal. This base does not drive the VAT calculation.

## Compare a filed return

Append `--filed filed.csv` to compare a submitted return to journal-derived
values. Use headers `Company,Start,End,Line,Description,Base,VAT`.
Description is optional. Include each of the 43 keys in IDRAS Return once,
including subtotals and C1–C5. Enter zero where the form reports zero and
leave inapplicable cells empty. Use decimal points without grouping separators.
The company and period must match the journal selection exactly.

Filed values never populate journal amounts, adjustments or opening credit.
Differences are calculated minus filed at source precision. Inspect rounding
separately. A blank comparison without a filed schedule is untested.

## Review controls

- IDRAS Return shows supplies, purchases, adjustments and tax computation.
  Trace individual keys to Journal Detail. Review source evidence for every
  adjustment. Regenerate after correcting the source CSVs.
- VAT Summary retains the GL view by tax code, including Return Review rows.
  Exceptions lists unknown, missing or multiple codes and unexpected postings.
- Tax GL Control groups supplied tax-role balances by account, including
  exception balances. Check against a separate full GL, fiscal receipts,
  customs documents and withholding certificates. Confirm tax timing and
  eligibility. Agreement to a submitted return alone cannot prove completeness.
