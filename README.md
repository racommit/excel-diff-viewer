# Excel Compare & Change Tracking

A Windows desktop app that compares two Excel workbooks (**Before** and **After**) and documents every sheet, row, column and cell that changed. It reads files through **Microsoft Excel COM (pywin32)**, so it uses your normal Office sign-in and never bypasses passwords, sensitivity labels or company policy.

Built with Python and PyQt5.

## Screenshots

| | |
|---|---|
| ![Dashboard](docs/screenshots/01_dashboard.png) **Dashboard** | ![Compare](docs/screenshots/02_compare.png) **Choose Before / After** |
| ![Side-by-side preview](docs/screenshots/03_results_preview.png) **Side-by-side preview with change details** | ![Change log](docs/screenshots/04_changes.png) **Searchable change log** |
| ![Worksheets](docs/screenshots/05_worksheets.png) **Worksheet overview** | ![Live Excel controller](docs/screenshots/07_live_excel_controller.png) **Live Excel pop-out controller** |

## Features

- **Full change detection.** Added, removed, modified, formula and formatting changes at cell level, plus structural changes: inserted or removed rows and columns, renamed headers, and added, removed, renamed, hidden or reordered sheets.
- **Smart alignment.** Rows and columns are matched before comparing, so inserting one row does not mark everything below it as changed.
- **Configurable rules.** Control how whitespace, case, numeric precision and dates are treated, so noise is not reported as a change.
- **Side-by-side viewer.** Synchronised selection and scrolling, search by cell or value, and filter, sort and step through changes.
- **Live Excel pop-out.** Opens Before and After side by side in a real Excel window with changed cells highlighted. Click any cell to see its change details. Details below.
- **Change log and sheet overview.** Search, filter, sort and copy changes, with summary cards per worksheet.
- **Reports.** Export to Excel (all changes) or PDF (first N changes, default 5,000) for documentation, with a SHA-256 check that the originals were not modified.
- **History.** Reopen earlier comparisons. Only summaries and change records are stored, never the workbooks.

## Live Excel pop-out

The pop-out is driven only by `win32com`:

- Starts Excel quietly in the background when you open the Preview tab, so it opens quickly.
- Opens the **original files read-only**. Nothing is saved, and no temp copies are made unless both files share a file name.
- Highlights changed cells **in memory**, per worksheet, using merged ranges to keep COM calls low. Only the side that actually has the cell is highlighted. Protected sheets are reported, never unprotected.
- All COM calls run on one dedicated thread, so the UI never freezes.
- Recovers automatically if you close Excel or one of its windows.
- Click a cell in either Excel window to see the same change details panel as the Results page.

## Requirements

- Windows
- Desktop Microsoft Excel (signed in to Office if your files are protected)
- Python 3.10+

## Install

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

1. **New Comparison**: choose the Before and After files.
2. **Compare workbooks**: results open automatically.
3. Review changes in the viewer, change log or worksheet overview. Use **Pop Out Excel** for the live side-by-side view.
4. **Export Excel / Export PDF** for documentation.

Try it with `samples/before.xlsx` and `samples/after.xlsx` (regenerate with `python samples/make_samples.py`).

## Build an .exe

```bash
pyinstaller main.spec
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Project layout

```
main.py                  entry point
App/core/                comparison engine, change detection, value normalisation, models
App/input/               Excel COM reading, file validation, live Excel session (pop-out)
App/output/              Excel and PDF report generation, history
App/settings/            settings stored in ~/.excel_compare/settings.json
App/ui/                  PyQt5 pages, viewer and live Excel controller
docs/COMPARISON_LOGIC.md how comparisons are decided
```

## Data handling

- Originals are always opened read-only.
- Workbooks are never copied into history; only summaries and change records are kept in `~/.excel_compare/history` (override with `EXCEL_COMPARE_HOME`). History can be turned off or cleared in Settings.
- Reading speed depends on your Excel version, workbook size, formulas and formatting.

## License

Add your license here (e.g. MIT).