"""Main window: sidebar navigation, pages and the comparison / export workflow."""

import os
import sys
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtCore import QSize
from PyQt5.QtGui import QDesktopServices, QPixmap
from PyQt5.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
                             QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from App.output.history import HistoryStore
from App.output.report_generator import export_excel, export_pdf
from App.settings.config import AppSettings
from App.ui import icons
from App.ui.components import make_button
from App.ui.page_compare import ComparePage
from App.ui.page_dashboard import DashboardPage
from App.ui.page_history import HistoryPage
from App.ui.page_results import ResultsPage
from App.ui.page_settings import SettingsPage
from App.ui.resources import asset_path, load_fonts
from App.ui.theme import stylesheet
from App.ui.worker import CompareWorker

PAGES = (("dashboard", "Dashboard", "dashboard"), ("compare", "New Comparison", "plus"),
         ("results", "Comparison Results", "compare"), ("history", "Comparison History", "history"),
         ("settings", "Settings", "settings"))


class MainWindow(QMainWindow):
    def __init__(self, family=None):
        super().__init__()
        family = family or load_fonts()
        self.setWindowIcon(icons.QIcon(icons.logo_pixmap(64)))
        self.setWindowTitle("Excel Compare & Change Tracking")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 700)
        self.settings = AppSettings.load()
        self.history = HistoryStore()
        self.worker = None
        self.setStyleSheet(stylesheet(family, str(asset_path('check.svg'))))

        central = QWidget()
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(236)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(14, 20, 14, 16)
        sv.setSpacing(3)
        head = QHBoxLayout()
        head.setContentsMargins(6, 0, 0, 0)
        head.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(icons.logo_pixmap(38))
        mark.setFixedSize(38, 38)
        names = QVBoxLayout()
        names.setSpacing(0)
        brand = QLabel("Excel Compare")
        brand.setObjectName("brand")
        sub = QLabel("Change Tracking")
        sub.setObjectName("brandSub")
        names.addWidget(brand)
        names.addWidget(sub)
        head.addWidget(mark)
        head.addLayout(names, 1)
        sv.addLayout(head)
        sv.addSpacing(22)
        caption = QLabel("WORKSPACE")
        caption.setObjectName("eyebrow")
        caption.setContentsMargins(10, 0, 0, 4)
        sv.addWidget(caption)
        self.group = QButtonGroup(self)
        self.nav = {}
        for index, (key, label, glyph) in enumerate(PAGES):
            button = QPushButton("  " + label)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setIconSize(QSize(18, 18))
            button.setIcon(icons.icon(glyph, "#6B7280", 18))
            button.toggled.connect(lambda on, b=button, g=glyph:
                                   b.setIcon(icons.icon(g, "#4338CA" if on else "#6B7280", 18)))
            self.group.addButton(button, index)
            self.nav[key] = button
            sv.addWidget(button)
        sv.addStretch(1)
        foot = QFrame()
        foot.setObjectName("card")
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(12, 10, 12, 10)
        fv.setSpacing(1)
        t1 = QLabel("Read-only & safe")
        t1.setStyleSheet("font-weight: 600; font-size: 9pt;")
        t2 = QLabel("Your original files are never modified.")
        t2.setObjectName("brandSub")
        t2.setWordWrap(True)
        fv.addWidget(t1)
        fv.addWidget(t2)
        sv.addWidget(foot)
        row.addWidget(side)

        self.stack = QStackedWidget()
        self.dashboard = DashboardPage()
        self.compare = ComparePage(self.settings)
        self.results = ResultsPage()
        self.history_page = HistoryPage()
        self.settings_page = SettingsPage(self.settings)
        self.pages = {"dashboard": self.dashboard, "compare": self.compare, "results": self.results,
                      "history": self.history_page, "settings": self.settings_page}
        for key, *_ in PAGES:
            self.stack.addWidget(self.pages[key])
        row.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.group.buttonClicked[int].connect(self.stack.setCurrentIndex)

        self.dashboard.newComparison.connect(lambda: self.goto("compare"))
        self.dashboard.openComparison.connect(self.open_history)
        self.compare.startRequested.connect(self.start)
        self.compare.cancelRequested.connect(self._cancel)
        self.compare.openSettings.connect(lambda: self.goto("settings"))
        self.results.newComparison.connect(lambda: self.goto("compare"))
        self.results.exportExcel.connect(lambda: self.export(self.results.result, "xlsx"))
        self.results.exportPdf.connect(lambda: self.export(self.results.result, "pdf"))
        self.history_page.openRequested.connect(self.open_history)
        self.history_page.exportRequested.connect(self._export_history)
        self.history_page.deleteRequested.connect(self._delete_history)
        self.history_page.clearRequested.connect(self._clear_history)
        self.settings_page.saved.connect(self.compare.sync_from_settings)
        self.settings_page.clearHistory.connect(self._clear_history)
        self.refresh_history()
        self.goto("dashboard")

    def goto(self, key):
        index = [p[0] for p in PAGES].index(key)
        self.nav[key].setChecked(True)
        self.stack.setCurrentIndex(index)

    # ------------------------------------------------------------- comparison
    def start(self, before, after):
        if self.worker is not None:
            return
        self.settings.save()
        self.compare.set_running(True)
        self.worker = CompareWorker(before, after, self.settings.compare, self)
        self.worker.progress.connect(self.compare.set_progress)
        self.worker.succeeded.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.cancelled.connect(self._cancelled)
        self.worker.finished.connect(self._worker_finished)
        self.worker.start()

    def _cancel(self):
        if self.worker:
            self.worker.cancel()
            self.compare.status.setText("Cancelling…")

    def _worker_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.compare.set_running(False)

    def _failed(self, message):
        self.compare.show_error(message)

    def _cancelled(self):
        self.compare.show_error("Comparison cancelled.")

    def _done(self, result):
        if self.settings.history.store:
            try:
                self.history.add(result, self.settings.history.limit)
            except OSError as exc:
                result.warnings.append(f"History could not be saved: {exc}")
            self.refresh_history()
        self.results.set_result(result)
        self.goto("results")

    # ------------------------------------------------------------- history
    def refresh_history(self):
        entries = self.history.list()
        self.dashboard.refresh(entries)
        self.history_page.refresh(entries)

    def open_history(self, comparison_id):
        result = self.history.load(comparison_id)
        if result is None:
            QMessageBox.warning(self, "History", "This comparison could not be loaded.")
            return
        self.results.set_result(result)
        self.goto("results")

    def _export_history(self, comparison_id, kind):
        result = self.history.load(comparison_id)
        if result is None:
            QMessageBox.warning(self, "History", "This comparison could not be loaded.")
            return
        self.export(result, kind)

    def _delete_history(self, comparison_id):
        if QMessageBox.question(self, "Delete", f"Delete {comparison_id} from history?") == QMessageBox.Yes:
            self.history.delete(comparison_id)
            self.refresh_history()

    def _clear_history(self):
        if QMessageBox.question(self, "Clear history", "Delete the whole comparison history?") == QMessageBox.Yes:
            self.history.clear()
            self.refresh_history()

    # ------------------------------------------------------------- export
    def export(self, result, kind):
        if result is None:
            return
        stem = f"{Path(result.before.name).stem}_vs_{Path(result.after.name).stem}_{datetime.now():%Y%m%d_%H%M}"
        folder = self.settings.export.export_dir
        start = str(Path(folder) / f"{stem}.{kind}") if folder and Path(folder).is_dir() else f"{stem}.{kind}"
        title, pattern = ("Export Excel report", "Excel workbook (*.xlsx)") if kind == "xlsx" \
            else ("Export PDF report", "PDF document (*.pdf)")
        path, _ = QFileDialog.getSaveFileName(self, title, start, pattern)
        if not path:
            return
        if not path.lower().endswith("." + kind):
            path += "." + kind
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            (export_excel if kind == "xlsx" else export_pdf)(result, path, self.settings.export)
        except PermissionError:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Export failed", "The file is open in another program or the folder is "
                                 "not writable. Close it or choose another location.")
            return
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Export failed", f"The report could not be created:\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        box = QMessageBox(self)
        box.setWindowTitle("Report created")
        box.setText(f"Saved to:\n{path}")
        open_btn = box.addButton("Open file", QMessageBox.AcceptRole)
        box.addButton("Close", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def closeEvent(self, event):
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait(3000)
        self.settings.save()
        event.accept()


def main():
    from App.ui.startup import run
    return run()
