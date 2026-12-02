"""Small stroke icons (24×24, rendered from inline SVG so they can be recoloured) and the logo."""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt5.QtSvg import QSvgRenderer

_PATHS = {
    "dashboard": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/>'
                 '<rect x="14" y="14" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "compare": '<rect x="3" y="4" width="7.5" height="16" rx="2"/><rect x="13.5" y="4" width="7.5" height="16" rx="2"/>',
    "history": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "settings": '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/>'
                '<circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    "upload": '<path d="M12 16V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3"/>',
    "swap": '<path d="M7 4L3 8l4 4M3 8h15M17 20l4-4-4-4M21 16H6"/>',
    "download": '<path d="M12 4v12M7.5 11.5L12 16l4.5-4.5M4 20h16"/>',
    "file": '<path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    "prev": '<path d="M15 6l-6 6 6 6"/>',
    "next": '<path d="M9 6l6 6-6 6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7"/>',
    "warn": '<path d="M12 4L2.5 20h19z"/><path d="M12 10v4.5M12 17.5h.01"/>',
    "folder": '<path d="M3 7a2 2 0 012-2h4l2 2.5h8a2 2 0 012 2V18a2 2 0 01-2 2H5a2 2 0 01-2-2z"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "open": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5"/>',
}
_cache = {}


def pixmap(name: str, color: str = "#111827", size: int = 18, ratio: float = 2.0) -> QPixmap:
    key = (name, color, size, ratio)
    if key not in _cache:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
               f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{_PATHS[name]}</svg>')
        px = QPixmap(int(size * ratio), int(size * ratio))
        px.fill(Qt.transparent)
        painter = QPainter(px)
        painter.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(svg.encode()).render(painter, QRectF(0, 0, px.width(), px.height()))
        painter.end()
        px.setDevicePixelRatio(ratio)
        _cache[key] = px
    return _cache[key]


def icon(name: str, color: str = "#111827", size: int = 18) -> QIcon:
    return QIcon(pixmap(name, color, size))


def logo_pixmap(size: int = 64, ratio: float = 2.0) -> QPixmap:
    """Two overlapping sheets inside a rounded square: the app mark."""
    px = QPixmap(int(size * ratio), int(size * ratio))
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(px.width() / 64.0, px.height() / 64.0)
    gradient = QLinearGradient(0, 0, 64, 64)
    gradient.setColorAt(0, QColor("#6366F1"))
    gradient.setColorAt(1, QColor("#4338CA"))
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(2, 2, 60, 60), 16, 16)
    p.fillPath(shape, gradient)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 235))
    p.drawRoundedRect(QRectF(15, 14, 20, 26), 4, 4)
    p.setBrush(QColor(199, 210, 254, 255))
    p.drawRoundedRect(QRectF(29, 24, 20, 26), 4, 4)
    p.setBrush(QColor("#4F46E5"))
    for y in (31, 37, 43):                       # rows on the front sheet
        p.drawRoundedRect(QRectF(33, y, 12, 2.4), 1.2, 1.2)
    p.end()
    px.setDevicePixelRatio(ratio)
    return px
