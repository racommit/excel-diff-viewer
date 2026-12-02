"""Headless smoke test of the whole GUI workflow:  python -m unittest discover -s tests -v"""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["EXCEL_COMPARE_HOME"] = tempfile.mkdtemp()

from PyQt5.QtWidgets import QApplication

from App.output.report_generator import export_excel, export_pdf


class UiSmoke(unittest.TestCase):
    def test_full_workflow(self):
        app = QApplication.instance() or QApplication([])
        from App.ui.app import MainWindow
        w = MainWindow()
        w.show()
        w.compare.before.set_path(ROOT / "samples" / "before.xlsx")
        w.compare.after.set_path(ROOT / "samples" / "after.xlsx")
        self.assertTrue(w.compare.run.isEnabled())
        w.compare.run.click()
        start = time.time()
        while w.worker is not None and time.time() - start < 30:
            app.processEvents()
        result = w.results.result
        self.assertIsNotNone(result)
        self.assertGreater(result.summary["total_changes"], 0)
        self.assertEqual(len(w.history.list()), 1)
        w.results.viewer._step(1)
        w.results.log.table.selectRow(0)
        out = Path(tempfile.mkdtemp())
        export_excel(result, out / "r.xlsx", w.settings.export)
        export_pdf(result, out / "r.pdf", w.settings.export)
        self.assertGreater((out / "r.xlsx").stat().st_size, 1000)
        self.assertTrue((out / "r.pdf").read_bytes().startswith(b"%PDF"))
        w.open_history(result.id)
        self.assertTrue(w.results.result.from_history)
        w.close()


if __name__ == "__main__":
    unittest.main()
