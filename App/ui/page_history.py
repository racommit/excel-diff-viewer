"""Comparison history."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from App.ui.components import make_button


class HistoryPage(QWidget):
    openRequested = pyqtSignal(str)
    exportRequested = pyqtSignal(str, str)      # id, "xlsx" | "pdf"
    deleteRequested = pyqtSignal(str)
    clearRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(12)
        title = QLabel("Comparison History")
        title.setObjectName("pageTitle")
        sub = QLabel("Summaries and change records of earlier comparisons. The workbooks themselves are never stored.")
        sub.setObjectName("pageSub")
        root.addWidget(title)
        root.addWidget(sub)
        bar = QHBoxLayout()
        self.open_btn = make_button("Open", primary=True, icon="open")
        self.xlsx_btn = make_button("Export Excel", icon="download")
        self.pdf_btn = make_button("Export PDF", icon="download")
        self.del_btn = make_button("Delete", icon="trash")
        self.clear_btn = make_button("Clear all")
        for b in (self.open_btn, self.xlsx_btn, self.pdf_btn, self.del_btn):
            bar.addWidget(b)
        bar.addStretch(1)
        bar.addWidget(self.clear_btn)
        root.addLayout(bar)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Comparison ID", "Date", "Original (Before)", "Updated (After)",
                                              "Sheets", "Changes", "Status"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        root.addWidget(self.table, 1)
        self.empty = QLabel("History is empty.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty)
        self.table.cellDoubleClicked.connect(lambda *_: self._emit(self.openRequested))
        self.open_btn.clicked.connect(lambda: self._emit(self.openRequested))
        self.xlsx_btn.clicked.connect(lambda: self._export("xlsx"))
        self.pdf_btn.clicked.connect(lambda: self._export("pdf"))
        self.del_btn.clicked.connect(lambda: self._emit(self.deleteRequested))
        self.clear_btn.clicked.connect(self.clearRequested)
        self.table.itemSelectionChanged.connect(self._buttons)

    def current_id(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        return item.text() if item else None

    def _emit(self, signal):
        cid = self.current_id()
        if cid:
            signal.emit(cid)

    def _export(self, kind):
        cid = self.current_id()
        if cid:
            self.exportRequested.emit(cid, kind)

    def _buttons(self):
        on = self.current_id() is not None
        for b in (self.open_btn, self.xlsx_btn, self.pdf_btn, self.del_btn):
            b.setEnabled(on)

    def refresh(self, entries):
        self.table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            for c, v in enumerate((e["id"], e["created"], e["before"], e["after"], e.get("sheets", ""),
                                   f"{e['total_changes']:,}", e["status"])):
                self.table.setItem(r, c, QTableWidgetItem(str(v)))
        self.table.setVisible(bool(entries))
        self.empty.setVisible(not entries)
        self.clear_btn.setEnabled(bool(entries))
        self._buttons()
