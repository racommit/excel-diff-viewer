"""File validation and metadata. Files are only ever opened for reading."""

import hashlib
import zipfile
from datetime import datetime
from pathlib import Path

from App.core.errors import CompareError
from App.core.models import FileInfo

SUPPORTED = (".xlsx", ".xlsm", ".xls")
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# package parts that exist in the file but are not compared
_UNSUPPORTED_PARTS = (
    ("xl/charts/", "charts"),
    ("xl/media/", "images"),
    ("xl/pivotTables/", "pivot tables"),
    ("xl/vbaProject.bin", "VBA macros"),
    ("xl/comments", "cell comments"),
    ("xl/threadedComments/", "threaded comments"),
    ("xl/externalLinks/", "external links"),
    ("xl/slicers/", "slicers"),
)


def sha256_of(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate(path) -> Path:
    """Raise CompareError with a human-readable message when the file cannot be compared."""
    path = Path(path)
    if not path.exists():
        raise CompareError(f"File not found: {path.name}")
    if not path.is_file():
        raise CompareError(f"{path.name} is not a file.")
    if path.name.startswith("~$"):
        raise CompareError(f"{path.name} is an Excel lock file, not a workbook. "
                           "Select the real workbook instead.")
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise CompareError(f"{path.name}: unsupported format '{ext or 'none'}'. "
                           f"Supported formats: {', '.join(SUPPORTED)}.")
    if path.stat().st_size == 0:
        raise CompareError(f"{path.name} is empty (0 bytes).")
    try:
        with open(path, "rb") as handle:
            head = handle.read(8)
    except OSError as exc:
        raise CompareError(f"{path.name} cannot be read: {exc.strerror or exc}") from exc
    if ext == ".xls":
        if head != _OLE_MAGIC:
            raise CompareError(f"{path.name} is not a valid .xls workbook.")
        try:
            import xlrd  # noqa: F401
        except ImportError as exc:
            raise CompareError("Reading .xls needs the 'xlrd' package (pip install xlrd). "
                               "Alternatively save the file as .xlsx.") from exc
    else:
        if head == _OLE_MAGIC:
            raise CompareError(f"{path.name} looks password-protected or encrypted. "
                               "Remove the password in Excel and try again.")
        if not zipfile.is_zipfile(path):
            raise CompareError(f"{path.name} is not a valid Excel workbook "
                               "(the file is damaged or has the wrong extension).")
        with zipfile.ZipFile(path) as package:
            if "xl/workbook.xml" not in package.namelist():
                raise CompareError(f"{path.name} does not contain an Excel workbook.")
    return path


def unsupported_features(path: Path) -> list[str]:
    if path.suffix.lower() == ".xls":
        return ["Legacy .xls: formulas and formatting are not available, values only."]
    found = []
    try:
        with zipfile.ZipFile(path) as package:
            names = package.namelist()
    except (OSError, zipfile.BadZipFile):
        return found
    for prefix, label in _UNSUPPORTED_PARTS:
        if any(n.startswith(prefix) for n in names):
            found.append(label)
    return [f"{path.name}: {', '.join(found)} present but not compared."] if found else []


def inspect(path) -> FileInfo:
    """Validate and collect the metadata shown before a comparison starts."""
    path = validate(path)
    stat = path.stat()
    info = FileInfo(
        path=str(path), name=path.name, size=stat.st_size,
        modified=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        extension=path.suffix.lower(), sha256=sha256_of(path),
        warnings=unsupported_features(path))
    info.sheet_names = _sheet_names(path)
    info.sheet_count = len(info.sheet_names)
    return info


def _sheet_names(path: Path) -> list[str]:
    try:
        if path.suffix.lower() == ".xls":
            import xlrd
            book = xlrd.open_workbook(str(path), on_demand=True)
            try:
                return list(book.sheet_names())
            finally:
                book.release_resources()
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True)
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()
    except Exception as exc:  # damaged workbooks surface many different exceptions
        raise CompareError(f"{path.name} could not be opened: {exc}") from exc


def format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"
