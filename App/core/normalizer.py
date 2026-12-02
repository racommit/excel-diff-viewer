"""Turn raw cell values into comparable keys and readable text.

Two values are "equal" when their keys are equal. The keys are built from the
user's comparison rules (whitespace, case, numeric precision, dates).
"""

import math
from datetime import date, datetime, time, timedelta
from decimal import Decimal


def make_key(value, s):
    """Comparable key for a value, or None when the value counts as empty."""
    if value is None:
        return None
    if isinstance(value, str):
        text = " ".join(value.split()) if s.ignore_whitespace else value
        if not s.case_sensitive:
            text = text.casefold()
        if text == "" and s.empty_string_as_empty:
            return None
        if s.numeric_text_equal:
            try:
                return _number_key(float(text.replace(",", "")), s)
            except ValueError:
                pass
        return ("s", text)
    if isinstance(value, bool):                 # before int: bool is an int subclass
        return ("b", value)
    if isinstance(value, (int, float, Decimal)):
        return _number_key(value, s)
    if isinstance(value, datetime):
        if s.normalize_dates:
            value = value.replace(microsecond=0)
            if value.time() == time(0, 0):
                return ("d", value.date().isoformat())
        return ("d", value.isoformat())
    if isinstance(value, date):
        return ("d", value.isoformat())
    if isinstance(value, time):
        return ("t", value.replace(microsecond=0).isoformat())
    if isinstance(value, timedelta):
        return ("td", round(value.total_seconds()))
    return ("o", str(value))


def _number_key(number, s):
    if isinstance(number, Decimal):
        number = float(number)
    if isinstance(number, float):
        if math.isnan(number):
            return ("n", "nan")
        if math.isinf(number):
            return ("n", "inf" if number > 0 else "-inf")
        if s.numeric_precision >= 0:
            number = round(number, s.numeric_precision)
        number += 0.0                           # -0.0 -> 0.0
    return ("n", number)                        # 1 == 1.0 in Python, so int/float match


def normalize_formula(formula: str) -> str:
    """Ignore spaces and letter case outside string literals."""
    out, in_quote = [], False
    for ch in (formula or "").strip().lstrip("="):
        if ch == '"':
            in_quote = not in_quote
            out.append(ch)
        elif in_quote:
            out.append(ch)
        elif not ch.isspace():
            out.append(ch.upper())
    return "".join(out)


def display_value(value) -> str:
    """Readable text for the log, viewer and reports."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float):
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return format(value, ".15g")
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0, 0) \
            else value.isoformat(sep=" ")
    if isinstance(value, (date, time)):
        return value.isoformat()
    return str(value)


def column_letter(index: int) -> str:
    letters = ""
    while index > 0:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def value_type(value) -> str:
    """Coarse data type used for the column-type comparison."""
    if isinstance(value, bool):
        return "Boolean"
    if isinstance(value, (int, float, Decimal)):
        return "Number"
    if isinstance(value, (datetime, date, time)):
        return "Date/Time"
    return "Text"
