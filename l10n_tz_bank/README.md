# CRDB statement converter for Odoo

This command-line tool converts a CRDB statement into a CSV for Odoo's built-in
bank transaction importer. It runs outside Odoo and supports a text-based CRDB
PDF layout and CSV statements with separate debit and credit columns.

## Convert a CRDB PDF

Requires Python 3.8 or later and Poppler's `pdftotext` on the system PATH.

```sh
python l10n_tz_bank/crdb_to_odoo.py statement.pdf odoo-bank.csv
```

The converter uses Posting Date, Details, Debit, Credit and Book Balance.
It verifies debit and credit totals against the PDF summary and checks every
running balance. It infers opening from the reported ending book balance and
reported movements. An independently known opening can be supplied with
`--opening` for comparison. Scanned statements and other PDF layouts require
separate support.

## Convert a CSV

Use one account and currency per input file. Supply the opening and closing
balances from the statement. The transaction table must have a header and
transaction rows only. Remove summary and footer rows if present.

```sh
python l10n_tz_bank/crdb_to_odoo.py statement.csv odoo-bank.csv \
  --opening 1000.00 --closing 1120.00 --reference "Reference"
```

The example column names and date format are illustrative. Use `--help` for
column mapping, date format, encoding and delimiter options. Use
`--newest-first` if the file starts with the latest transaction and
`--skip-lines` for a preamble before the headers.

The converter checks the running balance on every row, compares the last balance
with the statement closing balance, and flags identical rows within the file.
A validation error stops the export. Existing output files are protected from
overwrite.

## Import into Odoo

In the **Accounting Dashboard**, open **Import File** on the corresponding bank
journal. Map the three output columns to the transaction date, label and amount.
Review Odoo's import preview and use **Test** if available before importing.
Cross-file duplicate detection is outside this converter, so confirm that the
statement period has not already been imported.

## Validation status

The text-based CRDB PDF layout was verified against one supplied statement.
CSV input was validated with synthetic data. This is a standalone converter,
with no custom Odoo installation required.
