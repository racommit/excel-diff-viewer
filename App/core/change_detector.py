"""Classify what happened between one Before cell and the matching After cell."""

from dataclasses import dataclass

from App.core.models import CellData, ChangeType
from App.core.normalizer import display_value, make_key, normalize_formula


@dataclass(slots=True)
class Verdict:
    change_type: str | None      # None = nothing to report
    status: str = ""
    note: str = ""
    compared: bool = False       # both cells held something (counts as "unchanged" when equal)


def is_empty(cell: CellData | None, s) -> bool:
    return cell is None or (cell.formula is None and make_key(cell.value, s) is None)


def shown(cell: CellData | None) -> str:
    """Text shown for a cell: the formula when there is one, otherwise the value."""
    if cell is None:
        return ""
    return cell.formula if cell.formula else display_value(cell.value)


def alignment_key(cell: CellData, s):
    """Key used when aligning rows/columns. Formulas use their calculated value when known,
    so formulas that merely moved with their rows do not break the alignment."""
    if cell.formula:
        value_key = make_key(cell.value, s)
        return ("v", value_key) if value_key is not None else ("f", normalize_formula(cell.formula))
    return make_key(cell.value, s)


def classify_cell(before: CellData | None, after: CellData | None, s) -> Verdict:
    b_empty, a_empty = is_empty(before, s), is_empty(after, s)
    if b_empty and a_empty:
        return Verdict(None)
    if b_empty:
        return Verdict(ChangeType.ADDED, "New value in After",
                       _formula_note(after), compared=False)
    if a_empty:
        return Verdict(ChangeType.REMOVED, "Value missing in After",
                       _formula_note(before), compared=False)

    b_formula, a_formula = before.formula, after.formula
    if b_formula or a_formula:
        if b_formula and a_formula:
            if normalize_formula(b_formula) != normalize_formula(a_formula):
                return Verdict(ChangeType.FORMULA, "Formula text changed",
                               _calc_note(before, after, s), compared=True)
            # same formula: only a changed calculated value is worth reporting
            bk, ak = make_key(before.value, s), make_key(after.value, s)
            if bk is not None and ak is not None and bk != ak:
                return Verdict(ChangeType.MODIFIED, "Calculated value changed",
                               "Formula is identical; its result differs because inputs changed.",
                               compared=True)
        else:
            what = "Formula replaced by a constant" if b_formula else "Constant replaced by a formula"
            return Verdict(ChangeType.FORMULA, what, _calc_note(before, after, s), compared=True)
    elif make_key(before.value, s) != make_key(after.value, s):
        return Verdict(ChangeType.MODIFIED, "Value changed", compared=True)

    if s.compare_formatting and before.fmt != after.fmt:
        return Verdict(ChangeType.FORMAT, "Formatting changed", _format_note(before, after),
                       compared=True)
    return Verdict(None, compared=True)


def _formula_note(cell: CellData) -> str:
    if cell.formula:
        return f"Formula {cell.formula}; calculated value {display_value(cell.value) or '(not cached)'}."
    return ""


def _calc_note(before, after, s) -> str:
    if make_key(before.value, s) != make_key(after.value, s):
        return (f"Calculated value: {display_value(before.value) or '(empty)'} → "
                f"{display_value(after.value) or '(empty)'}.")
    return "Calculated value is the same."


def _format_note(before: CellData, after: CellData) -> str:
    b, a = dict(before.fmt or ()), dict(after.fmt or ())
    diffs = [f"{k}: {b.get(k)} → {a.get(k)}" for k in b if b.get(k) != a.get(k)]
    return "; ".join(diffs)
