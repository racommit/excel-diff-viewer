"""Extract worksheets into plain SheetData objects (read-only, streaming)."""

from datetime import datetime, timedelta

from App.core.errors import CompareCancelled, CompareError
from App.core.models import CellData, SheetData


def read_workbook(path, settings, progress=None, should_cancel=None) -> dict:
    """Return {sheet name: SheetData} in workbook order."""
    path = str(path)
    if path.lower().endswith(".xls"):
        return _read_xls(path, progress, should_cancel)
    return _read_xlsx(path, settings.compare_formatting, progress, should_cancel)


# --------------------------------------------------------------------- .xlsx/.xlsm
def _read_xlsx(path, with_format, progress, should_cancel) -> dict:
    from openpyxl import load_workbook

    try:
        wb_formula = load_workbook(path, read_only=True, data_only=False)
    except Exception as exc:
        raise CompareError(f"Could not open the workbook: {exc}") from exc
    wb_values = None
    sheets = {}
    try:
        names = wb_formula.sheetnames
        for index, name in enumerate(names):
            if should_cancel and should_cancel():
                raise CompareCancelled()
            ws = wb_formula[name]
            data = SheetData(name=name, index=index, state=getattr(ws, "sheet_state", "visible"))
            formula_cells = []
            for row in ws.iter_rows():
                for cell in row:
                    value = getattr(cell, "value", None)
                    if value is None or not hasattr(cell, "row"):
                        continue
                    formula = None
                    if cell.data_type == "f":
                        formula = _formula_text(value)
                        value = None
                        formula_cells.append((cell.row, cell.column))
                    fmt = _format_of(cell) if with_format else None
                    data.cells.setdefault(cell.row, {})[cell.column] = \
                        CellData(value, formula, fmt)
            if formula_cells:                       # fetch cached results once per sheet
                if wb_values is None:
                    wb_values = load_workbook(path, read_only=True, data_only=True)
                cached = _cached_values(wb_values[name], set(formula_cells))
                for (r, c), value in cached.items():
                    old = data.cells[r][c]
                    data.cells[r][c] = CellData(value, old.formula, old.fmt)
            sheets[name] = data
            if progress:
                progress((index + 1) / max(len(names), 1), f"Reading “{name}”")
    except (CompareCancelled, CompareError):
        raise
    except Exception as exc:
        raise CompareError(f"Could not read the workbook: {exc}") from exc
    finally:
        wb_formula.close()
        if wb_values is not None:
            wb_values.close()
    return sheets


def _cached_values(ws, wanted: set) -> dict:
    found = {}
    for row in ws.iter_rows():
        for cell in row:
            if hasattr(cell, "row") and (cell.row, cell.column) in wanted:
                found[(cell.row, cell.column)] = cell.value
    return found


def _formula_text(value) -> str:
    text = getattr(value, "text", None)             # array / data-table formulas
    text = str(text if text is not None else value)
    return text if text.startswith("=") else "=" + text


def _format_of(cell) -> tuple:
    font, fill, align = cell.font, cell.fill, cell.alignment
    return (
        ("number format", cell.number_format),
        ("font", f"{font.name} {font.sz}"),
        ("bold", bool(font.b)), ("italic", bool(font.i)),
        ("underline", font.u or "none"),
        ("font color", _color(font.color)),
        ("fill", _color(fill.fgColor) if fill.fill_type else "none"),
        ("horizontal alignment", align.horizontal or "general"),
        ("wrap text", bool(align.wrap_text)),
    )


def _color(color) -> str:
    if color is None:
        return "auto"
    if color.type == "rgb" and isinstance(color.rgb, str):
        return color.rgb
    if color.type == "theme":
        return f"theme {color.theme} tint {round(color.tint or 0, 2)}"
    if color.type == "indexed":
        return f"indexed {color.indexed}"
    return "auto"


# ------------------------------------------------------------------------- .xls
def _read_xls(path, progress, should_cancel) -> dict:
    import xlrd

    try:
        book = xlrd.open_workbook(path)
    except Exception as exc:
        raise CompareError(f"Could not open the .xls workbook: {exc}") from exc
    states = {0: "visible", 1: "hidden", 2: "veryHidden"}
    sheets = {}
    for index, sheet in enumerate(book.sheets()):
        if should_cancel and should_cancel():
            raise CompareCancelled()
        data = SheetData(name=sheet.name, index=index,
                         state=states.get(getattr(sheet, "visibility", 0), "visible"))
        for r in range(sheet.nrows):
            for c in range(sheet.ncols):
                ctype = sheet.cell_type(r, c)
                if ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    continue
                value = sheet.cell_value(r, c)
                if ctype == xlrd.XL_CELL_DATE:
                    try:
                        value = xlrd.xldate.xldate_as_datetime(value, book.datemode)
                    except Exception:
                        value = datetime(1899, 12, 30) + timedelta(days=value)
                elif ctype == xlrd.XL_CELL_BOOLEAN:
                    value = bool(value)
                elif ctype == xlrd.XL_CELL_ERROR:
                    value = xlrd.error_text_from_code.get(value, "#ERROR")
                data.cells.setdefault(r + 1, {})[c + 1] = CellData(value)
        sheets[sheet.name] = data
        if progress:
            progress((index + 1) / max(book.nsheets, 1), f"Reading “{sheet.name}”")
    book.release_resources()
    return sheets
