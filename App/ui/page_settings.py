"""Settings page with focused categories and a compact, persistent action bar."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from App.ui.components import banner, make_button, show_banner


class SettingsPage(QWidget):
    saved = pyqtSignal()
    clearHistory = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.settings = settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 22, 28, 18)
        outer.setSpacing(10)

        title = QLabel("Settings")
        title.setObjectName("pageTitle")
        sub = QLabel("Configure comparison behaviour, report output, and local history.")
        sub.setObjectName("pageSub")
        outer.addWidget(title)
        outer.addWidget(sub)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        outer.addWidget(self.tabs, 1)

        def page():
            host = QWidget()
            host.setObjectName("page")
            box = QVBoxLayout(host)
            box.setContentsMargins(4, 14, 4, 8)
            box.setSpacing(12)
            return host, box

        def check(text, tip=""):
            item = QCheckBox(text)
            item.setToolTip(tip)
            return item

        # Comparison rules
        comparison, cv = page()
        self.ws = check("Ignore leading, trailing, and repeated whitespace")
        self.case = check("Use case-sensitive text comparison")
        self.empty = check('Treat empty text ("") as an empty cell')
        self.dates = check("Normalise dates (date equals midnight datetime)")
        self.numtext = check('Treat numeric text and numbers as equal ("1" = 1)')
        self.exact = check("Compare numbers exactly (disable precision rounding)")
        self.precision = QSpinBox()
        self.precision.setRange(0, 15)
        group = QGroupBox("Value normalisation")
        form = QFormLayout(group)
        form.setContentsMargins(18, 22, 18, 16)
        form.setVerticalSpacing(11)
        for item in (self.ws, self.case, self.empty, self.dates, self.numtext, self.exact):
            form.addRow(item)
        form.addRow("Numeric precision", self.precision)
        self.exact.toggled.connect(lambda checked: self.precision.setEnabled(not checked))
        cv.addWidget(group)
        note = QLabel("These rules affect how values are compared. They never modify either source workbook.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        cv.addWidget(note)
        cv.addStretch(1)
        self.tabs.addTab(comparison, "Comparison")

        # Structure
        structure, sv = page()
        self.fmt = check("Compare cell formatting (font, fill, number format, alignment)")
        self.unchanged = check("Record every unchanged cell (creates larger logs)")
        self.detail = check("List every cell in added or removed rows and columns")
        self.renames = check("Detect renamed worksheets by content")
        self.header = QSpinBox()
        self.header.setRange(0, 1000)
        self.header.setSpecialValueText("Auto (first row of text)")
        self.thresh = QDoubleSpinBox()
        self.thresh.setRange(0.1, 1.0)
        self.thresh.setSingleStep(0.05)
        self.thresh.setDecimals(2)
        group = QGroupBox("Worksheet and structural detection")
        form = QFormLayout(group)
        form.setContentsMargins(18, 22, 18, 16)
        form.setVerticalSpacing(11)
        for item in (self.fmt, self.unchanged, self.detail, self.renames):
            form.addRow(item)
        form.addRow("Header row", self.header)
        form.addRow("Rename similarity threshold", self.thresh)
        sv.addWidget(group)
        hint = QLabel("A higher similarity threshold is stricter when matching renamed worksheets.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        sv.addWidget(hint)
        sv.addStretch(1)
        self.tabs.addTab(structure, "Structure")

        # Export
        export, ev = page()
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Ask every time")
        browse = make_button("Browse…", icon="folder")
        browse.clicked.connect(self._pick_folder)
        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(browse)
        self.report_title = QLineEdit()
        self.prepared = QLineEdit()
        self.pdf_rows = QSpinBox()
        self.pdf_rows.setRange(100, 50000)
        self.pdf_rows.setSingleStep(500)
        group = QGroupBox("Report defaults")
        form = QFormLayout(group)
        form.setContentsMargins(18, 22, 18, 16)
        form.setVerticalSpacing(13)
        form.addRow("Default export folder", folder_row)
        form.addRow("Report title", self.report_title)
        form.addRow("Prepared by", self.prepared)
        form.addRow("Maximum PDF records", self.pdf_rows)
        ev.addWidget(group)
        hint = QLabel("The export dialog can still be used to choose a different location for each report.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        ev.addWidget(hint)
        ev.addStretch(1)
        self.tabs.addTab(export, "Export")

        # History
        history, hv = page()
        self.store = check("Keep comparison history (summaries and change records only)")
        self.limit = QSpinBox()
        self.limit.setRange(10, 2000)
        self.limit.setSingleStep(10)
        group = QGroupBox("History retention")
        form = QFormLayout(group)
        form.setContentsMargins(18, 22, 18, 16)
        form.setVerticalSpacing(13)
        form.addRow(self.store)
        form.addRow("Entries to keep", self.limit)
        hv.addWidget(group)
        clear_group = QGroupBox("Maintenance")
        clear_layout = QVBoxLayout(clear_group)
        clear_layout.setContentsMargins(18, 22, 18, 16)
        clear_layout.setSpacing(8)
        clear_hint = QLabel("Permanently remove all saved comparison history from this device.")
        clear_hint.setObjectName("muted")
        clear_hint.setWordWrap(True)
        clear = make_button("Clear history…")
        clear.clicked.connect(self.clearHistory)
        clear_layout.addWidget(clear_hint)
        clear_layout.addWidget(clear, 0)
        hv.addWidget(clear_group)
        hv.addStretch(1)
        self.tabs.addTab(history, "History")

        # Persistent actions, separated from the scrollable/tab content.
        footer = QHBoxLayout()
        self.msg = banner("ok")
        save = make_button("Save settings", primary=True, icon="check")
        reset = make_button("Reset to defaults")
        save.clicked.connect(self.save)
        reset.clicked.connect(self.reset)
        footer.addWidget(self.msg, 1)
        footer.addWidget(reset)
        footer.addWidget(save)
        outer.addLayout(footer)
        self.load()

    def _pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Default export folder", self.folder.text())
        if path:
            self.folder.setText(path)

    def load(self):
        c, e, h = self.settings.compare, self.settings.export, self.settings.history
        self.ws.setChecked(c.ignore_whitespace)
        self.case.setChecked(c.case_sensitive)
        self.empty.setChecked(c.empty_string_as_empty)
        self.dates.setChecked(c.normalize_dates)
        self.numtext.setChecked(c.numeric_text_equal)
        self.exact.setChecked(c.numeric_precision < 0)
        self.precision.setValue(max(c.numeric_precision, 0) if c.numeric_precision >= 0 else 9)
        self.precision.setEnabled(c.numeric_precision >= 0)
        self.fmt.setChecked(c.compare_formatting)
        self.unchanged.setChecked(c.include_unchanged)
        self.detail.setChecked(c.detail_structural_cells)
        self.renames.setChecked(c.detect_sheet_renames)
        self.header.setValue(c.header_row)
        self.thresh.setValue(c.rename_threshold)
        self.folder.setText(e.export_dir)
        self.report_title.setText(e.report_title)
        self.prepared.setText(e.prepared_by)
        self.pdf_rows.setValue(e.pdf_max_rows)
        self.store.setChecked(h.store)
        self.limit.setValue(h.limit)

    def save(self):
        c, e, h = self.settings.compare, self.settings.export, self.settings.history
        c.ignore_whitespace, c.case_sensitive = self.ws.isChecked(), self.case.isChecked()
        c.empty_string_as_empty, c.normalize_dates = self.empty.isChecked(), self.dates.isChecked()
        c.numeric_text_equal = self.numtext.isChecked()
        c.numeric_precision = -1 if self.exact.isChecked() else self.precision.value()
        c.compare_formatting, c.include_unchanged = self.fmt.isChecked(), self.unchanged.isChecked()
        c.detail_structural_cells, c.detect_sheet_renames = self.detail.isChecked(), self.renames.isChecked()
        c.header_row, c.rename_threshold = self.header.value(), round(self.thresh.value(), 2)
        e.export_dir, e.report_title = self.folder.text().strip(), self.report_title.text().strip() or "Excel Comparison Report"
        e.prepared_by, e.pdf_max_rows = self.prepared.text().strip(), self.pdf_rows.value()
        h.store, h.limit = self.store.isChecked(), self.limit.value()
        self.settings.save()
        show_banner(self.msg, "ok", "Settings saved successfully.")
        self.saved.emit()

    def reset(self):
        self.settings.reset()
        self.load()
        self.settings.save()
        show_banner(self.msg, "ok", "Default settings restored.")
        self.saved.emit()
