"""Data shapes shared by the reader, the engine, the reports and the UI."""

from dataclasses import asdict, dataclass, field


class ChangeType:
    # cell-level
    ADDED = "Added"
    REMOVED = "Removed"
    MODIFIED = "Modified"
    UNCHANGED = "Unchanged"
    FORMULA = "Formula Changed"
    FORMAT = "Formatting Changed"
    # structural
    SHEET_ADDED = "Sheet Added"
    SHEET_REMOVED = "Sheet Removed"
    SHEET_RENAMED = "Sheet Renamed"
    SHEET_REORDERED = "Sheet Reordered"
    VISIBILITY = "Visibility Changed"
    DIMENSIONS = "Dimensions Changed"
    EMPTY_ROWS = "Empty Rows Changed"
    ROW_ADDED = "Row Added"
    ROW_REMOVED = "Row Removed"
    ROW_MOVED = "Row Moved"
    COL_ADDED = "Column Added"
    COL_REMOVED = "Column Removed"
    COL_MOVED = "Column Moved"
    HEADER = "Header Renamed"
    COL_TYPE = "Column Type Changed"

    CELL_TYPES = (ADDED, REMOVED, MODIFIED, FORMULA, FORMAT, UNCHANGED)
    STRUCTURE_TYPES = (SHEET_ADDED, SHEET_REMOVED, SHEET_RENAMED, SHEET_REORDERED,
                       VISIBILITY, DIMENSIONS, EMPTY_ROWS, ROW_ADDED, ROW_REMOVED,
                       ROW_MOVED, COL_ADDED, COL_REMOVED, COL_MOVED, HEADER, COL_TYPE)
    ALL = CELL_TYPES + STRUCTURE_TYPES


@dataclass(frozen=True, slots=True)
class CellData:
    value: object = None            # cached/calculated value (or constant)
    formula: str | None = None      # formula text, including the leading "="
    fmt: tuple | None = None        # (("font", "Arial 10"), ...) when formatting is read


@dataclass
class SheetData:
    name: str
    index: int
    state: str = "visible"          # visible | hidden | veryHidden
    cells: dict = field(default_factory=dict)   # row -> {col -> CellData}

    @property
    def max_row(self) -> int:
        return max(self.cells, default=0)

    @property
    def max_col(self) -> int:
        return max((max(r) for r in self.cells.values() if r), default=0)


@dataclass
class FileInfo:
    path: str = ""
    name: str = ""
    size: int = 0
    modified: str = ""
    extension: str = ""
    sheet_count: int = 0
    sheet_names: list = field(default_factory=list)
    sha256: str = ""
    warnings: list = field(default_factory=list)
    unchanged_after_read: bool | None = None


@dataclass
class Change:
    id: int = 0
    sheet: str = ""
    kind: str = "Cell"              # Cell | Structure
    scope: str = "Cell"             # Cell | Row | Column | Sheet (where the change lives)
    change_type: str = ""
    cell: str = ""                  # reference shown in the log (After ref, else Before ref)
    before_ref: str = ""
    after_ref: str = ""
    row: int = 0
    column: str = ""
    col_index: int = 0
    column_name: str = ""           # header text of the column
    before: str = ""
    after: str = ""
    status: str = ""
    note: str = ""
    nav_row: int = -1               # row/column index inside the aligned viewer grid
    nav_col: int = -1


@dataclass
class SheetResult:
    name: str = ""                  # name used for display (After name when present)
    name_before: str = ""
    name_after: str = ""
    status: str = "Unchanged"       # Unchanged | Modified | Added | Removed
    renamed: bool = False
    reordered: bool = False
    visibility_before: str = ""
    visibility_after: str = ""
    position_before: int = 0
    position_after: int = 0
    dims_before: str = ""
    dims_after: str = ""
    empty_rows_before: int = 0
    empty_rows_after: int = 0
    counts: dict = field(default_factory=dict)     # change type -> number of records
    structure_count: int = 0
    rows_added: int = 0
    rows_removed: int = 0
    rows_moved: int = 0
    rows_modified: int = 0
    cols_added: int = 0
    cols_removed: int = 0
    cols_moved: int = 0
    cols_renamed: int = 0
    # aligned grid used by the viewer (not persisted in history)
    row_entries: list = field(default_factory=list)   # [[before_row|None, after_row|None, status]]
    col_entries: list = field(default_factory=list)

    @property
    def total_changes(self) -> int:
        cell = sum(n for t, n in self.counts.items() if t != ChangeType.UNCHANGED)
        return cell + self.structure_count

    @property
    def visibility_changed(self) -> bool:
        return bool(self.visibility_before and self.visibility_after
                    and self.visibility_before != self.visibility_after)

    @property
    def has_metadata_change(self) -> bool:
        return self.renamed or self.reordered or self.visibility_changed

    @property
    def status_text(self) -> str:
        parts = [] if self.status == "Unchanged" else [self.status]
        if self.renamed:
            parts.append("Renamed")
        if self.reordered:
            parts.append("Reordered")
        if self.visibility_changed:
            parts.append("Visibility changed")
        return " · ".join(parts) or "Unchanged"


@dataclass
class ComparisonResult:
    id: str = ""
    created: str = ""
    before: FileInfo = field(default_factory=FileInfo)
    after: FileInfo = field(default_factory=FileInfo)
    settings: dict = field(default_factory=dict)
    sheets: list = field(default_factory=list)
    changes: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    duration: float = 0.0
    status: str = "Completed"
    from_history: bool = False
    before_data: dict = field(default_factory=dict)   # sheet name -> SheetData (not persisted)
    after_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        data = {
            "id": self.id, "created": self.created,
            "before": asdict(self.before), "after": asdict(self.after),
            "settings": self.settings, "summary": self.summary,
            "warnings": self.warnings, "duration": self.duration, "status": self.status,
            "sheets": [{k: v for k, v in asdict(s).items()
                        if k not in ("row_entries", "col_entries")} for s in self.sheets],
            "changes": [asdict(c) for c in self.changes],
        }
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "ComparisonResult":
        result = cls(
            id=data.get("id", ""), created=data.get("created", ""),
            before=FileInfo(**data.get("before", {})), after=FileInfo(**data.get("after", {})),
            settings=data.get("settings", {}), summary=data.get("summary", {}),
            warnings=data.get("warnings", []), duration=data.get("duration", 0.0),
            status=data.get("status", "Completed"), from_history=True)
        result.sheets = [SheetResult(**s) for s in data.get("sheets", [])]
        result.changes = [Change(**c) for c in data.get("changes", [])]
        return result
