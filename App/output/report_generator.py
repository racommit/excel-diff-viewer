"""Excel and PDF reports for audit trails and management documentation."""

import html
import re
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from App.core.models import ChangeType as T
from App.input.file_handler import format_size

COLORS = {  # fill, text
    T.ADDED: ("DDF3E4", "1E6B3A"), T.REMOVED: ("FBE0E0", "A12B2B"),
    T.MODIFIED: ("FFE9CC", "9A5B00"), T.FORMULA: ("FFD699", "7A4600"),
    T.FORMAT: ("E6DDF7", "5B3E96"), T.UNCHANGED: ("EEF1F4", "5F6B76"),
}
STRUCTURE_COLOR = ("DCE9FA", "1F4F8F")
FONT = "Arial"


def colors_for(change_type: str):
    return COLORS.get(change_type, STRUCTURE_COLOR)


def _clean(value) -> str:
    return ILLEGAL_CHARACTERS_RE.sub("", str(value)) if value is not None else ""


def _put(ws, row, col, value, **style):
    """Write text safely: values starting with '=' stay text instead of becoming formulas."""
    cell = ws.cell(row=row, column=col)
    if isinstance(value, str):
        cell.value = _clean(value)
        cell.data_type = "s"
    else:
        cell.value = value
    cell.font = style.get("font", Font(name=FONT, size=10))
    if "fill" in style:
        cell.fill = style["fill"]
    if "align" in style:
        cell.alignment = style["align"]
    if "border" in style:
        cell.border = style["border"]
    return cell


# ------------------------------------------------------------------------ Excel
def export_excel(result, path, export_settings=None) -> None:
    wb = Workbook()
    thin = Side(style="thin", color="D8E2E8")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_font = Font(name=FONT, size=10, bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="294A5F")
    title = (export_settings.report_title if export_settings else "") or "Excel Comparison Report"
    summary = result.summary

    # ---- Summary
    ws = wb.active
    ws.title = "Summary"
    ws.sheet_view.showGridLines = False
    _put(ws, 1, 1, title, font=Font(name=FONT, size=16, bold=True, color="1B2E3D"))
    _put(ws, 2, 1, f"Generated {datetime.now():%Y-%m-%d %H:%M:%S} · Comparison ID {result.id}",
         font=Font(name=FONT, size=9, color="607484"))
    row = 4
    for label, info in (("Before (original)", result.before), ("After (updated)", result.after)):
        _put(ws, row, 1, label, font=Font(name=FONT, size=10, bold=True))
        row += 1
        for key, value in (("File name", info.name), ("Size", format_size(info.size)),
                           ("Last modified", info.modified), ("Worksheets", info.sheet_count),
                           ("SHA-256", info.sha256),
                           ("Original left unchanged", {True: "Yes (verified)", False: "NO – changed during read",
                                                        None: "Not verified"}[info.unchanged_after_read])):
            _put(ws, row, 1, key, font=Font(name=FONT, size=10, color="607484"))
            _put(ws, row, 2, value)
            row += 1
        row += 1
    if result.from_history:
        _put(ws, row, 1, "Note", font=Font(name=FONT, size=10, bold=True))
        _put(ws, row, 2, "Report regenerated from stored history (workbooks are not stored).")
        row += 2
    _put(ws, row, 1, "Results", font=Font(name=FONT, size=11, bold=True)); row += 1
    for label, key, ctype in (
            ("Worksheets compared", "sheets_compared", None), ("Total changes detected", "total_changes", None),
            ("Added", "added", T.ADDED), ("Removed", "removed", T.REMOVED), ("Modified", "modified", T.MODIFIED),
            ("Formula changed", "formula", T.FORMULA), ("Formatting changed", "formatting", T.FORMAT),
            ("Unchanged cells", "unchanged", T.UNCHANGED), ("Structural changes", "structural", None)):
        fill = PatternFill("solid", fgColor=colors_for(ctype or "")[0])
        _put(ws, row, 1, label, fill=fill, border=border)
        _put(ws, row, 2, summary.get(key, 0), fill=fill, border=border,
             font=Font(name=FONT, size=10, bold=True))
        row += 1
    row += 1
    _put(ws, row, 1, "Comparison rules", font=Font(name=FONT, size=11, bold=True)); row += 1
    for key, value in result.settings.items():
        _put(ws, row, 1, key.replace("_", " "), font=Font(name=FONT, size=10, color="607484"))
        _put(ws, row, 2, str(value))
        row += 1
    if result.warnings:
        row += 1
        _put(ws, row, 1, "Warnings", font=Font(name=FONT, size=11, bold=True)); row += 1
        for warning in result.warnings:
            _put(ws, row, 1, warning); row += 1
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 70

    # ---- Worksheets
    ws = wb.create_sheet("Worksheets")
    headers = ["Sheet (Before)", "Sheet (After)", "Status", "Visibility", "Position", "Dimensions Before",
               "Dimensions After", "Added", "Removed", "Modified", "Formula", "Formatting", "Structural",
               "Rows added", "Rows removed", "Rows moved", "Rows modified", "Columns added",
               "Columns removed", "Columns moved", "Headers renamed", "Total changes"]
    _table_header(ws, headers, head_font, head_fill)
    for r, s in enumerate(sorted(result.sheets, key=lambda x: -x.total_changes), 2):
        vis = s.visibility_before if s.visibility_before == s.visibility_after else \
            f"{s.visibility_before or '—'} → {s.visibility_after or '—'}"
        values = [s.name_before or "—", s.name_after or "—", s.status_text, vis,
                  f"{s.position_before or '—'} → {s.position_after or '—'}", s.dims_before or "—",
                  s.dims_after or "—", s.counts.get(T.ADDED, 0), s.counts.get(T.REMOVED, 0),
                  s.counts.get(T.MODIFIED, 0), s.counts.get(T.FORMULA, 0), s.counts.get(T.FORMAT, 0),
                  s.structure_count, s.rows_added, s.rows_removed, s.rows_moved, s.rows_modified,
                  s.cols_added, s.cols_removed, s.cols_moved, s.cols_renamed, s.total_changes]
        for c, value in enumerate(values, 1):
            _put(ws, r, c, value, border=border)
    _finish_table(ws, len(headers), len(result.sheets) + 1, [24, 24, 20, 18, 12, 16, 16])

    # ---- Structure
    structure = [c for c in result.changes if c.kind == "Structure"]
    ws = wb.create_sheet("Structural Changes")
    _table_header(ws, ["#", "Sheet", "Change Type", "Location", "Before", "After", "Note"], head_font, head_fill)
    for r, c in enumerate(structure, 2):
        loc = c.after_ref or c.before_ref or ""
        fill = PatternFill("solid", fgColor=STRUCTURE_COLOR[0])
        for col, value in enumerate([c.id, c.sheet, c.change_type, loc, c.before, c.after, c.note], 1):
            _put(ws, r, col, value, border=border, fill=fill if col == 3 else None) if col == 3 else \
                _put(ws, r, col, value, border=border)
    _finish_table(ws, 7, len(structure) + 1, [7, 22, 22, 12, 34, 34, 60])

    # ---- Change log (split across tabs beyond Excel's row limit)
    cells = [c for c in result.changes if c.kind == "Cell"]
    chunk = 1_000_000
    parts = [cells[i:i + chunk] for i in range(0, max(len(cells), 1), chunk)] or [[]]
    for n, part in enumerate(parts, 1):
        ws = wb.create_sheet("Change Log" if len(parts) == 1 else f"Change Log {n}")
        headers = ["#", "Sheet", "Cell", "Row", "Column", "Column Name", "Change Type", "Before", "After",
                   "Status", "Scope", "Before Ref", "After Ref", "Note"]
        _table_header(ws, headers, head_font, head_fill)
        for r, c in enumerate(part, 2):
            fill, text = colors_for(c.change_type)
            values = [c.id, c.sheet, c.cell, c.row, c.col_index and f"{c.column}", c.column_name,
                      c.change_type, c.before, c.after, c.status, c.scope, c.before_ref, c.after_ref, c.note]
            for col, value in enumerate(values, 1):
                if col == 7:
                    _put(ws, r, col, value, fill=PatternFill("solid", fgColor=fill),
                         font=Font(name=FONT, size=10, bold=True, color=text), border=border)
                else:
                    _put(ws, r, col, value, border=border)
        _finish_table(ws, len(headers), len(part) + 1, [7, 20, 10, 8, 9, 22, 18, 32, 32, 26, 9, 11, 11, 50])
    wb.save(path)


def _table_header(ws, headers, font, fill):
    for col, text in enumerate(headers, 1):
        _put(ws, 1, col, text, font=font, fill=fill,
             align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    ws.row_dimensions[1].height = 26


def _finish_table(ws, ncols, nrows, widths):
    for i in range(1, ncols + 1):
        ws.column_dimensions[get_column_letter(i)].width = widths[i - 1] if i <= len(widths) else 12
    ws.freeze_panes = "A2"
    if nrows >= 2:
        ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{nrows}"


# -------------------------------------------------------------------------- PDF
def build_pdf_html(result, export_settings=None) -> str:
    esc = lambda v: html.escape(_clean(v))
    title = (export_settings.report_title if export_settings else "") or "Excel Comparison Report"
    prepared = export_settings.prepared_by if export_settings and export_settings.prepared_by else ""
    limit = export_settings.pdf_max_rows if export_settings else 5000
    s = result.summary

    def badge(ctype):
        fill, text = colors_for(ctype)
        return f'<td bgcolor="#{fill}"><font color="#{text}"><b>{esc(ctype)}</b></font></td>'

    def trunc(text, n=90):
        text = _clean(text)
        return esc(text if len(text) <= n else text[:n - 1] + "…")

    th = 'bgcolor="#294A5F"'
    out = [f'<h1 style="color:#1B2E3D">{esc(title)}</h1>',
           f'<p style="color:#607484">Generated {datetime.now():%Y-%m-%d %H:%M:%S} &nbsp;·&nbsp; '
           f'Comparison ID {esc(result.id)}' + (f' &nbsp;·&nbsp; Prepared by {esc(prepared)}' if prepared else '') + '</p>']

    out.append('<h2>1. Documents compared</h2><table width="100%" cellspacing="0" cellpadding="4" border="1">'
               f'<tr {th}><td><font color="white"><b></b></font></td><td><font color="white"><b>Before (original)</b></font></td>'
               '<td><font color="white"><b>After (updated)</b></font></td></tr>')
    for label, getter in (("File name", lambda i: i.name), ("Size", lambda i: format_size(i.size)),
                          ("Last modified", lambda i: i.modified), ("Worksheets", lambda i: i.sheet_count),
                          ("SHA-256", lambda i: i.sha256[:32] + "…"),
                          ("Original unchanged", lambda i: {True: "Yes (verified)", False: "NO",
                                                            None: "Not verified"}[i.unchanged_after_read])):
        out.append(f'<tr><td bgcolor="#F4F7F9"><b>{label}</b></td><td>{esc(getter(result.before))}</td>'
                   f'<td>{esc(getter(result.after))}</td></tr>')
    out.append('</table>')
    if result.from_history:
        out.append('<p><i>Regenerated from stored history; workbooks are not stored.</i></p>')

    out.append('<h2>2. Summary</h2><table cellspacing="0" cellpadding="6" border="1" width="100%"><tr>')
    for label, key, ctype in (("Worksheets", "sheets_compared", ""), ("Total changes", "total_changes", ""),
                              ("Added", "added", T.ADDED), ("Removed", "removed", T.REMOVED),
                              ("Modified", "modified", T.MODIFIED), ("Formula", "formula", T.FORMULA),
                              ("Formatting", "formatting", T.FORMAT), ("Unchanged", "unchanged", T.UNCHANGED),
                              ("Structural", "structural", "")):
        out.append(f'<td align="center" bgcolor="#{colors_for(ctype)[0]}"><b style="font-size:14pt">{s.get(key, 0)}</b>'
                   f'<br>{label}</td>')
    out.append('</tr></table>')
    if s.get("top_sheets"):
        out.append('<p><b>Most changed worksheets:</b> ' + ', '.join(
            f'{esc(n)} ({c})' for n, c in s["top_sheets"]) + '</p>')
    if result.warnings:
        out.append('<p><b>Warnings:</b><br>' + '<br>'.join('• ' + esc(w) for w in result.warnings) + '</p>')

    out.append('<h2>3. Worksheet overview</h2><table width="100%" cellspacing="0" cellpadding="3" border="1">'
               f'<thead><tr {th}>' + ''.join(f'<td><font color="white"><b>{h}</b></font></td>' for h in
                                              ("Sheet", "Status", "Visibility", "Dimensions", "Added", "Removed",
                                               "Modified", "Struct.", "Total")) + '</tr></thead>')
    for sh in sorted(result.sheets, key=lambda x: -x.total_changes):
        name = sh.name if not sh.renamed else f"{sh.name_before} → {sh.name_after}"
        vis = sh.visibility_after if sh.visibility_before == sh.visibility_after else \
            f"{sh.visibility_before or '—'} → {sh.visibility_after or '—'}"
        out.append(f'<tr><td>{esc(name)}</td><td>{esc(sh.status_text)}</td><td>{esc(vis)}</td>'
                   f'<td>{esc(sh.dims_before or "—")} → {esc(sh.dims_after or "—")}</td>'
                   f'<td>{sh.counts.get(T.ADDED, 0)}</td><td>{sh.counts.get(T.REMOVED, 0)}</td>'
                   f'<td>{sh.counts.get(T.MODIFIED, 0) + sh.counts.get(T.FORMULA, 0) + sh.counts.get(T.FORMAT, 0)}</td>'
                   f'<td>{sh.structure_count}</td><td><b>{sh.total_changes}</b></td></tr>')
    out.append('</table>')

    structure = [c for c in result.changes if c.kind == "Structure"]
    if structure:
        out.append('<h2>4. Structural changes</h2><table width="100%" cellspacing="0" cellpadding="3" border="1">'
                   f'<thead><tr {th}>' + ''.join(f'<td><font color="white"><b>{h}</b></font></td>' for h in
                                                  ("Sheet", "Type", "Before", "After", "Note")) + '</tr></thead>')
        for c in structure[:limit]:
            out.append(f'<tr><td>{esc(c.sheet)}</td>{badge(c.change_type)}<td>{trunc(c.before)}</td>'
                       f'<td>{trunc(c.after)}</td><td>{trunc(c.note, 70)}</td></tr>')
        out.append('</table>')
        if len(structure) > limit:
            out.append(f'<p><i>{len(structure) - limit} more structural records are in the Excel report.</i></p>')

    cells = [c for c in result.changes if c.kind == "Cell"]
    out.append(f'<h2>5. Detailed change records ({len(cells)})</h2>')
    if cells:
        out.append('<table width="100%" cellspacing="0" cellpadding="3" border="1">'
                   f'<thead><tr {th}>' + ''.join(f'<td><font color="white"><b>{h}</b></font></td>' for h in
                                                  ("Sheet", "Cell", "Row", "Column", "Change", "Before", "After")) +
                   '</tr></thead>')
        for c in cells[:limit]:
            col = f"{c.column}" + (f" ({trunc(c.column_name, 18)})" if c.column_name else "")
            out.append(f'<tr><td>{esc(c.sheet)}</td><td><b>{esc(c.cell)}</b></td><td>{c.row}</td><td>{col}</td>'
                       f'{badge(c.change_type)}<td>{trunc(c.before)}</td><td>{trunc(c.after)}</td></tr>')
        out.append('</table>')
        if len(cells) > limit:
            out.append(f'<p><i>Showing the first {limit} of {len(cells)} records. '
                       'The complete log is in the Excel report.</i></p>')
    else:
        out.append('<p>No cell-level changes.</p>')
    return '<html><body style="font-family:Arial; font-size:8pt; color:#1B2E3D">' + ''.join(out) + '</body></html>'


def export_pdf(result, path, export_settings=None) -> None:
    """Render the report with Qt's own PDF printer (no extra dependency)."""
    from PyQt5.QtCore import QRectF, QSizeF, Qt
    from PyQt5.QtGui import QFont, QPageLayout, QPageSize, QPainter, QTextDocument
    from PyQt5.QtGui import QAbstractTextDocumentLayout
    from PyQt5.QtPrintSupport import QPrinter

    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(str(path))
    printer.setPageSize(QPageSize(QPageSize.A4))
    printer.setOrientation(QPrinter.Landscape)
    printer.setPageMargins(12, 12, 12, 12, QPrinter.Millimeter)
    printer.setDocName(f"{result.before.name} vs {result.after.name}")

    page = printer.pageRect()
    footer = int(printer.resolution() * 0.28)
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Arial", 8))
    doc.documentLayout().setPaintDevice(printer)
    doc.setPageSize(QSizeF(page.width(), page.height() - footer))
    doc.setHtml(build_pdf_html(result, export_settings))
    doc.setPageSize(QSizeF(page.width(), page.height() - footer))

    painter = QPainter(printer)
    try:
        height = doc.pageSize().height()
        total = doc.pageCount()
        label = f"{result.before.name}  vs  {result.after.name}   ·   {result.id}"
        for n in range(total):
            if n:
                printer.newPage()
            painter.save()
            painter.translate(0, -n * height)
            ctx = QAbstractTextDocumentLayout.PaintContext()
            clip = QRectF(0, n * height, page.width(), height)
            ctx.clip = clip
            painter.setClipRect(clip)
            doc.documentLayout().draw(painter, ctx)
            painter.restore()
            painter.setFont(QFont("Arial", 7))
            painter.setPen(Qt.gray)
            painter.drawText(QRectF(0, page.height() - footer * 0.8, page.width() * 0.8, footer * 0.8),
                             Qt.AlignLeft | Qt.AlignVCenter, label)
            painter.drawText(QRectF(0, page.height() - footer * 0.8, page.width(), footer * 0.8),
                             Qt.AlignRight | Qt.AlignVCenter, f"Page {n + 1} of {total}")
    finally:
        painter.end()
