"""Colours and the application style sheet."""

from PyQt5.QtGui import QColor

from App.core.models import ChangeType as T
from App.output.report_generator import COLORS, STRUCTURE_COLOR

C = {
    "bg": "#F7F8FA", "panel": "#FFFFFF", "text": "#111827", "muted": "#6B7280", "subtle": "#9CA3AF",
    "line": "#E5E7EB", "line_soft": "#F1F3F5", "accent": "#4F46E5", "accent_hover": "#4338CA",
    "accent_soft": "#EEF2FF", "hover": "#F3F4F6", "disabled": "#F3F4F6", "disabled_text": "#9CA3AF",
    "error_bg": "#FEF2F2", "error_line": "#FECACA", "warn_bg": "#FFFBEB", "warn_line": "#FDE68A",
    "ok_bg": "#F0FDF4", "ok_line": "#BBF7D0",
}

# vivid colour used for card accents / badges
ACCENT = {T.ADDED: "#2E9E5B", T.REMOVED: "#D64545", T.MODIFIED: "#E08A1E", T.FORMULA: "#C26A00",
          T.FORMAT: "#7A5BC0", T.UNCHANGED: "#8A97A3", "structure": "#2F6FBF", "info": "#294A5F"}


def fill_color(change_type: str) -> QColor:
    return QColor("#" + COLORS.get(change_type, STRUCTURE_COLOR)[0])


def text_color(change_type: str) -> QColor:
    return QColor("#" + COLORS.get(change_type, STRUCTURE_COLOR)[1])


def stylesheet(family="Inter", check_icon="") -> str:
    values = dict(C, family=family, check=check_icon.replace("\\", "/"))
    return """
    * { font-family: '%(family)s', 'Segoe UI', 'Helvetica Neue', Arial; font-size: 10pt; color: %(text)s; outline: 0; }
    QMainWindow, QDialog { background: %(bg)s; }
    QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget#page { background: %(bg)s; }
    QMessageBox { background: white; }

    /* sidebar */
    QFrame#sidebar { background: white; border-right: 1px solid %(line)s; }
    QLabel#brand { font-size: 12pt; font-weight: 600; }
    QLabel#brandSub { color: %(muted)s; font-size: 8pt; }
    QPushButton#nav { background: transparent; color: #4B5563; border: none; border-radius: 9px;
        text-align: left; padding: 10px 12px; font-weight: 500; }
    QPushButton#nav:hover { background: %(hover)s; color: %(text)s; }
    QPushButton#nav:checked { background: %(accent_soft)s; color: %(accent_hover)s; font-weight: 600; }

    /* text */
    QLabel { background: transparent; }
    QLabel#pageTitle { font-size: 20pt; font-weight: 600; }
    QLabel#pageSub, QLabel#muted { color: %(muted)s; }
    QLabel#section { font-size: 11pt; font-weight: 600; }
    QLabel#eyebrow { color: %(muted)s; font-size: 8pt; font-weight: 600; }

    /* surfaces */
    QFrame#card { background: %(panel)s; border: 1px solid %(line)s; border-radius: 12px; }
    QFrame#panel { background: %(panel)s; border: 1px solid %(line)s; border-radius: 12px; }
    QFrame#dropzone { background: %(panel)s; border: 1.5px dashed #CBD2DB; border-radius: 14px; }
    QFrame#dropzone[ready="true"] { border: 1.5px solid #86EFAC; background: #FBFEFC; }
    QFrame#dropzone[hover="true"] { border: 1.5px dashed %(accent)s; background: %(accent_soft)s; }
    QFrame#dropzone[error="true"] { border: 1.5px solid %(error_line)s; background: #FFFAFA; }
    QFrame#dropzone QLabel, QFrame#card QLabel, QFrame#panel QLabel { border: none; }
    QLabel#banner { border-radius: 8px; padding: 9px 12px; }
    QLabel#banner[kind="error"] { background: %(error_bg)s; border: 1px solid %(error_line)s; color: #B91C1C; }
    QLabel#banner[kind="warn"] { background: %(warn_bg)s; border: 1px solid %(warn_line)s; color: #92400E; }
    QLabel#banner[kind="ok"] { background: %(ok_bg)s; border: 1px solid %(ok_line)s; color: #166534; }

    /* buttons */
    QPushButton { background: white; color: %(text)s; border: 1px solid #D9DDE3; border-radius: 8px;
        padding: 8px 14px; font-weight: 500; }
    QPushButton:hover { background: %(hover)s; border-color: #C5CBD3; }
    QPushButton:pressed { background: #E9ECF0; }
    QPushButton[primary="true"] { background: %(accent)s; border: 1px solid %(accent)s; color: white; font-weight: 600; }
    QPushButton[primary="true"]:hover { background: %(accent_hover)s; border-color: %(accent_hover)s; }
    QPushButton:disabled { background: %(disabled)s; color: %(disabled_text)s; border: 1px solid %(line)s; }

    /* inputs */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { background: white; border: 1px solid #D9DDE3;
        border-radius: 8px; padding: 7px 10px; selection-background-color: %(accent_soft)s; selection-color: %(text)s; }
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid %(accent)s; }
    QSpinBox, QDoubleSpinBox { max-width: 150px; padding-right: 6px; }
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0; border: none; }
    QComboBox::drop-down { border: none; width: 22px; }
    QComboBox QAbstractItemView { background: white; border: 1px solid %(line)s; selection-background-color: %(accent_soft)s;
        selection-color: %(text)s; padding: 4px; outline: 0; }
    QCheckBox { spacing: 9px; background: transparent; }
    QCheckBox::indicator { width: 16px; height: 16px; border: 1.5px solid #C5CBD3; border-radius: 5px; background: white; }
    QCheckBox::indicator:hover { border-color: %(accent)s; }
    QCheckBox::indicator:checked { background: %(accent)s; border-color: %(accent)s; image: url(%(check)s); }
    QGroupBox { background: white; border: 1px solid %(line)s; border-radius: 12px; margin-top: 16px;
        padding: 18px 16px 12px 16px; font-weight: 600; }
    QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; background: %(bg)s; color: %(muted)s;
        font-size: 9pt; }

    /* tables */
    QTableView, QTableWidget { background: white; border: 1px solid %(line)s; border-radius: 10px;
        gridline-color: transparent; selection-background-color: %(accent_soft)s; selection-color: %(text)s; }
    QTableView#grid { border-radius: 8px; gridline-color: #E9ECF0; selection-background-color: rgba(79, 70, 229, 60); selection-color: %(text)s; }
    QHeaderView { background: transparent; }
    QHeaderView::section { background: #FAFAFB; color: %(muted)s; border: none; border-right: 1px solid %(line_soft)s;
        border-bottom: 1px solid %(line)s; padding: 7px 10px; font-weight: 600; font-size: 8.5pt; }
    QTableView#grid QHeaderView::section { font-weight: 500; padding: 3px 6px; }
    QTableCornerButton::section { background: #FAFAFB; border: none; }

    /* tabs */
    QTabWidget::pane { border: none; top: -1px; }
    QTabBar { background: transparent; }
    QTabWidget::tab-bar { left: 2px; }
    QTabBar::tab { background: transparent; color: %(muted)s; padding: 9px 16px; margin-right: 4px; font-weight: 500;
        border-bottom: 2px solid transparent; }
    QTabBar::tab:selected { color: %(text)s; font-weight: 600; border-bottom: 2px solid %(accent)s; }
    QTabBar::tab:hover { color: %(text)s; }

    QListWidget { background: white; border: 1px solid %(line)s; border-radius: 12px; padding: 6px; }
    QListWidget::item { padding: 9px 10px; border-radius: 8px; margin-bottom: 2px; }
    QListWidget::item:hover { background: %(hover)s; }
    QListWidget::item:selected { background: %(accent_soft)s; color: %(text)s; }
    QProgressBar { border: none; border-radius: 4px; background: #E9ECF0; max-height: 8px; min-height: 8px; }
    QProgressBar::chunk { background: %(accent)s; border-radius: 4px; }
    QTextBrowser { background: transparent; border: none; }
    QSplitter::handle { background: transparent; }
    QScrollBar:vertical { width: 12px; background: transparent; margin: 2px; }
    QScrollBar::handle:vertical { background: #D1D5DB; border-radius: 4px; min-height: 30px; margin: 0 2px; }
    QScrollBar::handle:vertical:hover { background: #9CA3AF; }
    QScrollBar:horizontal { height: 12px; background: transparent; margin: 2px; }
    QScrollBar::handle:horizontal { background: #D1D5DB; border-radius: 4px; min-width: 30px; margin: 2px 0; }
    QScrollBar::handle:horizontal:hover { background: #9CA3AF; }
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; width: 0; height: 0; }
    QToolTip { background: %(text)s; color: white; border: none; padding: 6px 8px; border-radius: 6px; }
    QMenu { background: white; border: 1px solid %(line)s; border-radius: 8px; padding: 6px; }
    QMenu::item { padding: 7px 18px; border-radius: 6px; }
    QMenu::item:selected { background: %(accent_soft)s; }
    """ % values
