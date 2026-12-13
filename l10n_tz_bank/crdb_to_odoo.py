"""Validate a CRDB debit/credit CSV and generate an Odoo bank import CSV."""

import argparse
import csv
import re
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--opening", required=True, help="Opening balance shown on the statement")
    parser.add_argument("--closing", required=True, help="Closing balance shown on the statement")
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
