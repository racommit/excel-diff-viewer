"""Results workspace: summary cards, viewer, change log and worksheet overview."""

from PyQt5.QtCore import QModelIndex, Qt, pyqtSignal
from PyQt5.QtGui import QGuiApplication, QKeySequence
from PyQt5.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QMenu, QSplitter, QTableView, QTableWidget, QTableWidgetItem, QTabWidget,
                             QVBoxLayout, QWidget)

from App.core.models import ChangeType as T
from App.ui.components import ChangeDetailPanel, StatCard, banner, make_button, show_banner
from App.ui.models_qt import CHANGE_ROLE, ChangeFilterProxy, ChangeTableModel
from App.ui.theme import ACCENT, fill_color, text_color
from App.ui.viewer import ComparisonViewer


class ChangeTable(QTableView):
    """Change log table with Ctrl+C / context-menu copy."""

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Copy):
            self.copy_selection()
        else:
            super().keyPressEvent(event)

    def selected_changes(self):
        rows = sorted({i.row() for i in self.selectionModel().selectedRows()} or
                      {i.row() for i in self.selectionModel().selectedIndexes()})
        return [self.model().index(r, 0).data(CHANGE_ROLE) for r in rows]

    def copy_selection(self):
        lines = ["\t".join(ChangeTableModel.HEADERS)]
        for c in self.selected_changes():
            lines.append("\t".join([c.sheet, c.cell, str(c.row or ""), ChangeTableModel.column_text(c),
                                    c.change_type, c.before, c.after, c.status]))
        QGuiApplication.clipboard().setText("\n".join(lines))

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos())
        if not index.isValid():
            return
        change = index.data(CHANGE_ROLE)
        menu = QMenu(self)
        clip = QGuiApplication.clipboard()
        menu.addAction("Copy cell reference", lambda: clip.setText(change.cell or change.after_ref or change.before_ref))
        menu.addAction("Copy Before value", lambda: clip.setText(change.before))
        menu.addAction("Copy After value", lambda: clip.setText(change.after))
        menu.addAction("Copy selected rows", self.copy_selection)
        menu.exec_(event.globalPos())


class ChangeLogTab(QWidget):
    openRequested = pyqtSignal(object)       # open in the viewer tab
    locateRequested = pyqtSignal(object)     # move the viewer, stay on this tab

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 8, 0, 0)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search sheet, cell, column or value…")
        self.search.setClearButtonEnabled(True)
        self.type = QComboBox()
        self.sheet = QComboBox()
        self.kind = QComboBox()
        self.kind.addItem("Cells + structure", "")
        self.kind.addItem("Cell changes", "Cell")
        self.kind.addItem("Structural changes", "Structure")
        self.count = QLabel("")
        self.count.setObjectName("muted")
        self.open_btn = make_button("Open in viewer", icon="open")
        for widget, stretch in ((self.search, 4), (self.type, 2), (self.sheet, 2), (self.kind, 2)):
            bar.addWidget(widget, stretch)
        bar.addWidget(self.count)
        bar.addWidget(self.open_btn)
        root.addLayout(bar)

        self.model = ChangeTableModel(self)
        self.proxy = ChangeFilterProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = ChangeTable()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setShowGrid(False)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        head = self.table.horizontalHeader()
        head.setStretchLastSection(True)
        for col, width in enumerate((110, 64, 56, 130, 165, 170, 170, 150)):
            head.resizeSection(col, width)
        self.detail = ChangeDetailPanel()
        self.detail.setMinimumWidth(270)
        self.detail.setMaximumWidth(380)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.table)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 1)
        root.addWidget(split, 1)

        self.search.textChanged.connect(lambda t: self._filter(text=t))
        self.type.currentIndexChanged.connect(lambda: self._filter(type_=self.type.currentData()))
        self.sheet.currentIndexChanged.connect(lambda: self._filter(sheet=self.sheet.currentData()))
        self.kind.currentIndexChanged.connect(lambda: self._filter(kind=self.kind.currentData()))
        self.table.selectionModel().currentRowChanged.connect(self._row_changed)
        self.table.doubleClicked.connect(lambda i: self.openRequested.emit(i.data(CHANGE_ROLE)))
        self.open_btn.clicked.connect(self._open_current)

    def set_result(self, result):
        self.model.set_changes(result.changes)
        self.type.blockSignals(True)
        self.sheet.blockSignals(True)
        self.type.clear()
        self.type.addItem("All change types", "")
        used = sorted({c.change_type for c in result.changes}, key=lambda t: T.ALL.index(t))
        for t in used:
            self.type.addItem(t, t)
        self.sheet.clear()
        self.sheet.addItem("All worksheets", "")
        for s in result.sheets:
            self.sheet.addItem(s.name, s.name)
        self.type.blockSignals(False)
        self.sheet.blockSignals(False)
        self.search.clear()
        self.kind.setCurrentIndex(0)
        self.proxy.set_filters(text="", type_="", sheet="", kind="")
        self.detail.show_change(None)
        self._update_count()
        self.table.sortByColumn(-1, Qt.AscendingOrder)

    def _filter(self, **kwargs):
        self.proxy.set_filters(**kwargs)
        self._update_count()

    def _update_count(self):
        self.count.setText(f"{self.proxy.rowCount():,} of {self.model.rowCount():,}")

    def current_change(self):
        index = self.table.currentIndex()
        return index.data(CHANGE_ROLE) if index.isValid() else None

    def _row_changed(self, current, _previous):
        change = current.data(CHANGE_ROLE) if current.isValid() else None
        self.detail.show_change(change)
        if change is not None:
            self.locateRequested.emit(change)

    def _open_current(self):
        change = self.current_change()
        if change is not None:
            self.openRequested.emit(change)

    def show_change(self, change):
        """Select a change in the table (used when the viewer selects a cell)."""
        for row in range(self.proxy.rowCount()):
            index = self.proxy.index(row, 0)
            if index.data(CHANGE_ROLE) is change:
                self.table.blockSignals(True)
                self.table.selectRow(row)
                self.table.blockSignals(False)
                self.table.scrollTo(index)
                self.detail.show_change(change)
                return


class SheetsTab(QWidget):
    openSheet = pyqtSignal(str)

    HEADERS = ["Worksheet", "Status", "Visibility", "Position", "Dimensions (rows × cols)", "Added",
               "Removed", "Modified", "Structural", "Rows +/−/↔", "Cols +/−/↔", "Total"]

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 8, 0, 0)
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(lambda r, c: self.openSheet.emit(self.table.item(r, 0).data(Qt.UserRole)))
        root.addWidget(self.table)
        hint = QLabel("Double-click a worksheet to open it in the viewer.")
        hint.setObjectName("muted")
        root.addWidget(hint)

    def set_result(self, result):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(result.sheets))
        for r, s in enumerate(result.sheets):
            name = s.name if not s.renamed else f"{s.name_before}  →  {s.name_after}"
            vis = s.visibility_after if s.visibility_before == s.visibility_after else \
                f"{s.visibility_before or '—'} → {s.visibility_after or '—'}"
            pos = f"{s.position_before or '—'} → {s.position_after or '—'}" \
                if s.position_before != s.position_after else str(s.position_after or s.position_before)
            values = [name, s.status_text, vis, pos, f"{s.dims_before or '—'}  →  {s.dims_after or '—'}",
                      s.counts.get(T.ADDED, 0), s.counts.get(T.REMOVED, 0),
                      s.counts.get(T.MODIFIED, 0) + s.counts.get(T.FORMULA, 0) + s.counts.get(T.FORMAT, 0),
                      s.structure_count, f"{s.rows_added} / {s.rows_removed} / {s.rows_moved}",
                      f"{s.cols_added} / {s.cols_removed} / {s.cols_moved}", s.total_changes]
            for c, value in enumerate(values):
                item = QTableWidgetItem()
                item.setData(Qt.DisplayRole, value)
                if c == 0:
                    item.setData(Qt.UserRole, s.name)
                if c >= 5:
                    item.setTextAlignment(Qt.AlignCenter)
                if c == 1:
                    tint = {"Added": T.ADDED, "Removed": T.REMOVED, "Modified": T.MODIFIED}.get(s.status)
                    if tint:
                        item.setBackground(fill_color(tint))
                        item.setForeground(text_color(tint))
                    elif s.renamed:
                        item.setBackground(fill_color("s"))
                        item.setForeground(text_color("s"))
                if c == len(values) - 1:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(r, c, item)
        for c in range(1, len(self.HEADERS)):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.setSortingEnabled(True)


class ResultsPage(QWidget):
    exportExcel = pyqtSignal()
    exportPdf = pyqtSignal()
    newComparison = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.result = None
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.title = QLabel("Comparison Results")
        self.title.setObjectName("pageTitle")
        self.sub = QLabel("")
        self.sub.setObjectName("pageSub")
        titles.addWidget(self.title)
        titles.addWidget(self.sub)
        head.addLayout(titles, 1)
        self.new_btn = make_button("New comparison", icon="plus")
        self.xlsx_btn = make_button("Export Excel", icon="download")
        self.pdf_btn = make_button("Export PDF", primary=True, icon="download")
        for b in (self.new_btn, self.xlsx_btn, self.pdf_btn):
            head.addWidget(b)
        root.addLayout(head)
        self.new_btn.clicked.connect(self.newComparison)
        self.xlsx_btn.clicked.connect(self.exportExcel)
        self.pdf_btn.clicked.connect(self.exportPdf)

        self.empty = QLabel("No comparison loaded yet.\nStart one under “New Comparison”, or open one "
                            "from “Comparison History”.")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setObjectName("muted")
        root.addWidget(self.empty, 1)

        self.body = QWidget()
        bv = QVBoxLayout(self.body)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(10)
        cards = QHBoxLayout()
        cards.setSpacing(10)
        # Keep the primary KPI row focused; secondary metrics live in a compact
        # summary line so the spreadsheet workspace gets more vertical room.
        spec = (("sheets", "Worksheets", ACCENT["info"]), ("total", "Total changes", ACCENT["info"]),
                ("added", "Added", ACCENT[T.ADDED]), ("removed", "Removed", ACCENT[T.REMOVED]))
        self.cards = {}
        for key, caption, color in spec:
            self.cards[key] = StatCard(caption, color)
            cards.addWidget(self.cards[key], 1)
        bv.addLayout(cards)
        self.secondary_summary = QLabel("")
        self.secondary_summary.setObjectName("muted")
        self.secondary_summary.setStyleSheet("padding: 2px 3px; font-size: 9pt;")
        bv.addWidget(self.secondary_summary)
        self.top_label = QLabel("")
        self.top_label.setObjectName("muted")
        bv.addWidget(self.top_label)
        self.warn = banner("warn")
        bv.addWidget(self.warn)

        self.tabs = QTabWidget()
        self.viewer = ComparisonViewer()
        self.log = ChangeLogTab()
        self.sheets = SheetsTab()
        self.tabs.addTab(self.viewer, "Comparison Viewer")
        self.tabs.addTab(self.log, "Change Log")
        self.tabs.addTab(self.sheets, "Worksheets")
        bv.addWidget(self.tabs, 1)
        root.addWidget(self.body, 1)
        self.body.hide()
        for b in (self.xlsx_btn, self.pdf_btn):
            b.setEnabled(False)

        self.log.openRequested.connect(self.open_in_viewer)
        self.log.locateRequested.connect(self.viewer.open_change)
        self.viewer.changeSelected.connect(self.log.show_change)
        self.sheets.openSheet.connect(self.open_sheet)

    def set_result(self, result):
        self.result = result
        self.empty.hide()
        self.body.show()
        for b in (self.xlsx_btn, self.pdf_btn):
            b.setEnabled(True)
        s = result.summary
        self.title.setText(f"{result.before.name}  →  {result.after.name}")
        origin = "Loaded from history · " if result.from_history else ""
        self.sub.setText(f"{origin}{result.id} · {result.created} · {result.duration:.2f}s · {result.status}")
        self.cards["sheets"].set(s["sheets_compared"], f"{s['sheets_changed']} with changes")
        self.cards["total"].set(s["total_changes"], f"{s['cell_changes']:,} cell · {s['structural']:,} structural")
        self.cards["added"].set(s["added"])
        self.cards["removed"].set(s["removed"])
        self.secondary_summary.setText(
            f"Modified  {s['modified']:,}     ·     Formula  {s['formula']:,}     ·     "
            f"Formatting  {s['formatting']:,}     ·     Unchanged  {s['unchanged']:,}     ·     "
            f"Structural  {s['structural']:,}"
        )
        top = s.get("top_sheets") or []
        self.top_label.setText("Most changed worksheets: " + ", ".join(f"{n} ({c:,})" for n, c in top)
                               if top else "No differences were detected.")
        show_banner(self.warn, "warn", "⚠ " + "  ·  ".join(result.warnings) if result.warnings else "")
        self.viewer.set_result(result)
        self.log.set_result(result)
        self.sheets.set_result(result)
        self.tabs.setCurrentIndex(0)

    def open_in_viewer(self, change):
        self.tabs.setCurrentWidget(self.viewer)
        self.viewer.open_change(change)

    def open_sheet(self, name):
        self.tabs.setCurrentWidget(self.viewer)
        names = [s.name for s in self.result.sheets]
        if name in names:
            self.viewer.sheet_list.setCurrentRow(names.index(name))
