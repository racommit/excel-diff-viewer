"""Locate bundled assets (works from source and from a PyInstaller build) and load the font."""

import sys
from pathlib import Path

from PyQt5.QtGui import QFont, QFontDatabase

FONT_FAMILY = "Inter"
_FALLBACKS = "Segoe UI"


def asset_path(*parts) -> Path:
    base = Path(getattr(sys, "_MEIPASS", "")) / "App" / "ui" if hasattr(sys, "_MEIPASS") \
        else Path(__file__).resolve().parent
    return base.joinpath("assets", *parts)


def load_fonts() -> str:
    """Register the bundled Inter font (offline) and return the family to use."""
    loaded = False
    for style in ("Regular", "Medium", "SemiBold", "Bold"):
        path = asset_path("fonts", f"Inter-{style}.ttf")
        if path.exists() and QFontDatabase.addApplicationFont(str(path)) >= 0:
            loaded = True
    return FONT_FAMILY if loaded else _FALLBACKS


def app_font(family: str, size: float = 10) -> QFont:
    font = QFont(family, int(size))
    font.setPointSizeF(size)
    font.setStyleStrategy(QFont.PreferAntialias)
    return font
