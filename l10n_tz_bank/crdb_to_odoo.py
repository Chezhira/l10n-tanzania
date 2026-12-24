"""Validate a CRDB statement and generate an Odoo bank import CSV."""

import argparse
import csv
import re
import subprocess
from datetime import datetime
from decimal import Decimal
from pathlib import Path


MONEY = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", re.ASCII)
ZERO = Decimal("0")


def parse_amount(value, *, optional=False):
    value = value.strip()
    if optional and not value:
        return ZERO
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    if not MONEY.fullmatch(value):
        raise ValueError(f"invalid amount {value!r}")
    return Decimal(value.replace(",", ""))


def read_transactions(source, args):
    for _ in range(args.skip_lines):
        next(source, None)
    reader = csv.DictReader(source, delimiter=args.delimiter, strict=True)
    columns = (args.date, args.description, args.debit, args.credit, args.balance)
    if args.reference:
        columns += (args.reference,)
    if len(set(columns)) != len(columns):
        raise ValueError("map each field to a different source column")
    if not reader.fieldnames:
        raise ValueError("no header row found")
    reader.fieldnames = [column.strip() for column in reader.fieldnames]
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("duplicate source column headers")
    missing = set(columns) - set(reader.fieldnames)
    if missing:
        raise ValueError("missing columns: " + ", ".join(sorted(missing)))

    transactions = []
    seen = {}
    for row in reader:
        line = args.skip_lines + reader.line_num
        try:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("row does not match the number of headers")
            date = datetime.strptime(row[args.date].strip(), args.date_format).date()
            debit = parse_amount(row[args.debit], optional=True)
            credit = parse_amount(row[args.credit], optional=True)
            if debit < 0 or credit < 0 or bool(debit) == bool(credit):
                raise ValueError("expected exactly one positive debit or credit")
            amount = credit - debit
            balance = parse_amount(row[args.balance])
            label = row[args.description].strip()
            reference = row[args.reference].strip() if args.reference else ""
            if not label and not reference:
                raise ValueError("missing description and reference")
            key = (date, amount, balance, label, reference)
            if key in seen:
                raise ValueError(f"duplicate transaction also on line {seen[key]}")
            seen[key] = line
            if reference:
                label = f"{label} | {reference}" if label else reference
            transactions.append((line, date, label, amount, balance))
        except ValueError as error:
            raise ValueError(f"line {line}: {error}") from error
    if not transactions:
        raise ValueError("no transactions found")
    if args.newest_first:
        transactions.reverse()
    return transactions


def validate_balances(transactions, opening, closing):
    running = opening
    previous_date = None
    for line, date, _, amount, balance in transactions:
        if previous_date and date < previous_date:
            raise ValueError(f"line {line}: transaction dates are out of order")
        running += amount
        if running != balance:
            raise ValueError(f"line {line}: expected running balance {running}, found {balance}")
        previous_date = date
    if running != closing:
        raise ValueError(f"expected closing balance {closing}, calculated {running}")



PDF_DATE = re.compile(r"^\s*(\d{2}\.\d{2}\.\d{4})\s+")
PDF_VALUE_DATE = re.compile(r"\s{2,}\d{2}\.\d{2}\.\d{4}(?:\s|$)")
PDF_TIME = re.compile(r"^\s*\d{2}:\d{2}:\d{2}\s+")
PDF_AMOUNT = r"(?:[+-]?[\d,]+\.\d{2}|\([\d,]+\.\d{2}\))"
PDF_AMOUNTS = re.compile(
    rf"\s{{2,}}({PDF_AMOUNT})\s{{2,}}({PDF_AMOUNT})\s{{2,}}({PDF_AMOUNT})\s*$"
)


def read_pdf_statement(source):
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", str(source.resolve()), "-"],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
    except FileNotFoundError as error:
        raise ValueError("PDF input requires Poppler pdftotext") from error
    except subprocess.CalledProcessError as error:
        raise ValueError("could not extract text from the PDF") from error

    statement = result.stdout

    summary_rows = set()

    def summary_value(label):
        matches = list(re.finditer(
            rf"(?m)^\s*(?:{label})\s*:\s*({PDF_AMOUNT})\s+([A-Z]{{3}})\s*$",
            statement,
        ))
        if len(matches) != 1:
            raise ValueError(f"expected exactly one CRDB summary field matching {label}")
        summary_rows.add(matches[0].group().strip())
        amount, currency = matches[0].groups()
        return parse_amount(amount), currency

    credit, credit_currency = summary_value("Total Value for Credit")
    debit, debit_currency = summary_value("Total Value for Debit")
    closing, currency = summary_value(r"Summary of Book Balance as at \d{2}/\d{2}/\d{4}")
    if currency != credit_currency or currency != debit_currency:
        raise ValueError("CRDB summary contains different currencies")
    if credit < 0 or debit < 0:
        raise ValueError("CRDB debit and credit totals must be non-negative")

    blocks = []
    header_seen = False
    for line_number, line in enumerate(statement.splitlines(), 1):
        if all(label in line for label in ("Posting Date", "Details", "Value Date", "Book Balance")):
            header_seen = True
            continue
        # A trailing summary is not a continuation of the final transaction.
        if not header_seen or line.strip() in summary_rows:
            continue
        match = PDF_DATE.match(line)
        if match:
            blocks.append((line_number, match[1], [line[match.end():].rjust(len(line))]))
        elif blocks and line.strip():
            blocks[-1][2].append(line)
    if not blocks:
        raise ValueError("no CRDB PDF transaction rows found")

    transactions = []
    parsed_credit = ZERO
    parsed_debit = ZERO
    for line_number, raw_date, block in blocks:
        matches = [match for line in block if (match := PDF_AMOUNTS.search(line))]
        if len(matches) != 1:
            raise ValueError(f"PDF line {line_number}: expected one debit, credit and balance")
        debit_amount, credit_amount, balance = map(parse_amount, matches[0].groups())
        if debit_amount < 0 or credit_amount < 0 or bool(debit_amount) == bool(credit_amount):
            raise ValueError(f"PDF line {line_number}: expected exactly one positive debit or credit")

        description = []
        for line in block:
            line = PDF_TIME.sub("", line)
            line = PDF_AMOUNTS.sub("", line)
            line = PDF_VALUE_DATE.split(line, maxsplit=1)[0]
            line = re.split(r"\s{2,}\d{2}:\d{2}:\d{2}\s*$", line, maxsplit=1)[0]
            if line.strip():
                description.append(" ".join(line.split()))
        if not description:
            raise ValueError(f"PDF line {line_number}: missing transaction details")
        date = datetime.strptime(raw_date, "%d.%m.%Y").date()
        transactions.append((line_number, date, " ".join(description), credit_amount - debit_amount, balance))
        parsed_credit += credit_amount
        parsed_debit += debit_amount

    if parsed_credit != credit or parsed_debit != debit:
        raise ValueError("PDF transaction debit or credit totals do not match the statement summary")
    return transactions, closing - credit + debit, closing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--opening", help="Opening balance shown on the statement")
    parser.add_argument("--closing", help="Closing balance shown on the statement")
    parser.add_argument("--date", default="Date", help="Transaction date column")
    parser.add_argument("--description", default="Description", help="Description column")
    parser.add_argument("--debit", default="Debit", help="Debit column")
    parser.add_argument("--credit", default="Credit", help="Credit column")
    parser.add_argument("--balance", default="Balance", help="Running balance column")
    parser.add_argument("--reference", help="Optional transaction reference column")
    parser.add_argument("--date-format", default="%d/%m/%Y")
    parser.add_argument("--delimiter", choices=(",", ";", "\t"), default=",")
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--skip-lines", type=int, default=0, help="Preamble lines before the header")
    parser.add_argument("--newest-first", action="store_true")
    args = parser.parse_args()
    if args.skip_lines < 0:
        parser.error("--skip-lines must be non-negative")

    try:
        if args.source.suffix.lower() == ".pdf":
            transactions, opening, closing = read_pdf_statement(args.source)
            if args.opening is not None and parse_amount(args.opening) != opening:
                raise ValueError("supplied opening balance does not match PDF")
            if args.closing is not None and parse_amount(args.closing) != closing:
                raise ValueError("supplied closing balance does not match PDF")
            if args.newest_first:
                transactions.reverse()
        else:
            if args.opening is None or args.closing is None:
                raise ValueError("CSV input requires --opening and --closing")
            opening = parse_amount(args.opening)
            closing = parse_amount(args.closing)
            with args.source.open(encoding=args.encoding, newline="") as source:
                transactions = read_transactions(source, args)
        validate_balances(transactions, opening, closing)
        with args.output.open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("Date", "Label", "Amount"))
            writer.writerows(
                (date.isoformat(), label, format(amount, "f"))
                for _, date, label, amount, _ in transactions
            )
    except (ValueError, csv.Error, LookupError, OSError) as error:
        parser.exit(1, f"Import preparation failed: {error}\n")
    print(f"Validated {len(transactions)} transactions. Opening {opening}; closing {closing}.")
    print(f"Odoo import CSV: {args.output}")


if __name__ == "__main__":
    main()
