"""Qt table models. They are virtual, so very large change logs and sheets stay responsive."""

from PyQt5.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, QVariant
from PyQt5.QtGui import QBrush, QColor, QFont

from App.core.change_detector import shown
from App.core.models import ChangeType as T
from App.core.normalizer import column_letter, display_value
from App.ui.theme import fill_color, text_color

SORT_ROLE = Qt.UserRole + 1
CHANGE_ROLE = Qt.UserRole + 2


class ChangeTableModel(QAbstractTableModel):
    HEADERS = ["Sheet", "Cell", "Row", "Column", "Change Type", "Before", "After", "Status"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.changes = []

    def set_changes(self, changes):
        self.beginResetModel()
        self.changes = list(changes)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.changes)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.HEADERS[section]
        return QVariant()

    @staticmethod
    def column_text(c):
        if c.kind == "Structure" and not c.column:
            return ""
        return f"{c.column} · {c.column_name}" if c.column_name else c.column

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return QVariant()
        c, col = self.changes[index.row()], index.column()
        if role == CHANGE_ROLE:
            return c
        if role in (Qt.DisplayRole, SORT_ROLE, Qt.ToolTipRole):
            if role == Qt.ToolTipRole and col not in (5, 6, 7):
                return QVariant()
            values = [c.sheet, c.cell or (c.after_ref or c.before_ref), c.row or "", self.column_text(c),
                      c.change_type, c.before, c.after, c.status]
            value = values[col]
            if role == SORT_ROLE:
                if col == 2:
                    return int(value) if value != "" else -1
                return str(value).casefold()
            return str(value)[:300] if role == Qt.DisplayRole else str(value)
        if role == Qt.BackgroundRole and col == 4:
            return QBrush(fill_color(c.change_type))
        if role == Qt.ForegroundRole and col == 4:
            return QBrush(text_color(c.change_type))
        if role == Qt.FontRole and col in (1, 4):
            font = QFont()
            font.setBold(True)
            return font
        if role == Qt.TextAlignmentRole and col == 2:
            return int(Qt.AlignCenter)
        return QVariant()


class ChangeFilterProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSortRole(SORT_ROLE)
        self.text = ""
        self.type = ""
        self.sheet = ""
        self.kind = ""

    def set_filters(self, text=None, type_=None, sheet=None, kind=None):
        if text is not None:
            self.text = text.strip().casefold()
        if type_ is not None:
            self.type = type_
        if sheet is not None:
            self.sheet = sheet
        if kind is not None:
            self.kind = kind
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        c = self.sourceModel().changes[row]
        if self.type and c.change_type != self.type:
            return False
        if self.sheet and c.sheet != self.sheet:
            return False
        if self.kind and c.kind != self.kind:
            return False
        if self.text:
            hay = " ".join((c.sheet, c.cell, c.before_ref, c.after_ref, c.column, c.column_name, c.before,
                            c.after, c.change_type, c.note)).casefold()
            return self.text in hay
        return True


class GridModel(QAbstractTableModel):
    """One side (Before or After) of the aligned side-by-side viewer."""

    GAP = QColor("#E3E8ED")
    ROW_TINT = {"added": "#F2FAF4", "removed": "#FEF4F4", "moved": "#F0F6FD"}

    def __init__(self, side, parent=None):
        super().__init__(parent)
        self.side = 0 if side == "before" else 1
        self.sheet = None
        self.rows, self.cols, self.marks = [], [], {}
        self.hot = None                      # (row, col) of the selected change

    def load(self, sheet, rows, cols, marks):
        self.beginResetModel()
        self.sheet, self.rows, self.cols, self.marks = sheet, rows, cols, marks
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.cols)

    def _cell(self, index):
        r, c = self.rows[index.row()][self.side], self.cols[index.column()][self.side]
        if r is None or c is None or self.sheet is None:
            return r, c, None
        return r, c, self.sheet.cells.get(r, {}).get(c)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                c = self.cols[section][self.side]
                return column_letter(c) if c else "—"
            r = self.rows[section][self.side]
            return str(r) if r else "—"
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignCenter)
        return QVariant()

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return QVariant()
        r, c, cell = self._cell(index)
        if role == Qt.DisplayRole:
            if cell is None:
                return ""
            return display_value(cell.value) if cell.value is not None else (cell.formula or "")
        if role == Qt.ToolTipRole and cell is not None:
            return (f"{column_letter(c)}{r}\n" + (f"Formula: {cell.formula}\n" if cell.formula else "")
                    + f"Value: {display_value(cell.value)}")
        if role == Qt.FontRole and cell is not None and cell.formula:
            font = QFont()
            font.setItalic(True)
            return font
        if role == Qt.BackgroundRole:
            if r is None or c is None:
                return QBrush(self.GAP, Qt.BDiagPattern)
            mark = self.marks.get((index.row(), index.column()))
            if mark:
                return QBrush(fill_color(mark))
            status = self.rows[index.row()][2]
            if status in self.ROW_TINT:
                return QBrush(QColor(self.ROW_TINT[status]))
            status = self.cols[index.column()][2]
            if status in self.ROW_TINT:
                return QBrush(QColor(self.ROW_TINT[status]))
            return QVariant()
        if role == Qt.ForegroundRole:
            mark = self.marks.get((index.row(), index.column()))
            if mark:
                return QBrush(text_color(mark))
        return QVariant()
