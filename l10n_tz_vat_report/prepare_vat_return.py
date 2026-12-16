"""Build a review-only Tanzania VAT working paper from normalized Odoo journal items."""

import argparse
import csv
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from xlsxwriter import Workbook

if __package__:
    from .idras import classify, read_schedule, write_return
else:
    from idras import classify, read_schedule, write_return


BUCKETS = {
    "VAT18S": ("Standard-rated sales", -1, "Output VAT"),
    "VAT0E": ("Zero-rated export sales", -1, None),
    "VATEX": ("Exempt sales", -1, None),
    "VAT18P": ("Purchases coded as claimable", 1, "Input VAT for review"),
    "VAT18PN": ("Purchases coded as non-claimable", 1, "Non-claimable VAT"),
    "SPECIAL_S": ("Special-rate local sales", -1, "Output VAT"),
    "RELIEF_S": ("Special relief sales", -1, "Output VAT for review"),
    "EXEMPT_P": ("Exempt purchases", 1, None),
    "VAT0P": ("Zero-rated purchases", 1, None),
}
INCOME_WHT = {"WHT5S", "WHT10R", "WHT10D", "WHT10I", "WHT15NR"}
COLUMNS = (
    "Company", "Currency", "Date", "State", "Journal Entry", "Line ID",
    "Account", "Role", "Tax Codes", "Balance",
)


def read_journal_items(path, company, start, end):
    detail, exceptions = [], []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        headers = reader.fieldnames or []
        missing = set(COLUMNS) - set(headers)
        if missing or len(headers) != len(set(headers)):
            raise ValueError("Expected unique headers including: " + ", ".join(COLUMNS))
        for raw in reader:
            if None in raw or any(value is None for value in raw.values()):
                raise ValueError(f"CSV line {reader.line_num}: wrong number of columns")
            row = {field: raw[field].strip() for field in COLUMNS}
            if row["Company"] != company or row["State"].lower() != "posted":
                continue
            try:
                accounting_date = date.fromisoformat(row["Date"])
                if not start <= accounting_date <= end:
                    continue
                balance = Decimal(row["Balance"])
                if not balance.is_finite():
                    raise ValueError("balance must be finite")
                if row["Currency"] != "TZS":
                    raise ValueError("expected company-currency balances in TZS")
                line_id = row["Line ID"]
                if not line_id or line_id in seen:
                    raise ValueError("missing or repeated journal item ID")
                if not row["Journal Entry"] or not row["Account"]:
                    raise ValueError("journal entry and account are required")
                seen.add(line_id)
            except (ValueError, InvalidOperation) as error:
                raise ValueError(f"CSV line {reader.line_num}: {error}") from error

            codes = {code.strip().upper() for code in row["Tax Codes"].split("|") if code.strip()}
            vat_codes = codes - INCOME_WHT
            trace = [accounting_date.isoformat(), row["Journal Entry"], line_id, row["Account"],
                     row["Role"].lower(), row["Tax Codes"], balance]
            if not vat_codes and codes:
                continue
            if len(vat_codes) != 1 or not vat_codes <= BUCKETS.keys():
                exceptions.append([*trace, "Review missing, unknown or multiple VAT codes"])
                continue
            code = next(iter(vat_codes))
            bucket, sign, tax_category = BUCKETS[code]
            role = row["Role"].lower()
            if role not in {"base", "tax"} or (role == "tax" and tax_category is None and balance):
                exceptions.append([*trace, "Review journal item role or unexpected tax posting"])
                continue
            if role == "tax" and len(codes) != 1:
                exceptions.append([*trace, "Identify the individual tax posted on this line"])
                continue
            key, reason = classify(code, raw.get("Return Line", "").strip().upper())
            detail.append([*trace, code, bucket, sign * balance if role == "base" else Decimal(0),
                           sign * balance if role == "tax" else Decimal(0), key, reason])
    if not seen:
        raise ValueError("No posted rows found for the selected company and period")
    # Do not report orphaned amounts when a base or VAT line lacks a
    # classification. Keep each affected entry/code together for review.
    groups = defaultdict(list)
    for row in detail:
        groups[row[1], row[7]].append(row)
    for (_, code), rows in groups.items():
        if any(not r[11] for r in rows):
            for r in rows:
                r[11] = ""
                r[12] = r[12] or "Incomplete mapping on another line of this entry and code"
            continue
        if code in {"VAT18S", "VAT18P", "SPECIAL_S"}:
            for key in {r[11] for r in rows}:
                subset = [r for r in rows if r[11] == key]
                if {r[4] for r in subset} != {"base", "tax"}:
                    for r in subset:
                        r[11] = ""
                        r[12] = f"{key} requires both base and tax for this journal entry"
    return detail, exceptions


def write_workbook(path, company, start, end, detail, exceptions, manual=None, filed=None):
    totals = defaultdict(lambda: [Decimal(0), Decimal(0)])
    controls = defaultdict(lambda: [Decimal(0), Decimal(0)])
    for row in detail:
        code, base, tax = row[7], row[9], row[10]
        totals[code][0] += base
        totals[code][1] += tax
        if row[4] == "tax":
            controls[row[3]][0] += row[6]
    for row in exceptions:
        if row[4] == "tax":
            controls[row[3]][1] += row[6]

    with path.open("xb") as destination:
        with Workbook(destination, {"strings_to_formulas": False, "strings_to_urls": False}) as book:
            write_return(book, company, start, end, detail, exceptions, manual or {}, filed or {})
            header = book.add_format({"bold": True, "bg_color": "#E3EBF4"})
            money = book.add_format({"num_format": "#,##0.00;(#,##0.00)"})
            sheet = book.add_worksheet("VAT Summary")
            sheet.write_row(0, 0, ["Company", company])
            sheet.write_row(1, 0, ["Period (accounting date)", f"{start} to {end}"])
            sheet.write_row(2, 0, ["Currency", "TZS"])
            sheet.write_row(3, 0, ["Status", "GL view includes items excluded from IDRAS Return. See Return Review."])
            sheet.write_row(4, 0, ["Exceptions", len(exceptions)])
            sheet.write_row(5, 0, ["Return review lines", sum(1 for r in detail if not r[11])])
            sheet.write_row(6, 0, ["Code", "Category", "Tax treatment", "Base", "Posted VAT"], header)
            for index, (code, (bucket, _, treatment)) in enumerate(BUCKETS.items(), 7):
                sheet.write_row(index, 0, [code, bucket, treatment or "Base only"])
                if detail:
                    sheet.write_row(index, 3, totals[code], money)
            output = sum(totals[k][1] for k in ("VAT18S", "SPECIAL_S", "RELIEF_S"))
            candidate_input = totals["VAT18P"][1]
            if detail and not exceptions:
                sheet.write_row(17, 0, ["GL subtotal incl. return review items", "", "", "",
                                        output - candidate_input], money)
            else:
                sheet.write(17, 0, "GL subtotal unavailable • check source data")
            sheet.set_column(0, 0, 39)
            sheet.set_column(1, 2, 40)
            sheet.set_column(3, 4, 21)
            sheet.freeze_panes(7, 0)

            trace = ["Date", "Journal Entry", "Line ID", "Account", "Role", "Tax Codes", "GL Balance"]
            for name, columns, rows, money_columns in (
                ("Journal Detail", [*trace, "VAT Code", "Category", "Base", "VAT",
                                    "Return Line", "Return review"], detail, (6, 9, 10)),
                ("Return Review", [*trace, "Reason"],
                 [[*r[:7], r[12]] for r in detail if not r[11]], (6,)),
                ("Exceptions", [*trace, "Reason"], exceptions, (6,)),
                ("Tax GL Control", ["Account", "Mapped GL", "Exception GL", "Tax-role GL from export"],
                 [[account, *values, sum(values)] for account, values in sorted(controls.items())], (1, 2, 3)),
            ):
                tab = book.add_worksheet(name)
                tab.write_row(0, 0, columns, header)
                for index, row in enumerate(rows, 1):
                    tab.write_row(index, 0, row)
                tab.set_column(0, len(columns) - 1, 23)
                for col in money_columns:
                    tab.set_column(col, col, 24, money)
                if name == "Journal Detail":
                    tab.set_column(12, 12, 68)
                if name in {"Exceptions", "Return Review"}:
                    tab.set_column(7, 7, 68)
                tab.freeze_panes(1, 0)
                tab.autofilter(0, 0, len(rows), len(columns) - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal_items", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--company", required=True)
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--adjustments", type=Path, help="Signed effects and opening credit CSV")
    parser.add_argument("--filed", type=Path, help="Complete submitted return comparison CSV")
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("--start must be on or before --end")
    if (args.filed or args.adjustments) and (
        args.start.day != 1 or args.start.replace(day=1) != args.end.replace(day=1)
        or args.end.day != monthrange(args.end.year, args.end.month)[1]
    ):
        parser.error("Schedules require one complete calendar month")
    if args.output.suffix.lower() != ".xlsx":
        parser.error("output must end in .xlsx")
    try:
        detail, exceptions = read_journal_items(args.journal_items, args.company, args.start, args.end)
        manual = read_schedule(args.adjustments, args.company, args.start, args.end)
        filed = read_schedule(args.filed, args.company, args.start, args.end, filed=True)
        write_workbook(args.output, args.company, args.start, args.end, detail, exceptions, manual, filed)
    except (ValueError, csv.Error, OSError) as error:
        parser.exit(1, f"VAT working paper failed: {error}\n")
    held = sum(1 for row in detail if not row[11])
    if exceptions or held or not detail:
        print("INCOMPLETE: final VAT and differences withheld. Review the journal export.")
    print(f"{len(detail) - held} IDRAS lines included, {held} held for return review, "
          f"{len(exceptions)} classification exceptions.")


if __name__ == "__main__":
    main()
