"""Side-by-side Before / After viewer with change navigation."""

import re

from openpyxl.utils import column_index_from_string
from PyQt5.QtCore import QItemSelectionModel, Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QSplitter, QStackedWidget, QTableView, QVBoxLayout, QWidget)

from App.core.models import ChangeType as T
from App.core.normalizer import display_value
from App.ui.components import ChangeDetailPanel, make_button
from App.ui.models_qt import GridModel
from App.ui.theme import ACCENT, fill_color

ORDERS = ("By position", "By column", "By type")
_TYPE_RANK = {t: i for i, t in enumerate(T.ALL)}


class GridView(QTableView):
    def __init__(self, model):
        super().__init__()
        self.setModel(model)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.horizontalHeader().setDefaultSectionSize(104)
        self.verticalHeader().setDefaultSectionSize(24)
        self.setObjectName("grid")
        self.setShowGrid(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.ElideRight)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)


class ComparisonViewer(QWidget):
    changeSelected = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = None
        self.sheet = None
        self.by_sheet = {}
        self.cell_changes = {}
        self.nav = []
        self.nav_pos = -1
        self._syncing = False
        self._search_cache = (None, [])
        self._build()

    # ------------------------------------------------------------------ layout
    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 8, 0, 0)
        split = QSplitter(Qt.Horizontal)
        root.addWidget(split)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Worksheets")
        title.setObjectName("section")
        lv.addWidget(title)
        self.sheet_list = QListWidget()
        self.sheet_list.currentRowChanged.connect(self._sheet_chosen)
        lv.addWidget(self.sheet_list, 1)
        left.setMinimumWidth(145)
        left.setMaximumWidth(195)
        split.addWidget(left)

        mid = QWidget()
        mv = QVBoxLayout(mid)
        mv.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find B12 or value…")
        self.search.setMinimumWidth(175)
        self.search.setToolTip("Cell reference (B12) or text. Enter = next match")
        self.search.setClearButtonEnabled(True)
        self.search.returnPressed.connect(lambda: self._search_next(1))
        self.search_info = QLabel("")
        self.search_info.setObjectName("muted")
        self.type_filter = QComboBox()
        self.type_filter.addItem("All types", "")
        for t in (T.ADDED, T.REMOVED, T.MODIFIED, T.FORMULA, T.FORMAT):
            self.type_filter.addItem(t, t)
        self.type_filter.currentIndexChanged.connect(self._refresh_marks)
        self.order = QComboBox()
        self.order.addItems(ORDERS)
        self.order.currentIndexChanged.connect(self._refresh_marks)
        self.prev_btn = make_button("Prev", icon="prev")
        self.next_btn = make_button("Next", icon="next")
        self.prev_btn.clicked.connect(lambda: self._step(-1))
        self.next_btn.clicked.connect(lambda: self._step(1))
        self.counter = QLabel("0 / 0")
        self.counter.setObjectName("muted")
        self.counter.setMinimumWidth(70)
        self.counter.setAlignment(Qt.AlignCenter)
        bar.addWidget(self.search, 3)
        bar.addWidget(self.search_info)
        bar.addWidget(self.type_filter, 2)
        bar.addWidget(self.order, 2)
        bar.addWidget(self.prev_btn)
        bar.addWidget(self.counter)
        bar.addWidget(self.next_btn)
        mv.addLayout(bar)

        self.stack = QStackedWidget()
        grids = QSplitter(Qt.Horizontal)
        self.before_model, self.after_model = GridModel("before"), GridModel("after")
        self.before_view, self.after_view = GridView(self.before_model), GridView(self.after_model)
        self.before_title, self.after_title = QLabel(), QLabel()
        for title, view, color in ((self.before_title, self.before_view, "#A12B2B"),
                                   (self.after_title, self.after_view, "#1E6B3A")):
            box = QWidget()
            bv = QVBoxLayout(box)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(4)
            title.setStyleSheet(f"font-weight:700; color:{color};")
            bv.addWidget(title)
            bv.addWidget(view, 1)
            grids.addWidget(box)
        self.stack.addWidget(grids)
        self.placeholder = QLabel("The side-by-side grid is not available for comparisons loaded from "
                                  "history because workbooks are never stored.\n"
                                  "The change records and details are still available; "
                                  "run the comparison again to use the grid.")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setObjectName("muted")
        self.placeholder.setWordWrap(True)
        self.stack.addWidget(self.placeholder)
        mv.addWidget(self.stack, 1)
        legend = QHBoxLayout()
        for text, key in (("Added", T.ADDED), ("Removed", T.REMOVED), ("Modified", T.MODIFIED),
                          ("Formula", T.FORMULA), ("Formatting", T.FORMAT), ("Structure", "s")):
            chip = QLabel(f"  {text}  ")
            chip.setStyleSheet(f"background:{fill_color(key).name()}; border-radius:4px; font-size:8pt;")
            legend.addWidget(chip)
        gap = QLabel("  Hatched = no counterpart  ")
        gap.setStyleSheet("background:#E3E8ED; border-radius:4px; font-size:8pt;")
        legend.addWidget(gap)
        legend.addStretch(1)
        mv.addLayout(legend)
        split.addWidget(mid)

        self.detail = ChangeDetailPanel()
        self.detail.setMinimumWidth(220)
        self.detail.setMaximumWidth(300)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 0)
        split.setSizes([170, 1, 260])

        for a, b in ((self.before_view, self.after_view), (self.after_view, self.before_view)):
            a.selectionModel().currentChanged.connect(lambda cur, _, src=a, dst=b: self._current(src, dst, cur))
            a.horizontalScrollBar().valueChanged.connect(lambda v, dst=b: self._scroll(dst.horizontalScrollBar(), v))
            a.verticalScrollBar().valueChanged.connect(lambda v, dst=b: self._scroll(dst.verticalScrollBar(), v))
        self._update_nav_buttons()

    # ------------------------------------------------------------------ data
    def set_result(self, result):
        self.result = result
        self.by_sheet = {}
        for change in result.changes:
            self.by_sheet.setdefault(change.sheet, []).append(change)
        self.sheet_list.blockSignals(True)
        self.sheet_list.clear()
        for sheet in result.sheets:
            count = sheet.total_changes
            item = QListWidgetItem(f"{sheet.name}\n{count} · {sheet.status_text}")
            item.setToolTip(f"{sheet.name}: {sheet.status_text} ({count} change{'s' if count != 1 else ''})")
            tint = {"Added": T.ADDED, "Removed": T.REMOVED, "Modified": T.MODIFIED}.get(sheet.status)
            item.setData(Qt.DecorationRole, None)
            if tint:
                item.setBackground(fill_color(tint))
            self.sheet_list.addItem(item)
        self.sheet_list.blockSignals(False)
        self.stack.setCurrentIndex(1 if result.from_history else 0)
        self.before_title.setText(f"BEFORE · {result.before.name}")
        self.after_title.setText(f"AFTER · {result.after.name}")
        self.search.clear()
        self.search_info.clear()
        self.detail.show_change(None)
        if result.sheets:
            first = next((i for i, s in enumerate(result.sheets) if s.total_changes), 0)
            self.sheet_list.setCurrentRow(first)
        else:
            self._load_sheet(None)

    def _sheet_chosen(self, row):
        if self.result and 0 <= row < len(self.result.sheets):
            self._load_sheet(self.result.sheets[row])

    def _load_sheet(self, sheet):
        self.sheet = sheet
        self._search_cache = (None, [])
        if sheet is None or self.result.from_history:
            self.cell_changes, self.nav = {}, []
            self.before_model.load(None, [], [], {})
            self.after_model.load(None, [], [], {})
            self._build_nav()
            return
        self.row_disp = ({}, {})
        self.col_disp = ({}, {})
        for k, (b, a, _) in enumerate(sheet.row_entries):
            if b is not None:
                self.row_disp[0][b] = k
            if a is not None:
                self.row_disp[1][a] = k
        for k, (b, a, _) in enumerate(sheet.col_entries):
            if b is not None:
                self.col_disp[0][b] = k
            if a is not None:
                self.col_disp[1][a] = k
        self._refresh_marks()

    def _refresh_marks(self, *_):
        sheet = self.sheet
        if sheet is None or self.result is None:
            return
        wanted = self.type_filter.currentData()
        marks, self.cell_changes = {}, {}
        for change in self.by_sheet.get(sheet.name, []):
            if change.kind == "Cell" and change.nav_row >= 0 and change.nav_col >= 0:
                key = (change.nav_row, change.nav_col)
                self.cell_changes.setdefault(key, change)
                if not wanted or change.change_type == wanted:
                    marks[key] = change.change_type
        if not self.result.from_history:
            bdata = self.result.before_data.get(sheet.name_before)
            adata = self.result.after_data.get(sheet.name_after)
            self.before_model.load(bdata, sheet.row_entries, sheet.col_entries, marks)
            self.after_model.load(adata, sheet.row_entries, sheet.col_entries, marks)
        self._build_nav()

    def _build_nav(self):
        wanted = self.type_filter.currentData()
        items = [c for c in self.by_sheet.get(self.sheet.name, []) if self.sheet and
                 (not wanted or c.change_type == wanted)] if self.sheet else []
        order = self.order.currentIndex()
        big = 10 ** 9
        def pos(c):
            return (c.nav_row if c.nav_row >= 0 else big, c.nav_col if c.nav_col >= 0 else big)
        if order == 0:
            key = lambda c: (*pos(c), c.id)
        elif order == 1:
            key = lambda c: (pos(c)[1], pos(c)[0], c.id)
        else:
            key = lambda c: (_TYPE_RANK.get(c.change_type, 99), *pos(c), c.id)
        self.nav = sorted(items, key=key)
        self.nav_pos = -1
        self._update_nav_buttons()

    def _update_nav_buttons(self):
        total = len(self.nav)
        self.counter.setText(f"{self.nav_pos + 1 if self.nav_pos >= 0 else '–'} / {total}")
        self.prev_btn.setEnabled(total > 0)
        self.next_btn.setEnabled(total > 0)

    # ------------------------------------------------------------------ navigation
    def _step(self, delta):
        if not self.nav:
            return
        self.nav_pos = (self.nav_pos + delta) % len(self.nav) if self.nav_pos >= 0 else \
            (0 if delta > 0 else len(self.nav) - 1)
        self._go(self.nav[self.nav_pos])

    def open_change(self, change):
        """Jump to a change coming from the change log."""
        if self.result is None:
            return
        names = [s.name for s in self.result.sheets]
        if change.sheet in names and (self.sheet is None or self.sheet.name != change.sheet):
            self.sheet_list.setCurrentRow(names.index(change.sheet))
        if self.type_filter.currentData() and change.change_type != self.type_filter.currentData():
            self.type_filter.setCurrentIndex(0)
        if change in self.nav:
            self.nav_pos = self.nav.index(change)
        self._go(change)

    def _go(self, change):
        self.detail.show_change(change)
        self._update_nav_buttons()
        if self.result.from_history or not self.before_model.rows:
            return
        rows, cols = self.before_model.rowCount(), self.before_model.columnCount()
        r = change.nav_row if 0 <= change.nav_row < rows else 0
        c = change.nav_col if 0 <= change.nav_col < cols else 0
        self._focus(r, c)

    def _focus(self, r, c):
        index = self.after_view.model().index(r, c)
        self.after_view.setCurrentIndex(index)         # mirrored to the Before grid
        self.after_view.scrollTo(index, QAbstractItemView.PositionAtCenter)
        self.before_view.scrollTo(self.before_view.model().index(r, c), QAbstractItemView.PositionAtCenter)

    def _current(self, src, dst, current):
        if self._syncing or not current.isValid():
            return
        self._syncing = True
        try:
            dst.setCurrentIndex(dst.model().index(current.row(), current.column()))
        finally:
            self._syncing = False
        change = self.cell_changes.get((current.row(), current.column()))
        if change is not None:
            self.detail.show_change(change)
            if change in self.nav:
                self.nav_pos = self.nav.index(change)
                self._update_nav_buttons()
            self.changeSelected.emit(change)
        else:
            self.detail.show_change(None, self._describe_cell(current.row(), current.column()))

    def _scroll(self, bar, value):
        if self._syncing:
            return
        self._syncing = True
        try:
            bar.setValue(value)
        finally:
            self._syncing = False

    def _describe_cell(self, r, c):
        def text(model):
            _, _, cell = model._cell(model.index(r, c))
            return display_value(cell.value) if cell is not None and cell.value is not None else \
                (cell.formula if cell is not None and cell.formula else "(empty)")
        b = self.before_model.rows[r][0], self.before_model.cols[c][0]
        a = self.after_model.rows[r][1], self.after_model.cols[c][1]
        from App.core.normalizer import column_letter
        ref = lambda x: f"{column_letter(x[1])}{x[0]}" if x[0] and x[1] else "—"
        return f"No change recorded here.  Before {ref(b)}: {text(self.before_model)}   After {ref(a)}: {text(self.after_model)}"

    # ------------------------------------------------------------------ search
    def _find(self, query):
        if self._search_cache[0] == query:
            return self._search_cache[1]
        hits = set()
        m = re.fullmatch(r"([A-Za-z]{1,3})(\d+)", query)
        if m:
            try:
                col, row = column_index_from_string(m.group(1).upper()), int(m.group(2))
            except ValueError:
                col = row = 0
            for side in (1, 0):
                r, c = self.row_disp[side].get(row), self.col_disp[side].get(col)
                if r is not None and c is not None:
                    hits.add((r, c))
        if not hits:
            needle = query.casefold()
            for side, data in ((0, self.before_model.sheet), (1, self.after_model.sheet)):
                if data is None:
                    continue
                for row, cells in data.cells.items():
                    for col, cell in cells.items():
                        text = display_value(cell.value) if cell.value is not None else (cell.formula or "")
                        if needle in text.casefold() or (cell.formula and needle in cell.formula.casefold()):
                            hits.add((self.row_disp[side][row], self.col_disp[side][col]))
        ordered = sorted(hits)
        self._search_cache = (query, ordered)
        return ordered

    def _search_next(self, step):
        if self.sheet is None or self.result.from_history:
            return
        query = self.search.text().strip()
        if not query:
            return
        hits = self._find(query)
        if not hits:
            self.search_info.setText("No match")
            return
        cur = self.after_view.currentIndex()
        here = (cur.row(), cur.column()) if cur.isValid() else (-1, -1)
        later = [h for h in hits if h > here] if step > 0 else [h for h in hits if h < here][::-1]
        target = (later or (hits if step > 0 else hits[::-1]))[0]
        self.search_info.setText(f"{hits.index(target) + 1} of {len(hits)}")
        self._focus(*target)
