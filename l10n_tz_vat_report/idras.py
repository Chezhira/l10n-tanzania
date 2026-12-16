"""Line definitions and controls for the IDRAS normal-business monthly return.

Keys are internal identifiers, not TRA field IDs. Only the numeric return
sections belong here. Never include registration or declaration data.
"""

import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation

ZERO = Decimal(0)
SALES = {
    "S1": "Standard Rated Sales Local EFD",
    "S2": "Standard Rated Sales Local Non-EFD",
    "S3": "Standard Rated Sales Local / Special Rate",
    "S4": "Special Relief Sales",
    "S5": "Zero Rated Sales",
    "S6": "Exempt Sales",
}
OUTPUT = {
    "O1": "Imported Services",
    "O2": "Deferred VAT on Imported Goods",
    "O3": "Deferred VAT on Locally Manufactured Goods",
    "O4": "Bad Debts Recovered",
    "O5": "Insurance Receipts",
    "O6": "Minor Error",
    "O7": "Cancellation of Registration",
    "O8": "Application for private use",
    "O9": "Other adjustment",
}
PURCHASES = {
    "P1": "Standard Rated Purchases Local",
    "P2": "Standard Rated Purchases Import",
    "P3": "Exempt Purchases - Local",
    "P4": "Exempt Purchases - Import",
    "P5": "Non-creditable purchases Local",
    "P6": "Non-creditable purchases Import",
}
INPUT = {
    "I1": "Non creditable purchases included in Standard Rated Purchases",
    "I2": "Imported Services",
    "I3": "Deferred VAT on Imported Goods",
    "I4": "Deferred VAT on Locally Manufactured Goods",
    "I5": "Adjustment on becoming registered for VAT",
    "I6": "Insurance Payment",
    "I7": "Minor Error",
    "I8": "Bad Debt Written Off",
    "I9": "Withholding VAT on Supply of Goods",
    "I10": "Withholding VAT on Supply of Services",
    "I11": "Other adjustment",
}
COMPUTATION = {
    "C1": "Output Tax for the Period",
    "C2": "Input Tax for the period",
    "C3": "Total VAT Payable / (Repayable)",
    "C4": "VAT Credit Brought Forward from previous period",
    "C5": "Total VAT Due / (Carried Forward)",
}
LINES = {
    **SALES, "ST": "Total supplies", **OUTPUT, "OT": "Total output adjustments",
    "OUT": "Total Output Tax for the period", **PURCHASES, "PT": "Total purchases",
    **INPUT, "IT": "Total input adjustments", "IN": "Total Input Tax for the period",
    **COMPUTATION,
}
BASE_ONLY = {"P3", "P4", "P5", "P6"}
HAS_BASE = set(SALES) | set(PURCHASES) | {"ST", "PT", "I1", "IN"}
MANUAL = set(OUTPUT) | set(INPUT) | {"C4"}
ALLOW = {
    "VAT18S": ("S1", "S2"), "VAT0E": ("S5",), "VATEX": ("S6",),
    "VAT18P": ("P1", "P2"), "VAT18PN": ("P5", "P6"),
    "SPECIAL_S": ("S3",), "RELIEF_S": ("S4",), "EXEMPT_P": ("P3", "P4"),
}


def classify(code, key):
    choices = ALLOW.get(code, ())
    if not choices:
        return "", "No direct return line for this code. Review the treatment."
    if not key and len(choices) == 1:
        return choices[0], ""
    if key not in choices:
        return "", "Check Return Line. Expected " + " or ".join(choices)
    return key, ""


def read_schedule(path, company, start, end, *, filed=False):
    """Require all filed rows, or a sparse list of signed manual effects."""
    if not path:
        return {}
    result = {}
    required = {"Company", "Start", "End", "Line", "Base", "VAT"}
    if not filed:
        required.add("Evidence")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames or []
        if not required.issubset(headers) or len(headers) != len(set(headers)):
            raise ValueError("Expected unique headers including " + ", ".join(sorted(required)))
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Schedule row {reader.line_num} has the wrong width")
            row = {k: v.strip() for k, v in row.items()}
            if (row["Company"], row["Start"], row["End"]) != (company, str(start), str(end)):
                raise ValueError(f"Schedule row {reader.line_num} has a different company or period")
            key = row["Line"]
            if key not in (LINES if filed else MANUAL) or key in result:
                raise ValueError(f"Unexpected or repeated schedule line {key}")
            if not filed and not row["Evidence"]:
                raise ValueError(f"Evidence required for {key}")
            amounts = []
            for field, applicable in (("Base", key in HAS_BASE), ("VAT", key not in BASE_ONLY)):
                raw = row[field]
                if bool(raw) != applicable:
                    raise ValueError(f"{key} {field} must be " + ("numeric" if applicable else "blank"))
                try:
                    value = Decimal(raw or "0")
                    if not value.is_finite() or (key == "C4" and value < 0):
                        raise ValueError
                except (InvalidOperation, ValueError) as error:
                    raise ValueError(f"Invalid {field} for {key}") from error
                amounts.append(value)
            result[key] = (*amounts, row.get("Evidence", ""))
    if filed and set(result) != set(LINES):
        raise ValueError("Missing filed lines " + ", ".join(sorted(set(LINES) - set(result))))
    return result


def summarize(detail, manual):
    values = defaultdict(lambda: [ZERO, ZERO])
    for row in detail:
        key = row[11]
        if key:
            values[key][0] += row[9]
            if key not in BASE_ONLY:
                values[key][1] += row[10]
    for key, (base, tax, _) in manual.items():
        values[key] = [base, tax]
    for total, group in (("ST", SALES), ("OT", OUTPUT), ("PT", PURCHASES), ("IT", INPUT)):
        values[total] = [sum((values[k][col] for k in group), ZERO) for col in range(2)]
    values["C1"][1] = values["OUT"][1] = values["ST"][1] + values["OT"][1]
    # Preserve the purchase base for review. The specimen gives no nonzero
    # example of the portal's final input base or treatment of I1.
    values["IN"][0] = values["PT"][0] + values["I1"][0]
    values["C2"][1] = values["IN"][1] = values["PT"][1] + values["IT"][1]
    values["C3"][1] = values["C1"][1] - values["C2"][1]
    values["C5"][1] = values["C3"][1] - values["C4"][1]
    return values


SECTIONS = {
    "S1": "2   |   Supplies of goods and services",
    "O1": "2   |   Adjustments for output tax",
    "P1": "3   |   Purchases of goods and services",
    "I1": "3   |   Adjustments for input tax",
    "C1": "4   |   Computation of tax",
}


def write_return(book, company, start, end, detail, exceptions, manual, filed):
    values = summarize(detail, manual)
    sheet = book.add_worksheet("IDRAS Return")
    sheet.hide_gridlines(2)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 2)
    sheet.repeat_rows(0, 5)
    sheet.freeze_panes(6, 2)
    sheet.set_tab_color("#087F76")
    for col, width in enumerate([9, 46, 19, 19, 19, 19, 18, 18, 37]):
        sheet.set_column(col, col, width)
    sheet.set_default_row(18)

    def fmt(**kwargs):
        return book.add_format({"font_size": 10, "valign": "vcenter", **kwargs})

    title = fmt(bold=True, bg_color="#173652", font_color="white")
    band = fmt(bold=True, bg_color="#0B716D", font_color="white")
    label = fmt(text_wrap=True)
    note = fmt(font_color="#475569", text_wrap=True)
    warning = fmt(font_color="#863A0B", bg_color="#FFF0DA", bold=True)
    total = fmt(bg_color="#E2F0F1", bold=True)
    number = "#,##0.00;[Red](#,##0.00);0.00"
    money = fmt(num_format=number)
    strong = fmt(num_format=number, bg_color="#E2F0F1", bold=True)
    external = fmt(num_format=number, font_color="#1554A2", bg_color="#F1F6FC")
    sheet.merge_range("A1:I1", "IDRAS   /   Normal businesses   •   Monthly VAT return   /   TZS", title)
    sheet.set_row(0, 27)
    sheet.merge_range("A2:I2", f"{company}    |    {start} to {end}    |    Review copy only", note)
    issues = len(exceptions) + sum(1 for r in detail if not r[11])
    mapped = any(r[11] for r in detail)
    incomplete = issues > 0 or not mapped
    if incomplete:
        message = (f"INCOMPLETE   |   {issues} unresolved lines. Check Exceptions and Return Review. "
                   "Final VAT and differences are withheld until the journal mapping is complete.")
        if not mapped:
            message = (f"INCOMPLETE   |   No VAT lines mapped. {issues} unresolved lines. "
                       "VAT cannot be determined from this export.")
    else:
        message = "Journal mapping complete for supplied lines. Confirm the full GL, tax timing and eligibility."
    sheet.merge_range("A3:I3", message, warning)
    sheet.merge_range("A4:I4", "Adjustment signs show the effect on the relevant tax total. "
                      "Unprovided amounts assume zero. Verify the input base and prior credit separately.", note)
    compare = ("Differences are calculated minus filed, without rounding. Blue cells show supplied figures."
               if filed else "No filed comparison supplied. Blue cells show manual entries. "
               "Blank filing and difference columns do not indicate agreement.")
    if incomplete and filed:
        compare = "Filed figures are shown for reference only. Blank differences do not indicate agreement."
    sheet.merge_range("A5:I5", compare, note)
    sheet.write_row("A6", ["Key", "Return line", "Base excl. VAT", "VAT", "Filed base",
                           "Filed VAT", "Base difference", "VAT difference", "Source or review point"], title)

    indices = {}
    n = 7
    for key in LINES:
        if key in SECTIONS:
            sheet.merge_range(f"A{n}:I{n}", SECTIONS[key], band)
            n += 1
        indices[key] = n
        n += 1
    sheet.set_h_pagebreaks([indices["P1"] - 2])
    expressions = {
        "ST": "SUM({S1}:{S6})", "OT": "SUM({O1}:{O9})", "OUT": "{ST}+{OT}",
        "PT": "SUM({P1}:{P6})", "IT": "SUM({I1}:{I11})", "IN": "{PT}+{IT}",
        "C1": "{OUT}", "C2": "{IN}", "C3": "{C1}-{C2}", "C5": "{C3}-{C4}",
    }
    for key, name in LINES.items():
        n = indices[key]
        row = n - 1
        calculated = key in expressions
        sheet.write_row(row, 0, [key, name], total if calculated else label)
        source = "Journal Detail"
        if key in MANUAL:
            source = manual[key][2] if key in manual else "Assumed zero • confirm"
        elif calculated:
            source = "Verify input base with IDRAS" if key == "IN" else "Calculated"
        elif key in BASE_ONLY:
            source = "Base only • no input credit"
        sheet.write(row, 8, source, note)
        sheet.set_row(row, max(20, 16 * (1 + max(len(name) // 39, len(source) // 32))))
        for j, col in enumerate("CD"):
            if (not j and key not in HAS_BASE) or (j and key in BASE_ONLY):
                continue
            val = values[key][j]
            # Keep the filed reference visible even when no comparison is safe.
            if filed:
                actual = filed[key][j]
                sheet.write_number(row, 4+j, actual, external)
            if incomplete and (key in {"IN", "OUT", "C1", "C2", "C3", "C5"} or
                               (not mapped and key not in MANUAL)):
                sheet.write(row, 8, "Withheld • incomplete journal data", note)
                continue
            if calculated:
                expr = "{PT}+{I1}" if key == "IN" and not j else expressions[key]
                formula = expr.format(**{k: f"{col}{i}" for k, i in indices.items()})
                sheet.write_formula(row, 2+j, "=" + formula, strong, val)
            elif key in MANUAL:
                sheet.write_number(row, 2+j, val, external if key in manual else money)
            else:
                last = max(2, len(detail) + 1)
                ref = "'Journal Detail'!"
                field = "JK"[j]
                formula = f"=SUMIF({ref}$L$2:$L${last},$A{n},{ref}${field}$2:${field}${last})"
                sheet.write_formula(row, 2+j, formula, money, val)
            if filed and not incomplete:
                sheet.write_formula(row, 6+j, f"={col}{n}-{'EF'[j]}{n}", money, val-actual)
    if filed:
        sheet.conditional_format(f"G8:H{indices['C5']}", {
            "type": "formula", "criteria": "=AND(ISNUMBER(G8),G8<>0)", "format": warning,
        })
