# How the comparison works

Everything below is implemented in `App/core/` and can be exercised without the GUI:

```python
from App.core.comparison_service import compare_files
from App.settings.config import CompareSettings
result = compare_files("before.xlsx", "after.xlsx", CompareSettings())
```

## 1. Reading (`App/input/`)
* Files are opened **read-only** (openpyxl `read_only=True`; xlrd for `.xls`). A SHA-256 is taken before reading and
  checked again afterwards; the report states whether each original was left unchanged.
* Each worksheet becomes a sparse `SheetData` (`row -> col -> CellData(value, formula, format)`).
  Formulas are read in one pass and their **cached results** in a second pass, so a formula and its calculated
  value are always compared separately.
* Package parts that are *not* compared (charts, images, pivot tables, VBA, comments, external links, slicers) are
  detected from the file and shown as a warning. Merged cells, conditional formatting, data validation, hidden
  rows/columns and defined names are also outside the comparison. Legacy `.xls` gives values only.

## 2. Worksheets (`compare_workbooks`)
1. Sheets are matched by name (case-insensitive).
2. Leftovers are paired as **renamed** when their content is at least `rename_threshold` (default 60 %) identical
   (Jaccard similarity of `(row, col, value)`).
3. Remaining sheets are **added** / **removed**. Added/removed sheets are compared against an empty sheet, so every
   value is still listed.
4. **Reordered**: sheets outside the longest run that keeps its relative order. **Visibility** and **used-range
   dimensions** are compared per matched pair. Rename, reorder and visibility are flags, not content changes.

## 3. Columns, then rows (`compare_sheet`)
Aligning on cell positions would flag everything below an inserted row or right of an inserted column. Instead:

1. **Columns** are keyed by header text (the configured header row, or the first row if it is mostly text); a column
   without a header is keyed by its first values. `difflib.SequenceMatcher` aligns the two key lists.
   In a replaced block, look-alike columns (>= 30 % shared values) are paired → **header renamed**; others are
   **added/removed**. Identical keys on both unmatched sides are a **moved** column. A different dominant data type
   in a paired column is reported as **column type changed**.
2. **Rows** are hashed over the *aligned columns only* (so a new column does not disturb row matching) and aligned
   with the same algorithm. Common leading/trailing rows are skipped first, so large files stay fast.
   Inside a replaced block of equal size rows are paired as **modified**; otherwise a row is paired when it shares
   its leading identifier or >= 40 % of its cells. Identical rows that appear elsewhere are **moved**.
   Consecutive added/removed rows are reported as one structural record (`Rows 14–18`).
3. Blocks above `max_align_rows` (default 200 000) fall back to positional matching, with a warning.

## 4. Cells (`change_detector.classify_cell`)
Values are normalised into comparable keys (`normalizer.make_key`) using the settings:

| Rule | Default |
|---|---|
| Ignore leading/trailing/repeated whitespace | on |
| Case sensitive | on |
| Numeric precision (decimals, `-1` = exact) | 9 |
| Date normalisation (`date` == `datetime` at midnight) | on |
| `""` equals an empty cell | on |
| `"1"` (text) equals `1` | off |

`True` is never equal to `1`; `1` equals `1.0`; `None`/empty never equals `0`. Classification of an aligned pair:

| Situation | Result |
|---|---|
| empty → value | **Added** |
| value → empty | **Removed** |
| same formula text, same value | unchanged |
| same formula text, different *calculated* value | **Modified** ("calculated value changed") |
| different formula text, formula ↔ constant | **Formula Changed** (note shows calculated before → after) |
| constants with different keys | **Modified** |
| identical, but formatting differs and formatting comparison is on | **Formatting Changed** |

Formula text is compared ignoring spaces and letter case outside string literals. Formatting-only differences never
create *Modified* records. Cells in rows/columns/sheets that exist on one side only are listed as Added/Removed with
`scope` Row / Column / Sheet (switch off with *detail_structural_cells*; they are still counted).

**Known limitation:** inserting a row or column makes Excel rewrite relative references (`=C2*D2` → `=D2*E2`).
Those cells are reported as *Formula Changed*, with the note "Calculated value is the same" when results match.

## 5. Output
Each `Change` carries sheet, Before/After cell reference, row, column letter + header, Before/After text, type,
status, note and the position inside the aligned viewer grid, which is what makes "click a record → jump to the
cell" possible. The viewer shows **aligned** rows/columns side by side; hatched cells mark rows or columns that
exist on only one side. Results are deterministic: the same files and settings always give the same records.
