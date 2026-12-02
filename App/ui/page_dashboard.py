"""Dashboard: totals, recent activity and a quick action."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from App.ui.components import StatCard, make_button
from App.ui.theme import ACCENT


class DashboardPage(QWidget):
    newComparison = pyqtSignal()
    openComparison = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Excel Compare & Change Tracking")
        title.setObjectName("pageTitle")
        sub = QLabel("Compare two versions of a workbook and document every change.")
        sub.setObjectName("pageSub")
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles, 1)
        button = make_button("New comparison", primary=True, icon="plus")
        button.clicked.connect(self.newComparison)
        head.addWidget(button)
        root.addLayout(head)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.total = StatCard("Comparisons run", ACCENT["info"])
        self.changes = StatCard("Changes detected (all time)", ACCENT["structure"])
        self.last = StatCard("Latest comparison", "#2E9E5B")
        for c in (self.total, self.changes, self.last):
            cards.addWidget(c, 1)
        root.addLayout(cards)

        section = QLabel("Recent activity")
        section.setObjectName("section")
        root.addWidget(section)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Date", "Before", "After", "Changes", "Status"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(lambda r, c: self.openComparison.emit(self.table.item(r, 0).data(Qt.UserRole)))
        root.addWidget(self.table, 1)
        self.empty = QLabel("No comparisons yet. Click “New comparison” to begin.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty)
        self.empty.setMinimumHeight(160)
        root.addStretch(1)

    def refresh(self, entries):
        self.total.set(len(entries))
        self.changes.set(sum(e.get("total_changes", 0) for e in entries))
        self.last.set(entries[0]["created"][:10] if entries else "—",
                      f"{entries[0]['before']} → {entries[0]['after']}" if entries else "")
        recent = entries[:8]
        self.table.setRowCount(len(recent))
        for r, e in enumerate(recent):
            for c, v in enumerate((e["created"], e["before"], e["after"], f"{e['total_changes']:,}", e["status"])):
                item = QTableWidgetItem(str(v))
                if c == 0:
                    item.setData(Qt.UserRole, e["id"])
                self.table.setItem(r, c, item)
        self.table.setVisible(bool(recent))
        self.empty.setVisible(not recent)
