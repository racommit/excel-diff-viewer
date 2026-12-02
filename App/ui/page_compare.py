"""New Comparison workspace: two upload zones, rules and the run button."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget)

from App.ui.components import DropZone, banner, make_button, show_banner


class ComparePage(QWidget):
    startRequested = pyqtSignal(str, str)
    cancelRequested = pyqtSignal()
    openSettings = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.settings = settings
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(14)
        title = QLabel("New Comparison")
        title.setObjectName("pageTitle")
        sub = QLabel("Choose the original (Before) and the updated (After) workbook. Files are only read, never modified.")
        sub.setObjectName("pageSub")
        root.addWidget(title)
        root.addWidget(sub)

        zones = QHBoxLayout()
        zones.setSpacing(14)
        self.before = DropZone("Before document", "Original or previous version")
        self.after = DropZone("After document", "Updated or revised version")
        swap = make_button("", icon="swap")
        swap.setToolTip("Swap Before and After")
        swap.setFixedWidth(44)
        swap.clicked.connect(self.swap)
        zones.addWidget(self.before, 1)
        zones.addWidget(swap)
        zones.addWidget(self.after, 1)
        root.addLayout(zones)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 14)
        head = QHBoxLayout()
        label = QLabel("Comparison configuration")
        label.setObjectName("section")
        more = make_button("All rules in Settings…")
        more.clicked.connect(self.openSettings)
        head.addWidget(label, 1)
        head.addWidget(more)
        cl.addLayout(head)
        row = QHBoxLayout()
        self.opts = {}
        for key, text in (("ignore_whitespace", "Ignore extra whitespace"),
                          ("case_sensitive", "Case sensitive"),
                          ("normalize_dates", "Normalise dates"),
                          ("compare_formatting", "Compare formatting (slower)"),
                          ("include_unchanged", "Keep records of unchanged cells")):
            box = QCheckBox(text)
            box.setChecked(getattr(settings.compare, key))
            box.toggled.connect(lambda v, k=key: setattr(self.settings.compare, k, v))
            self.opts[key] = box
            row.addWidget(box)
        row.addStretch(1)
        cl.addLayout(row)
        root.addWidget(card)

        self.message = banner("error")
        root.addWidget(self.message)
        bottom = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.run = make_button("Compare workbooks", primary=True, icon="compare")
        self.cancel = make_button("Cancel")
        self.cancel.hide()
        self.run.clicked.connect(self._run)
        self.cancel.clicked.connect(self.cancelRequested)
        bottom.addWidget(self.progress, 1)
        bottom.addWidget(self.status)
        bottom.addWidget(self.cancel)
        bottom.addWidget(self.run)
        root.addLayout(bottom)
        root.addStretch(1)
        self.before.changed.connect(self._update)
        self.after.changed.connect(self._update)
        self._update()

    def sync_from_settings(self):
        for key, box in self.opts.items():
            box.blockSignals(True)
            box.setChecked(getattr(self.settings.compare, key))
            box.blockSignals(False)

    def swap(self):
        a, b = self.before.info, self.after.info
        pa, pb = a.path if a else None, b.path if b else None
        self.before.clear()
        self.after.clear()
        if pb:
            self.before.set_path(pb)
        if pa:
            self.after.set_path(pa)

    def _update(self, *_):
        show_banner(self.message, "error", "")
        self.run.setEnabled(bool(self.before.info and self.after.info))

    def _run(self):
        if self.before.info and self.after.info:
            self.startRequested.emit(self.before.info.path, self.after.info.path)

    def set_running(self, running):
        self.run.setEnabled(not running and bool(self.before.info and self.after.info))
        self.cancel.setVisible(running)
        self.progress.setVisible(running)
        self.before.setEnabled(not running)
        self.after.setEnabled(not running)
        if running:
            self.progress.setValue(0)
            show_banner(self.message, "error", "")
        else:
            self.status.setText("")

    def set_progress(self, value, text):
        self.progress.setValue(value)
        self.status.setText(text)

    def show_error(self, text):
        show_banner(self.message, "error", text)
