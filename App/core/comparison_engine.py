"""Sheet, row, column and cell comparison.

Pipeline for one worksheet pair
  1. columns are aligned first (by header text, falling back to column content),
  2. rows are aligned on their values over the aligned columns (difflib), so an
     inserted row or column does not make everything below/right look "modified",
  3. aligned cells are classified by change_detector.
"""

import difflib
from collections import Counter, defaultdict

from App.core.change_detector import alignment_key, classify_cell, is_empty, shown
from App.core.errors import CompareCancelled
from App.core.models import Change, ChangeType as T, SheetData, SheetResult
from App.core.normalizer import column_letter, display_value, make_key


# ----------------------------------------------------------------- generic aligner
def _align(keys_b, keys_a, similar, max_block, warnings, label, force_equal=False):
    """Align two key lists. Returns (entries, pairs) where
    entries = [[b_index|None, a_index|None, status]] in display order and
    pairs   = {b_index: a_index} (including moved items)."""
    n, m = len(keys_b), len(keys_a)
    entries, pairs = [], {}

    def pair(i, j):
        entries.append([i, j, "aligned"])
        pairs[i] = j

    pre = 0
    while pre < n and pre < m and keys_b[pre] == keys_a[pre]:
        pair(pre, pre)
        pre += 1
    suf = 0
    while suf < n - pre and suf < m - pre and keys_b[n - 1 - suf] == keys_a[m - 1 - suf]:
        suf += 1
    mid_b, mid_a = list(range(pre, n - suf)), list(range(pre, m - suf))

    if len(mid_b) > max_block or len(mid_a) > max_block:
        warnings.append(f"{label}: {max(len(mid_b), len(mid_a))} changed {('rows', 'columns')[label.endswith('columns')]} "
                        f"exceed the alignment limit; positional matching was used.")
        for k in range(max(len(mid_b), len(mid_a))):
            i = mid_b[k] if k < len(mid_b) else None
            j = mid_a[k] if k < len(mid_a) else None
            if i is not None and j is not None:
                pair(i, j)
            elif i is not None:
                entries.append([i, None, "removed"])
            else:
                entries.append([None, j, "added"])
    elif mid_b or mid_a:
        matcher = difflib.SequenceMatcher(
            None, [keys_b[i] for i in mid_b], [keys_a[j] for j in mid_a], autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            bs, as_ = mid_b[i1:i2], mid_a[j1:j2]
            if tag == "equal":
                for i, j in zip(bs, as_):
                    pair(i, j)
            elif tag == "delete":
                entries.extend([i, None, "removed"] for i in bs)
            elif tag == "insert":
                entries.extend([None, j, "added"] for j in as_)
            else:  # replace
                if force_equal and len(bs) == len(as_):
                    for i, j in zip(bs, as_):          # same-size block: rewritten items
                        pair(i, j)
                    continue
                ptr = 0                                # otherwise pair look-alikes in order
                for i in bs:
                    match = next((k for k in range(ptr, len(as_)) if similar(i, as_[k])), None)
                    if match is None:
                        entries.append([i, None, "removed"])
                    else:
                        entries.extend([None, j, "added"] for j in as_[ptr:match])
                        pair(i, as_[match])
                        ptr = match + 1
                entries.extend([None, j, "added"] for j in as_[ptr:])
    for k in range(suf):
        pair(n - suf + k, m - suf + k)

    # items that only changed position: identical key on both unmatched sides
    lone_a = defaultdict(list)
    for e in entries:
        if e[0] is None:
            lone_a[keys_a[e[1]]].append(e)
    for e in entries:
        if e[1] is None and not _is_blank_key(keys_b[e[0]]):
            candidates = lone_a.get(keys_b[e[0]])
            if candidates:
                other = candidates.pop(0)
                e[2] = other[2] = "moved"
                pairs[e[0]] = other[1]
    return entries, pairs


_TYPE_NAMES = {"n": "Number", "s": "Text", "b": "Boolean", "d": "Date/Time", "t": "Date/Time"}


def _type_of(value, s) -> str:
    """Data type as the comparison rules see it (so "1" and 1 match when text==number)."""
    key = make_key(value, s)
    return _TYPE_NAMES.get(key[0], "Text") if key else "Text"


def _is_blank_key(key) -> bool:
    return isinstance(key, tuple) and bool(key) and key[0] == "empty"


def _jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def _runs(numbers):
    """[3,4,5,9] -> [(3,5),(9,9)]"""
    runs = []
    for n in sorted(numbers):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return [tuple(r) for r in runs]


# --------------------------------------------------------------------- one sheet
def sheet_keys(sd: SheetData, s) -> dict:
    out = {}
    for r, cells in sd.cells.items():
        row = {}
        for c, cell in cells.items():
            key = alignment_key(cell, s)
            if key is not None:
                row[c] = key
        if row:
            out[r] = row
    return out


def compare_sheet(bs: SheetData | None, as_: SheetData | None, s, warnings, should_cancel=None):
    """Compare two sheets (either may be None for added/removed sheets)."""
    sheet_added, sheet_removed = bs is None, as_ is None
    bs = bs or SheetData("", -1)
    as_ = as_ or SheetData("", -1)
    name = as_.name or bs.name
    res = SheetResult(
        name=name, name_before=bs.name, name_after=as_.name,
        visibility_before=bs.state if not sheet_added else "",
        visibility_after=as_.state if not sheet_removed else "",
        position_before=bs.index + 1 if not sheet_added else 0,
        position_after=as_.index + 1 if not sheet_removed else 0)
    changes: list[Change] = []
    counts = Counter()
    bk, ak = sheet_keys(bs, s), sheet_keys(as_, s)
    rows_b, rows_a = sorted(bk), sorted(ak)
    res.dims_before = "" if sheet_added else f"{bs.max_row} × {bs.max_col}"
    res.dims_after = "" if sheet_removed else f"{as_.max_row} × {as_.max_col}"
    res.empty_rows_before = max(bs.max_row - len(rows_b), 0)
    res.empty_rows_after = max(as_.max_row - len(rows_a), 0)

    def hdr(keys, sd):
        """Header row: the configured one, else the first non-empty row when it looks like
        a header (mostly text). Data-only sheets get no header (0)."""
        if s.header_row > 0:
            return s.header_row
        if not keys:
            return 0
        first = min(keys)
        cells = [c for c in sd.cells.get(first, {}).values() if not is_empty(c, s)]
        texts = sum(1 for c in cells if not c.formula and isinstance(c.value, str))
        return first if cells and texts * 2 >= len(cells) else 0

    hb, ha = hdr(bk, bs), hdr(ak, as_)

    def structure(kind, before="", after="", note="", row=0, col="", nav_row=-1, nav_col=-1,
                  before_ref="", after_ref="", status="Structural"):
        changes.append(Change(
            sheet=name, kind="Structure", scope="Sheet" if not row and not col else
            ("Row" if row else "Column"), change_type=kind,
            cell=after_ref or before_ref, before_ref=before_ref, after_ref=after_ref,
            row=row, column=col, before=before, after=after, status=status, note=note,
            nav_row=nav_row, nav_col=nav_col))

    # ---------------------------------------------------------------- columns
    def column_values(keys, header, cols):
        vals = {c: [] for c in cols}
        for r in sorted(keys):
            if r == header:
                continue
            for c, k in keys[r].items():
                vals[c].append(k)
        return vals

    cols_b = sorted({c for row in bk.values() for c in row})
    cols_a = sorted({c for row in ak.values() for c in row})
    vb, va = column_values(bk, hb, cols_b), column_values(ak, ha, cols_a)

    def col_key(keys, header, vals, c):
        head = keys.get(header, {}).get(c)
        if head is not None:
            return ("h", head)
        return ("v", tuple(vals[c][:5])) if vals[c] else ("p", c)

    ckb = [col_key(bk, hb, vb, c) for c in cols_b]
    cka = [col_key(ak, ha, va, c) for c in cols_a]
    set_b = {c: set(v) for c, v in vb.items()}
    set_a = {c: set(v) for c, v in va.items()}
    col_entries, col_pairs_idx = _align(
        ckb, cka, lambda i, j: _jaccard(set_b[cols_b[i]], set_a[cols_a[j]]) >= 0.3,
        s.max_align_rows, warnings, f"{name}: columns")
    col_entries = [[cols_b[i] if i is not None else None, cols_a[j] if j is not None else None, st]
                   for i, j, st in col_entries]
    col_pairs = {cols_b[i]: cols_a[j] for i, j in col_pairs_idx.items()}
    inv_cols = {a: b for b, a in col_pairs.items()}
    col_disp_b = {e[0]: k for k, e in enumerate(col_entries) if e[0] is not None}
    col_disp_a = {e[1]: k for k, e in enumerate(col_entries) if e[1] is not None}

    def header_text(keys_sd, header, c):
        cell = keys_sd.cells.get(header, {}).get(c) if c else None
        return display_value(cell.value) if cell and not cell.formula else shown(cell)

    # ---------------------------------------------------------------- rows
    def sig_b(r):
        return tuple(sorted((c, k) for c, k in bk[r].items() if c in col_pairs))

    def sig_a(r):
        return tuple(sorted((inv_cols[c], k) for c, k in ak[r].items() if c in inv_cols))

    sigs_b = {r: sig_b(r) for r in rows_b}
    sigs_a = {r: sig_a(r) for r in rows_a}
    rkb = [hash(sigs_b[r]) if sigs_b[r] else None for r in rows_b]
    rka = [hash(sigs_a[r]) if sigs_a[r] else None for r in rows_a]
    # rows without any value in a shared column keep a unique negative key so they do not
    # get glued together, yet are still positioned by their neighbours
    rkb = [k if k is not None else ("empty", r) for k, r in zip(rkb, rows_b)]
    rka = [k if k is not None else ("empty", r) for k, r in zip(rka, rows_a)]

    def row_similar(i, j):
        sb, sa = sigs_b[rows_b[i]], sigs_a[rows_a[j]]
        if sb and sa and sb[0] == sa[0]:
            return True                                  # same leading identifier
        return _jaccard(set(sb), set(sa)) >= s.row_similarity

    row_entries, row_pairs_idx = _align(
        rkb, rka, row_similar, s.max_align_rows, warnings, f"{name}: rows", force_equal=True)
    row_entries = [[rows_b[i] if i is not None else None, rows_a[j] if j is not None else None, st]
                   for i, j, st in row_entries]
    row_pairs = {rows_b[i]: rows_a[j] for i, j in row_pairs_idx.items()}
    row_disp_b = {e[0]: k for k, e in enumerate(row_entries) if e[0] is not None}
    row_disp_a = {e[1]: k for k, e in enumerate(row_entries) if e[1] is not None}
    res.row_entries, res.col_entries = row_entries, col_entries

    # ---------------------------------------------------------------- cells
    def nav(b_row, a_row, b_col, a_col):
        r = row_disp_a.get(a_row) if a_row else None
        if r is None:
            r = row_disp_b.get(b_row, -1)
        c = col_disp_a.get(a_col) if a_col else None
        if c is None:
            c = col_disp_b.get(b_col, -1)
        return r, c

    def record(verdict, b_row, a_row, b_col, a_col, bcell, acell, scope):
        if verdict.change_type is None and not (verdict.compared and s.include_unchanged):
            if verdict.compared:
                counts[T.UNCHANGED] += 1
            return
        ctype = verdict.change_type or T.UNCHANGED
        counts[ctype] += 1
        b_ref = f"{column_letter(b_col)}{b_row}" if b_row and b_col else ""
        a_ref = f"{column_letter(a_col)}{a_row}" if a_row and a_col else ""
        col_idx = a_col or b_col
        nr, nc = nav(b_row, a_row, b_col, a_col)
        head = header_text(as_, ha, a_col) or header_text(bs, hb, b_col)
        changes.append(Change(
            sheet=name, kind="Cell", scope=scope, change_type=ctype, cell=a_ref or b_ref,
            before_ref=b_ref, after_ref=a_ref, row=a_row or b_row, column=column_letter(col_idx),
            col_index=col_idx, column_name=head, before=shown(bcell), after=shown(acell),
            status=verdict.status or "Unchanged", note=verdict.note, nav_row=nr, nav_col=nc))

    def cell_scope(b_row, a_row, b_col, a_col):
        if sheet_added or sheet_removed:
            return "Sheet"
        if (b_row is None) != (a_row is None):
            return "Row"
        return "Column"

    # aligned rows (including moved rows): compare the cells they share
    for b_row, a_row in row_pairs.items():
        if should_cancel and should_cancel():
            raise CompareCancelled()
        b_cells, a_cells = bs.cells.get(b_row, {}), as_.cells.get(a_row, {})
        for b_col, bcell in b_cells.items():
            a_col = col_pairs.get(b_col)
            if a_col is None:
                if s.detail_structural_cells and not is_empty(bcell, s):
                    record(classify_cell(bcell, None, s), b_row, None, b_col, None, bcell, None, "Column")
                continue
            acell = a_cells.get(a_col)
            record(classify_cell(bcell, acell, s), b_row, a_row, b_col, a_col, bcell, acell, "Cell")
        for a_col, acell in a_cells.items():
            b_col = inv_cols.get(a_col)
            if b_col is None:
                if s.detail_structural_cells and not is_empty(acell, s):
                    record(classify_cell(None, acell, s), None, a_row, None, a_col, None, acell, "Column")
            elif b_col not in b_cells:
                record(classify_cell(None, acell, s), b_row, a_row, b_col, a_col, None, acell, "Cell")

    # cells of rows that exist on one side only
    if s.detail_structural_cells:
        for b_row in rows_b:
            if b_row not in row_pairs:
                for b_col, bcell in bs.cells[b_row].items():
                    if not is_empty(bcell, s):
                        record(classify_cell(bcell, None, s), b_row, None, b_col, None, bcell, None,
                               cell_scope(b_row, None, b_col, None))
        paired_a = set(row_pairs.values())
        for a_row in rows_a:
            if a_row not in paired_a:
                for a_col, acell in as_.cells[a_row].items():
                    if not is_empty(acell, s):
                        record(classify_cell(None, acell, s), None, a_row, None, a_col, None, acell,
                               cell_scope(None, a_row, None, a_col))
    else:   # still count them so the summary stays truthful, without a record per cell
        for b_row in rows_b:
            if b_row not in row_pairs:
                counts[T.REMOVED] += sum(1 for c in bs.cells[b_row].values() if not is_empty(c, s))
        paired_a = set(row_pairs.values())
        for a_row in rows_a:
            if a_row not in paired_a:
                counts[T.ADDED] += sum(1 for c in as_.cells[a_row].values() if not is_empty(c, s))

    changed_rows = {c.row for c in changes if c.kind == "Cell" and c.scope == "Cell"}
    res.rows_modified = len(changed_rows)

    # ---------------------------------------------------------------- structure records
    if not (sheet_added or sheet_removed):
        if res.dims_before != res.dims_after:
            structure(T.DIMENSIONS, res.dims_before, res.dims_after,
                      "Used range (rows × columns) differs.")
        if res.empty_rows_before != res.empty_rows_after:
            structure(T.EMPTY_ROWS, str(res.empty_rows_before), str(res.empty_rows_after),
                      "Number of blank rows inside the used range differs.")

    removed_rows = [e[0] for e in row_entries if e[2] == "removed"]
    added_rows = [e[1] for e in row_entries if e[2] == "added"]
    for lo, hi in _runs(removed_rows):
        k = row_disp_b[lo]
        structure(T.ROW_REMOVED, f"Row {lo}" if lo == hi else f"Rows {lo}–{hi}", "",
                  f"{hi - lo + 1} row(s) exist only in Before.", row=lo, before_ref=f"{lo}:{hi}",
                  nav_row=k, status="Row removed")
    for lo, hi in _runs(added_rows):
        k = row_disp_a[lo]
        structure(T.ROW_ADDED, "", f"Row {lo}" if lo == hi else f"Rows {lo}–{hi}",
                  f"{hi - lo + 1} row(s) exist only in After.", row=lo, after_ref=f"{lo}:{hi}",
                  nav_row=k, status="Row added")
    for e in row_entries:
        if e[2] == "moved" and e[0] is not None:
            a_row = row_pairs[e[0]]
            structure(T.ROW_MOVED, f"Row {e[0]}", f"Row {a_row}",
                      "Identical row content found at a different position.", row=a_row,
                      before_ref=str(e[0]), after_ref=str(a_row), nav_row=row_disp_a[a_row],
                      status="Row moved")
    res.rows_removed, res.rows_added = len(removed_rows), len(added_rows)
    res.rows_moved = sum(1 for e in row_entries if e[2] == "moved" and e[0] is not None)

    for b_col, a_col, st in col_entries:
        if st == "removed":
            structure(T.COL_REMOVED, f"Column {column_letter(b_col)} “{header_text(bs, hb, b_col)}”", "",
                      "Column exists only in Before.", col=column_letter(b_col),
                      before_ref=column_letter(b_col), nav_col=col_disp_b[b_col], status="Column removed")
            res.cols_removed += 1
        elif st == "added":
            structure(T.COL_ADDED, "", f"Column {column_letter(a_col)} “{header_text(as_, ha, a_col)}”",
                      "Column exists only in After.", col=column_letter(a_col),
                      after_ref=column_letter(a_col), nav_col=col_disp_a[a_col], status="Column added")
            res.cols_added += 1
        elif st == "moved" and b_col is not None:
            a = col_pairs[b_col]
            structure(T.COL_MOVED, f"Column {column_letter(b_col)}", f"Column {column_letter(a)}",
                      f"Column “{header_text(bs, hb, b_col)}” changed position.", col=column_letter(a),
                      before_ref=column_letter(b_col), after_ref=column_letter(a),
                      nav_col=col_disp_a[a], status="Column moved")
            res.cols_moved += 1

    types_b = {c: Counter(_type_of(cell.value, s) for r, cells in bs.cells.items() if r != hb
                          for cc, cell in cells.items() if cc == c and not is_empty(cell, s))
               for c in col_pairs}
    types_a = {c: Counter(_type_of(cell.value, s) for r, cells in as_.cells.items() if r != ha
                          for cc, cell in cells.items() if cc == c and not is_empty(cell, s))
               for c in inv_cols}
    for b_col, a_col in col_pairs.items():
        old_head, new_head = header_text(bs, hb, b_col), header_text(as_, ha, a_col)
        if hb and ha and bk.get(hb, {}).get(b_col) != ak.get(ha, {}).get(a_col):
            structure(T.HEADER, old_head, new_head, "Same column, header text changed.",
                      col=column_letter(a_col), before_ref=f"{column_letter(b_col)}{hb}",
                      after_ref=f"{column_letter(a_col)}{ha}", row=ha,
                      nav_row=row_disp_a.get(ha, -1), nav_col=col_disp_a[a_col], status="Header changed")
            res.cols_renamed += 1
        tb, ta = types_b[b_col], types_a[a_col]
        if tb and ta and tb.most_common(1)[0][0] != ta.most_common(1)[0][0]:
            structure(T.COL_TYPE, tb.most_common(1)[0][0], ta.most_common(1)[0][0],
                      f"Dominant data type of column “{new_head or column_letter(a_col)}” changed.",
                      col=column_letter(a_col), before_ref=column_letter(b_col),
                      after_ref=column_letter(a_col), nav_col=col_disp_a[a_col], status="Type changed")

    for change in changes:
        if change.kind == "Structure":
            counts_key = "_structure"
            counts[counts_key] += 1
    res.structure_count = counts.pop("_structure", 0)
    res.counts = dict(counts)
    res.status = "Unchanged" if res.total_changes == 0 else "Modified"
    return res, changes


# ------------------------------------------------------------------- workbook level
def compare_workbooks(before: dict, after: dict, s, warnings, progress=None, should_cancel=None):
    """Compare two {name: SheetData} dictionaries. Returns (sheet results, changes)."""
    b_by_key = {n.casefold(): sd for n, sd in before.items()}
    a_by_key = {n.casefold(): sd for n, sd in after.items()}
    pairs = [(b_by_key[k], a_by_key[k]) for k in a_by_key if k in b_by_key]
    only_b = [sd for k, sd in b_by_key.items() if k not in a_by_key]
    only_a = [sd for k, sd in a_by_key.items() if k not in b_by_key]
    renamed = set()

    if s.detect_sheet_renames and only_b and only_a:
        content = {}
        for sd in only_b + only_a:
            content[id(sd)] = {(r, c, k) for r, row in sheet_keys(sd, s).items() for c, k in row.items()}
        scored = sorted(((_jaccard(content[id(b)], content[id(a)]), bi, ai)
                         for bi, b in enumerate(only_b) for ai, a in enumerate(only_a)
                         if content[id(b)] and content[id(a)]), reverse=True)
        used_b, used_a = set(), set()
        for score, bi, ai in scored:
            if score >= s.rename_threshold and bi not in used_b and ai not in used_a:
                used_b.add(bi)
                used_a.add(ai)
                pairs.append((only_b[bi], only_a[ai]))
                renamed.add(id(only_a[ai]))
        only_b = [sd for i, sd in enumerate(only_b) if i not in used_b]
        only_a = [sd for i, sd in enumerate(only_a) if i not in used_a]

    jobs = sorted(pairs, key=lambda p: p[1].index) + [(None, a) for a in only_a] + \
           [(b, None) for b in only_b]
    jobs.sort(key=lambda p: (p[1].index if p[1] else 10_000 + p[0].index))
    results, all_changes = [], []
    total = max(len(jobs), 1)

    # sheets that changed relative order: everything outside a longest increasing run
    ordered = sorted(pairs, key=lambda p: p[0].index)
    moved_sheets = _out_of_order([p[1].index for p in ordered], [id(p[1]) for p in ordered])

    for n, (b, a) in enumerate(jobs, 1):
        if should_cancel and should_cancel():
            raise CompareCancelled()
        res, changes = compare_sheet(b, a, s, warnings, should_cancel)
        extra = []

        def sheet_change(kind, before="", after="", note="", status="Structural"):
            extra.append(Change(sheet=res.name, kind="Structure", scope="Sheet", change_type=kind,
                                before=before, after=after, note=note, status=status))
        if b is None:
            res.status = "Added"
            sheet_change(T.SHEET_ADDED, "", a.name, "Worksheet exists only in After.", "Sheet added")
        elif a is None:
            res.status = "Removed"
            sheet_change(T.SHEET_REMOVED, b.name, "", "Worksheet exists only in Before.", "Sheet removed")
        else:
            if id(a) in renamed or b.name != a.name and b.name.casefold() != a.name.casefold():
                res.renamed = True
                sheet_change(T.SHEET_RENAMED, b.name, a.name,
                             "Matched by content similarity (names differ).", "Sheet renamed")
            elif b.name != a.name:
                res.renamed = True
                sheet_change(T.SHEET_RENAMED, b.name, a.name, "Letter case of the name changed.",
                             "Sheet renamed")
            if id(a) in moved_sheets:
                res.reordered = True
                sheet_change(T.SHEET_REORDERED, f"Position {b.index + 1}", f"Position {a.index + 1}",
                             "Worksheet order changed.", "Sheet reordered")
            if b.state != a.state:
                sheet_change(T.VISIBILITY, b.state, a.state, "Worksheet visibility changed.",
                             "Visibility changed")
        if res.status == "Unchanged" and res.total_changes:     # content changes only; renames,
            res.status = "Modified"                             # reordering and visibility are flags
        res.structure_count += len(extra)
        all_changes.extend(extra + changes)
        results.append(res)
        if progress:
            progress(n / total, f"Comparing “{res.name}”")
    return results, all_changes


def _out_of_order(after_positions, ids):
    """ids of items that are not part of a longest increasing subsequence."""
    n = len(after_positions)
    if n < 2:
        return set()
    best, prev = [1] * n, [-1] * n
    for i in range(n):
        for j in range(i):
            if after_positions[j] < after_positions[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    k = max(range(n), key=lambda i: best[i])
    keep = set()
    while k != -1:
        keep.add(ids[k])
        k = prev[k]
    return {i for i in ids if i not in keep}
