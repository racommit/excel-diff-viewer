"""Reusable widgets: summary cards, upload zones, banners and the change detail panel."""

import html
from pathlib import Path

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtWidgets import (QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QTextBrowser, QVBoxLayout, QWidget)

from App.core.comparison_service import inspect_file
from App.core.errors import CompareError
from App.core.models import ChangeType as T
from App.input.file_handler import SUPPORTED, format_size
from App.output.report_generator import colors_for
from App.ui import icons
from App.ui.theme import ACCENT


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def make_button(text, secondary=False, primary=False, icon=None):
    """Neutral (default/secondary) or accent (primary) button, optionally with a stroke icon."""
    button = QPushButton(text)
    button.setCursor(Qt.PointingHandCursor)
    if primary:
        button.setProperty("primary", True)
    if icon:
        button.setIcon(icons.icon(icon, "#FFFFFF" if primary else "#374151", 16))
        button.setIconSize(QSize(16, 16))
    return button


def banner(kind="error"):
    label = QLabel()
    label.setObjectName("banner")
    label.setProperty("kind", kind)
    label.setWordWrap(True)
    label.hide()
    return label


def show_banner(label, kind, text):
    label.setProperty("kind", kind)
    label.setText(text)
    label.setVisible(bool(text))
    repolish(label)


class StatCard(QFrame):
    """Caption with a colour dot, big number and a small sub-line."""

    def __init__(self, caption, accent, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMaximumHeight(118)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 14, 14)
        layout.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(7)
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background: {accent}; border-radius: 4px;")
        self.caption = QLabel(caption)
        self.caption.setObjectName("muted")
        self.caption.setStyleSheet("font-size: 9pt; font-weight: 500;")
        top.addWidget(dot)
        top.addWidget(self.caption, 1)
        layout.addLayout(top)
        self.value = QLabel("0")
        self.value.setStyleSheet("font-size: 22pt; font-weight: 600;")
        self.sub = QLabel("")
        self.sub.setObjectName("muted")
        self.sub.setStyleSheet("font-size: 8pt;")
        layout.addWidget(self.value)
        layout.addWidget(self.sub)

    def set(self, value, sub=""):
        self.value.setText(f"{value:,}" if isinstance(value, int) else str(value))
        self.sub.setText(sub)


def type_badge_html(change_type):
    fill, text = colors_for(change_type)
    return (f'<span style="background:#{fill}; color:#{text}; font-weight:600;">'
            f'&nbsp;{html.escape(change_type)}&nbsp;</span>')


class DropZone(QFrame):
    """Drag-and-drop / browse upload card with metadata preview."""

    changed = pyqtSignal(object)        # FileInfo or None

    def __init__(self, title, hint, parent=None):
        super().__init__(parent)
        self.setObjectName("dropzone")
        self.setAcceptDrops(True)
        self.info = None
        self.setMinimumHeight(230)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)
        self.title = QLabel(title)
        self.title.setObjectName("section")
        self.hint = QLabel(hint)
        self.hint.setObjectName("muted")
        layout.addWidget(self.title)
        layout.addWidget(self.hint)
        self.prompt = QWidget()
        pv = QVBoxLayout(self.prompt)
        pv.setContentsMargins(0, 6, 0, 6)
        pv.setSpacing(6)
        glyph = QLabel()
        glyph.setPixmap(icons.pixmap("upload", "#9CA3AF", 30))
        glyph.setAlignment(Qt.AlignCenter)
        text = QLabel("Drag & drop an Excel workbook here")
        text.setAlignment(Qt.AlignCenter)
        text.setStyleSheet("font-weight: 500;")
        formats = QLabel(".xlsx  ·  .xlsm  ·  .xls")
        formats.setAlignment(Qt.AlignCenter)
        formats.setObjectName("muted")
        for w in (glyph, text, formats):
            pv.addWidget(w)
        self.prompt.setMinimumHeight(110)
        layout.addWidget(self.prompt, 1)
        self.meta = QLabel()
        self.meta.setTextFormat(Qt.RichText)
        self.meta.setWordWrap(True)
        self.meta.hide()
        layout.addWidget(self.meta, 1)
        self.error = banner("error")
        layout.addWidget(self.error)
        row = QHBoxLayout()
        self.browse = make_button("Browse…", icon="folder")
        self.remove = make_button("Remove", icon="close")
        self.browse.clicked.connect(self._browse)
        self.remove.clicked.connect(self.clear)
        row.addWidget(self.browse)
        row.addWidget(self.remove)
        row.addStretch(1)
        layout.addLayout(row)
        self.remove.hide()

    # -- events
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():
            event.acceptProposedAction()
            self.setProperty("hover", True)
            repolish(self)

    def dragLeaveEvent(self, event):
        self.setProperty("hover", False)
        repolish(self)

    def dropEvent(self, event):
        self.setProperty("hover", False)
        repolish(self)
        urls = event.mimeData().urls()
        if urls:
            self.set_path(urls[0].toLocalFile())

    def _browse(self):
        start = str(Path(self.info.path).parent) if self.info else ""
        path, _ = QFileDialog.getOpenFileName(
            self, f"Select {self.title.text()}", start,
            "Excel workbooks (" + " ".join("*" + e for e in SUPPORTED) + ");;All files (*)")
        if path:
            self.set_path(path)

    # -- state
    def set_path(self, path):
        try:
            info = inspect_file(path)
        except CompareError as exc:
            self._fail(str(exc))
            return
        except Exception as exc:
            self._fail(f"Could not read the file: {exc}")
            return
        self.info = info
        show_banner(self.error, "error", "")
        self.setProperty("error", False)
        self.setProperty("ready", True)
        repolish(self)
        self.prompt.hide()
        rows = [("File", info.name), ("Size", format_size(info.size)), ("Worksheets", f"{info.sheet_count}"),
                ("Last modified", info.modified), ("SHA-256", info.sha256[:16] + "…")]
        text = "<table cellspacing='3'>" + "".join(
            f"<tr><td style='color:#6B7280' width='95'>{k}</td><td><b>{html.escape(str(v))}</b></td></tr>"
            for k, v in rows) + "</table>"
        sheets = ", ".join(info.sheet_names[:6]) + (" …" if info.sheet_count > 6 else "")
        text += f"<p style='color:#6B7280'>Sheets: {html.escape(sheets)}</p>"
        if info.warnings:
            text += "<p style='color:#8A5A00'>⚠ " + html.escape(" ".join(info.warnings)) + "</p>"
        self.meta.setText(text)
        self.meta.show()
        self.browse.setText("Replace…")
        self.remove.show()
        self.changed.emit(info)

    def _fail(self, message):
        self.info = None
        self.meta.hide()
        self.prompt.show()
        self.setProperty("ready", False)
        self.setProperty("error", True)
        repolish(self)
        show_banner(self.error, "error", message)
        self.browse.setText("Browse…")
        self.remove.hide()
        self.changed.emit(None)

    def clear(self):
        self.info = None
        self.meta.hide()
        self.prompt.show()
        self.setProperty("ready", False)
        self.setProperty("error", False)
        repolish(self)
        show_banner(self.error, "error", "")
        self.browse.setText("Browse…")
        self.remove.hide()
        self.changed.emit(None)


EXPLAIN = {
    T.ADDED: "A value exists in the After document where Before had nothing.",
    T.REMOVED: "A value existed in the Before document but the cell is empty in After.",
    T.MODIFIED: "The value differs between Before and After, after applying the comparison rules "
                "(whitespace, case, numeric precision, dates).",
    T.FORMULA: "The formula itself changed, or a formula replaced a constant (or the reverse). "
               "The calculated results are listed in the note.",
    T.FORMAT: "Only the cell formatting differs; the value and formula are the same.",
    T.UNCHANGED: "The value is identical in both documents.",
    T.SHEET_ADDED: "This worksheet exists only in the After document.",
    T.SHEET_REMOVED: "This worksheet exists only in the Before document.",
    T.SHEET_RENAMED: "The worksheet name changed. It was matched by identical content.",
    T.SHEET_REORDERED: "The worksheet moved to a different position in the workbook.",
    T.VISIBILITY: "The worksheet visibility (visible / hidden / very hidden) changed.",
    T.DIMENSIONS: "The used range of the worksheet (rows × columns) differs.",
    T.EMPTY_ROWS: "The number of blank rows inside the used range differs.",
    T.ROW_ADDED: "One or more rows exist only in After.",
    T.ROW_REMOVED: "One or more rows exist only in Before.",
    T.ROW_MOVED: "The row content is identical but it sits at a different position.",
    T.COL_ADDED: "A column exists only in After.",
    T.COL_REMOVED: "A column exists only in Before.",
    T.COL_MOVED: "The column kept its content but moved to a different position.",
    T.HEADER: "The same column now has a different header text.",
    T.COL_TYPE: "The dominant data type of the column's values changed.",
}


class ChangeDetailPanel(QFrame):
    """Shows one change in full, with copy shortcuts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("panel")
        self.change = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        title = QLabel("Change details")
        title.setObjectName("section")
        layout.addWidget(title)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        layout.addWidget(self.view, 1)
        row = QGridLayout()
        self.copy_ref = make_button("Cell")
        self.copy_before = make_button("Before")
        self.copy_after = make_button("After")
        for b in (self.copy_ref, self.copy_before, self.copy_after):
            b.setStyleSheet("padding: 6px 4px;")
            b.setToolTip("Copy to clipboard")
        label = QLabel("Copy:")
        label.setObjectName("muted")
        row.addWidget(label, 0, 0)
        row.addWidget(self.copy_ref, 0, 1)
        row.addWidget(self.copy_before, 0, 2)
        row.addWidget(self.copy_after, 0, 3)
        layout.addLayout(row)
        clip = QGuiApplication.clipboard
        self.copy_ref.clicked.connect(lambda: self.change and clip().setText(
            self.change.cell or self.change.after_ref or self.change.before_ref))
        self.copy_before.clicked.connect(lambda: self.change and clip().setText(self.change.before))
        self.copy_after.clicked.connect(lambda: self.change and clip().setText(self.change.after))
        self.show_change(None)

    def show_change(self, change, empty_text="Select a change or a highlighted cell to see its details."):
        self.change = change
        for button in (self.copy_ref, self.copy_before, self.copy_after):
            button.setEnabled(change is not None)
        if change is None:
            self.view.setHtml(f"<p style='color:#6B7280'>{html.escape(empty_text)}</p>")
            return
        esc = html.escape
        box = ("<div style='background:#F3F4F6; border:1px solid #E5E7EB; padding:6px; "
               "font-family:Consolas,monospace;'>{}</div>")
        def value(text):
            return box.format(esc(text) if text else "<i style='color:#8A97A3'>(empty)</i>")
        refs = []
        if change.before_ref:
            refs.append(f"Before <b>{esc(change.before_ref)}</b>")
        if change.after_ref:
            refs.append(f"After <b>{esc(change.after_ref)}</b>")
        html_text = (f"<p>{type_badge_html(change.change_type)} &nbsp;<span style='color:#6B7280'>"
                     f"#{change.id} · {esc(change.kind)}</span></p>"
                     f"<table cellspacing='3'><tr><td style='color:#6B7280'>Worksheet</td><td><b>{esc(change.sheet)}</b></td></tr>")
        if refs:
            html_text += f"<tr><td style='color:#6B7280'>Cell</td><td>{' &nbsp;→&nbsp; '.join(refs)}</td></tr>"
        if change.row:
            html_text += f"<tr><td style='color:#6B7280'>Row</td><td>{change.row}</td></tr>"
        if change.column:
            name = f" · {esc(change.column_name)}" if change.column_name else ""
            idx = f" (#{change.col_index})" if change.col_index else ""
            html_text += f"<tr><td style='color:#6B7280'>Column</td><td>{esc(change.column)}{idx}{name}</td></tr>"
        html_text += (f"<tr><td style='color:#6B7280'>Status</td><td>{esc(change.status)}</td></tr></table>"
                      f"<p style='color:#6B7280'>Before</p>{value(change.before)}"
                      f"<p style='color:#6B7280'>After</p>{value(change.after)}")
        if change.note:
            html_text += f"<p><b>Note:</b> {esc(change.note)}</p>"
        html_text += f"<p style='color:#6B7280'>{esc(EXPLAIN.get(change.change_type, ''))}</p>"
        if change.scope in ("Row", "Column", "Sheet") and change.kind == "Cell":
            html_text += (f"<p style='color:#2F6FBF'>This cell belongs to a {change.scope.lower()} "
                          f"that exists on one side only.</p>")
        self.view.setHtml(html_text)
