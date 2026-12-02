"""Run a comparison off the UI thread."""

from PyQt5.QtCore import QThread, pyqtSignal

from App.core.comparison_service import compare_files
from App.core.errors import CompareCancelled, CompareError


class CompareWorker(QThread):
    progress = pyqtSignal(int, str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, before, after, settings, parent=None):
        super().__init__(parent)
        self.before, self.after, self.settings = before, after, settings
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            result = compare_files(
                self.before, self.after, self.settings,
                lambda fraction, text: self.progress.emit(int(fraction * 100), text),
                lambda: self._cancel)
        except CompareCancelled:
            self.cancelled.emit()
        except CompareError as exc:
            self.failed.emit(str(exc))
        except MemoryError:
            self.failed.emit("Not enough memory to compare these workbooks.")
        except Exception as exc:   # never let a worker crash the application
            self.failed.emit(f"Unexpected error: {exc}")
        else:
            self.succeeded.emit(result)
