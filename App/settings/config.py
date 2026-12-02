"""User-configurable settings, stored as JSON in the application home folder."""

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def app_home() -> Path:
    """Folder for settings and comparison history (override with EXCEL_COMPARE_HOME)."""
    override = os.environ.get("EXCEL_COMPARE_HOME")
    home = Path(override) if override else Path.home() / ".excel_compare"
    home.mkdir(parents=True, exist_ok=True)
    return home


@dataclass
class CompareSettings:
    # --- value normalisation -------------------------------------------------
    ignore_whitespace: bool = True        # trim + collapse runs of spaces in text
    case_sensitive: bool = True
    numeric_precision: int = 9            # decimals compared; -1 = exact
    normalize_dates: bool = True          # date(2026,1,5) == datetime(2026,1,5,0,0)
    empty_string_as_empty: bool = True    # "" is treated like an empty cell
    numeric_text_equal: bool = False      # "1" equals 1
    # --- scope ---------------------------------------------------------------
    compare_formatting: bool = False
    include_unchanged: bool = False       # keep a record for every unchanged cell
    detail_structural_cells: bool = True  # list every cell of added/removed rows & columns
    # --- structure -----------------------------------------------------------
    header_row: int = 0                   # 0 = first non-empty row of each sheet
    detect_sheet_renames: bool = True
    rename_threshold: float = 0.6
    row_similarity: float = 0.4
    max_align_rows: int = 200000          # larger changed blocks fall back to positional


@dataclass
class ExportSettings:
    export_dir: str = ""
    report_title: str = "Excel Comparison Report"
    prepared_by: str = ""
    pdf_max_rows: int = 5000


@dataclass
class HistorySettings:
    store: bool = True
    limit: int = 200


@dataclass
class AppSettings:
    compare: CompareSettings = field(default_factory=CompareSettings)
    export: ExportSettings = field(default_factory=ExportSettings)
    history: HistorySettings = field(default_factory=HistorySettings)

    @staticmethod
    def path() -> Path:
        return app_home() / "settings.json"

    @classmethod
    def load(cls) -> "AppSettings":
        settings = cls()
        try:
            data = json.loads(cls.path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return settings
        for part in fields(settings):
            _merge(getattr(settings, part.name), data.get(part.name, {}))
        return settings

    def save(self) -> None:
        try:
            self.path().write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass

    def reset(self) -> None:
        self.compare = CompareSettings()
        self.export = ExportSettings()
        self.history = HistorySettings()


def _merge(target, values) -> None:
    """Copy known keys with the right type; ignore anything unexpected."""
    if not isinstance(values, dict):
        return
    for item in fields(target):
        if item.name not in values:
            continue
        current, new = getattr(target, item.name), values[item.name]
        if isinstance(current, bool) and isinstance(new, bool):
            setattr(target, item.name, new)
        elif isinstance(current, int) and not isinstance(current, bool) \
                and isinstance(new, int) and not isinstance(new, bool):
            setattr(target, item.name, new)
        elif isinstance(current, float) and isinstance(new, (int, float)) \
                and not isinstance(new, bool):
            setattr(target, item.name, float(new))
        elif isinstance(current, str) and isinstance(new, str):
            setattr(target, item.name, new)
