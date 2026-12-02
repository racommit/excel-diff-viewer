"""Orchestrates one comparison: validate -> read -> compare -> summarise."""

import time
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import datetime

from App.core.comparison_engine import compare_workbooks
from App.core.errors import CompareCancelled, CompareError
from App.core.models import ChangeType as T, ComparisonResult
from App.input import file_handler
from App.input.workbook_reader import read_workbook


def inspect_file(path):
    """Validate a file and return its metadata (used by the upload cards)."""
    return file_handler.inspect(path)


def compare_files(before_path, after_path, settings, progress=None, should_cancel=None):
    """Compare two workbooks. `settings` is a CompareSettings; `progress(fraction, text)`
    and `should_cancel()` are optional callbacks. The input files are only read."""
    started = time.perf_counter()

    def report(fraction, text):
        if progress:
            progress(min(max(fraction, 0.0), 1.0), text)

    def cancelled():
        return bool(should_cancel and should_cancel())

    report(0.0, "Validating files")
    info_before, info_after = inspect_file(before_path), inspect_file(after_path)
    if info_before.sha256 == info_after.sha256:
        info_before.warnings.append("Both files are byte-identical.")
    if cancelled():
        raise CompareCancelled()

    data_before = read_workbook(before_path, settings, lambda f, t: report(0.05 + f * 0.3, f"Before: {t}"),
                                should_cancel)
    data_after = read_workbook(after_path, settings, lambda f, t: report(0.35 + f * 0.3, f"After: {t}"),
                               should_cancel)
    warnings = []
    sheets, changes = compare_workbooks(
        data_before, data_after, settings, warnings,
        lambda f, t: report(0.65 + f * 0.3, t), should_cancel)

    report(0.96, "Finalising")
    # the originals must be exactly as we found them
    for info in (info_before, info_after):
        try:
            info.unchanged_after_read = file_handler.sha256_of(info.path) == info.sha256
        except OSError:
            info.unchanged_after_read = None
        if info.unchanged_after_read is False:
            warnings.append(f"{info.name} was modified by another program while it was being compared.")
    for info in (info_before, info_after):
        warnings.extend(info.warnings)

    order = {s.name: i for i, s in enumerate(sheets)}
    changes.sort(key=lambda c: (order.get(c.sheet, 0), c.kind != "Structure" or c.scope != "Sheet",
                                c.nav_row if c.nav_row >= 0 else 10**9,
                                c.nav_col if c.nav_col >= 0 else 10**9, c.id))
    for number, change in enumerate(changes, 1):
        change.id = number

    now = datetime.now()
    result = ComparisonResult(
        id=f"CMP-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4].upper()}",
        created=now.strftime("%Y-%m-%d %H:%M:%S"), before=info_before, after=info_after,
        settings=asdict(settings), sheets=sheets, changes=changes, warnings=list(dict.fromkeys(warnings)),
        before_data=data_before, after_data=data_after)
    result.summary = summarise(result)
    result.duration = round(time.perf_counter() - started, 2)
    result.status = "Completed with warnings" if result.warnings else "Completed"
    report(1.0, "Done")
    return result


def summarise(result: ComparisonResult) -> dict:
    counts = Counter()
    for sheet in result.sheets:
        counts.update(sheet.counts)
    structural = sum(s.structure_count for s in result.sheets)
    cell_changes = sum(n for t, n in counts.items() if t != T.UNCHANGED)
    top = sorted(((s.name, s.total_changes) for s in result.sheets if s.total_changes),
                 key=lambda item: -item[1])[:5]
    return {
        "sheets_compared": len(result.sheets),
        "sheets_changed": sum(1 for s in result.sheets
                              if s.status != "Unchanged" or s.has_metadata_change),
        "total_changes": cell_changes + structural,
        "cell_changes": cell_changes,
        "structural": structural,
        "added": counts.get(T.ADDED, 0),
        "removed": counts.get(T.REMOVED, 0),
        "modified": counts.get(T.MODIFIED, 0),
        "formula": counts.get(T.FORMULA, 0),
        "formatting": counts.get(T.FORMAT, 0),
        "unchanged": counts.get(T.UNCHANGED, 0),
        "top_sheets": top,
    }
