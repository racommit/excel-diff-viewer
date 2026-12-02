"""Run with:  python -m unittest discover -s tests -v"""

import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook

from App.core.comparison_service import compare_files
from App.core.models import ChangeType as T
from App.input.file_handler import sha256_of, validate
from App.core.errors import CompareError
from App.settings.config import CompareSettings


def make(path, sheets, hidden=()):
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
        if name in hidden:
            ws.sheet_state = "hidden"
    wb.save(path)
    return path


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmp(self, before, after, **opts):
        b = make(self.dir / "b.xlsx", before, opts.pop("hidden_b", ()))
        a = make(self.dir / "a.xlsx", after, opts.pop("hidden_a", ()))
        return compare_files(b, a, CompareSettings(**opts))

    def types(self, result, kind=None):
        return [c.change_type for c in result.changes if kind in (None, c.kind)]

    BASE = [["ID", "Name", "Qty"], [1, "Bolt", 10], [2, "Nut", 20], [3, "Screw", 30]]

    def test_identical(self):
        r = self.run_cmp({"S": self.BASE}, {"S": self.BASE})
        self.assertEqual(r.summary["total_changes"], 0)
        self.assertEqual(r.summary["unchanged"], 12)

    def test_modified_added_removed_cells(self):
        after = [["ID", "Name", "Qty"], [1, "Bolt", 11], [2, "Nut", None], [3, "Screw", 30, "new"]]
        r = self.run_cmp({"S": self.BASE}, {"S": after})
        got = {c.cell: (c.change_type, c.before, c.after) for c in r.changes}
        self.assertEqual(got["C2"], (T.MODIFIED, "10", "11"))
        self.assertEqual(got["C3"][0], T.REMOVED)
        self.assertEqual(got["D4"][0], T.ADDED)
        self.assertEqual(len(self.types(r, "Cell")), 3)

    def test_row_insert_does_not_flag_rows_below(self):
        after = [self.BASE[0], self.BASE[1], [9, "Washer", 5]] + self.BASE[2:]
        r = self.run_cmp({"S": self.BASE}, {"S": after})
        self.assertEqual(sorted(self.types(r, "Structure")), [T.DIMENSIONS, T.ROW_ADDED])
        self.assertEqual(r.sheets[0].rows_added, 1)
        self.assertEqual(r.sheets[0].rows_modified, 0)
        cells = [c for c in r.changes if c.kind == "Cell"]
        self.assertTrue(all(c.change_type == T.ADDED and c.scope == "Row" for c in cells))
        self.assertEqual(sorted(c.cell for c in cells), ["A3", "B3", "C3"])

    def test_row_removed_and_row_moved(self):
        after = [self.BASE[0], self.BASE[2], self.BASE[3], self.BASE[1]]
        r = self.run_cmp({"S": self.BASE}, {"S": after})
        self.assertIn(T.ROW_MOVED, self.types(r, "Structure"))
        self.assertEqual(self.types(r, "Cell"), [])
        r = self.run_cmp({"S": self.BASE}, {"S": [self.BASE[0], self.BASE[1], self.BASE[3]]})
        self.assertIn(T.ROW_REMOVED, self.types(r, "Structure"))

    def test_column_insert_and_header_rename(self):
        after = [["ID", "Name", "Colour", "Quantity"], [1, "Bolt", "red", 10],
                 [2, "Nut", "blue", 20], [3, "Screw", "green", 30]]
        r = self.run_cmp({"S": self.BASE}, {"S": after})
        s = self.types(r, "Structure")
        self.assertIn(T.COL_ADDED, s)
        self.assertIn(T.HEADER, s)
        # shifted data is not "modified": only the renamed header cell is
        modified = [c for c in r.changes if c.change_type == T.MODIFIED]
        self.assertEqual([c.cell for c in modified], ["D1"])
        header = next(c for c in r.changes if c.change_type == T.HEADER)
        self.assertEqual((header.before, header.after), ("Qty", "Quantity"))

    def test_sheet_added_removed_renamed_reordered_visibility(self):
        before = {"One": self.BASE, "Old": [["x", 1], ["y", 2]], "Gone": [["z"]], "Vis": self.BASE}
        after = {"Vis": self.BASE, "One": self.BASE, "New Name": [["x", 1], ["y", 2]], "Fresh": [["k"]]}
        r = self.run_cmp(before, after, hidden_a=("Vis",))
        s = self.types(r, "Structure")
        for expected in (T.SHEET_ADDED, T.SHEET_REMOVED, T.SHEET_RENAMED, T.SHEET_REORDERED, T.VISIBILITY):
            self.assertIn(expected, s)
        renamed = next(x for x in r.sheets if x.renamed)
        self.assertEqual((renamed.name_before, renamed.name_after), ("Old", "New Name"))

    def test_equivalent_values_are_not_changes(self):
        before = [["a", "  Hello   World ", 1, 0.1 + 0.2, dt.datetime(2026, 1, 5), True, ""]]
        after = [["a", "Hello World", 1.0, 0.3, dt.date(2026, 1, 5), True, None]]
        r = self.run_cmp({"S": before}, {"S": after})
        self.assertEqual(r.summary["total_changes"], 0, [(c.cell, c.before, c.after) for c in r.changes])

    def test_rules_can_be_tightened(self):
        before, after = [["Hello World", 1.0000001]], [["hello world", 1.0000002]]
        r = self.run_cmp({"S": before}, {"S": after}, case_sensitive=False, numeric_precision=6)
        self.assertEqual(r.summary["total_changes"], 0)
        r = self.run_cmp({"S": before}, {"S": after}, case_sensitive=True, numeric_precision=-1)
        self.assertEqual(r.summary["modified"], 2)

    def test_bool_is_not_number_and_text_is_not_number(self):
        head = ["flag", "num"]
        r = self.run_cmp({"S": [head, [True, "1"]]}, {"S": [head, [1, 1]]})
        self.assertEqual(r.summary["modified"], 2)
        r = self.run_cmp({"S": [head, ["1", 2]]}, {"S": [head, [1, 2]]}, numeric_text_equal=True)
        self.assertEqual(r.summary["total_changes"], 0)

    def test_formula_vs_calculated_value(self):
        before = [[1, 2, "=A1+B1"], [5, 5, "=A2*B2"]]
        after = [[1, 2, "=A1-B1"], [5, 5, "=a2 * b2"]]
        r = self.run_cmp({"S": before}, {"S": after})
        formulas = [c for c in r.changes if c.change_type == T.FORMULA]
        self.assertEqual([(c.cell, c.before, c.after) for c in formulas], [("C1", "=A1+B1", "=A1-B1")])
        self.assertEqual(r.summary["total_changes"], 1)        # C2 differs only by spacing/case

    def test_formatting_only_when_enabled(self):
        from openpyxl.styles import Font
        b = make(self.dir / "b.xlsx", {"S": [["x", 1]]})
        wb = Workbook(); ws = wb.active; ws.title = "S"; ws.append(["x", 1]); ws["A1"].font = Font(bold=True)
        wb.save(self.dir / "a.xlsx")
        self.assertEqual(compare_files(b, self.dir / "a.xlsx", CompareSettings()).summary["total_changes"], 0)
        r = compare_files(b, self.dir / "a.xlsx", CompareSettings(compare_formatting=True))
        self.assertEqual(self.types(r), [T.FORMAT])

    def test_originals_untouched(self):
        b = make(self.dir / "b.xlsx", {"S": self.BASE})
        a = make(self.dir / "a.xlsx", {"S": self.BASE[:2]})
        hashes, mtimes = (sha256_of(b), sha256_of(a)), (os.stat(b).st_mtime_ns, os.stat(a).st_mtime_ns)
        r = compare_files(b, a, CompareSettings())
        self.assertEqual(hashes, (sha256_of(b), sha256_of(a)))
        self.assertEqual(mtimes, (os.stat(b).st_mtime_ns, os.stat(a).st_mtime_ns))
        self.assertTrue(r.before.unchanged_after_read and r.after.unchanged_after_read)

    def test_validation_messages(self):
        for name, content, text in (("bad.txt", b"x", "unsupported"), ("empty.xlsx", b"", "empty"),
                                    ("fake.xlsx", b"not a zip", "not a valid")):
            p = self.dir / name
            p.write_bytes(content)
            with self.assertRaises(CompareError) as ctx:
                validate(p)
            self.assertIn(text, str(ctx.exception))
        with self.assertRaises(CompareError):
            validate(self.dir / "missing.xlsx")

    def test_every_change_has_before_after_and_reference(self):
        after = [["ID", "Name", "Qty"], [1, "Bolt", 11], [4, "Pin", 1]]
        r = self.run_cmp({"S": self.BASE}, {"S": after})
        for c in r.changes:
            if c.kind == "Cell":
                self.assertTrue(c.cell and (c.before or c.after))
                self.assertGreaterEqual(c.nav_row, 0)


if __name__ == "__main__":
    unittest.main()
