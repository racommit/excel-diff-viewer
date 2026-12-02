"""Generate samples/before.xlsx and samples/after.xlsx covering every change type.

Run:  python samples/make_samples.py
Formula results are cached by LibreOffice when it is installed (see recalc note below).
"""

import datetime as dt
import shutil
import subprocess
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

HERE = Path(__file__).parent


def inventory(after: bool):
    """Before: ID, Description, Qty, Unit Price, Total, Updated.
    After : ID, Description, Category (new column), Qty, Price (renamed), Total, Updated."""
    head = ["Item ID", "Description", "Qty", "Unit Price", "Total", "Updated"]
    if after:
        head = ["Item ID", "Description", "Category", "Qty", "Price", "Total", "Updated"]
    data = [(1001, "Hex bolt M8", 120, 0.35), (1002, "Hex nut M8", 300, 0.12), (1003, "Washer 8mm", 500, 0.05),
            (1004, "Spring washer", 250, 0.07), (1005, "Socket screw M6", 80, 0.42), (1006, "Rivet 4mm", 640, 0.03)]
    items = []
    for item, desc, qty, price in data:
        if after:
            if item == 1002:
                qty = 320                        # modified value
            if item == 1004:
                continue                         # removed row
            if item == 1006:
                desc = "  Rivet 4mm "            # whitespace only -> NOT a change
        items.append((item, desc, qty, price, dt.datetime(2026, 1, 5)))
    if after:
        items.insert(2, (1010, "Anchor bolt M12", 40, 1.9, dt.datetime(2026, 2, 1)))    # inserted row
        items.append((1011, "Lock nut M8", 150, 0.15, dt.datetime(2026, 2, 1)))
    qty_col, price_col, total_col = ("D", "E", "F") if after else ("C", "D", "E")
    rows = [head]
    for r, (item, desc, qty, price, updated) in enumerate(items, 2):
        formula = f"={qty_col}{r}*{price_col}{r}"
        if after and item == 1003:
            formula = f"=ROUND({qty_col}{r}*{price_col}{r},0)"                          # formula changed
        row = [item, desc, qty, price, formula, updated]
        if after:
            row = [item, desc, "Fasteners", qty, price, formula, updated]
        rows.append(row)
    last = len(rows)
    rows.append([])
    total = [None] * len(head)
    total[0] = "Total"
    total[head.index("Total")] = f"=SUM({total_col}2:{total_col}{last})"
    rows.append(total)
    return rows


def build(path: Path, after: bool):
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventory"
    for row in inventory(after):
        ws.append(row)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    if after:
        ws["D2"].font = Font(bold=True, color="FF0000")      # formatting-only change (enable in Settings)

    old_name = "Prices" if not after else "Price List"
    ps = wb.create_sheet(old_name)
    for row in [["Item ID", "List Price", "Currency"], [1001, 0.35, "USD"], [1002, 0.12, "USD"], [1003, 0.05, "USD"]]:
        ps.append(row)
    if not after:
        wb.create_sheet("Notes").append(["Obsolete notes sheet", "to be removed"])
        wb.create_sheet("Archive").append(["Q4 data", 1])
    else:
        sm = wb.create_sheet("Summary")
        sm.append(["Metric", "Value"])
        sm.append(["Items", "=COUNTA(Inventory!A2:A20)"])
        wb["Archive" if "Archive" in wb.sheetnames else wb.create_sheet("Archive").title].append(["Q4 data", 1])
        wb["Archive"].sheet_state = "hidden"                 # visibility change
        wb.move_sheet("Summary", offset=-3)                  # reordered / added
    wb.save(path)


def recalc(path: Path):
    """Cache formula results so 'calculated value' comparisons work (needs LibreOffice)."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        print("LibreOffice not found - formulas keep no cached values (comparison still works).")
        return
    out = path.parent / "_recalc"
    out.mkdir(exist_ok=True)
    subprocess.run([soffice, "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(path)],
                   check=False, capture_output=True, timeout=120)
    produced = out / path.name
    if produced.exists():
        shutil.move(str(produced), str(path))
    shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    for name, flag in (("before.xlsx", False), ("after.xlsx", True)):
        target = HERE / name
        build(target, flag)
        recalc(target)
        print("created", target)
