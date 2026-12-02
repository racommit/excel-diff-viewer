"""Application start-up: fonts, splash screen with real loading steps, then the main window."""

import sys

from PyQt5.QtCore import QPropertyAnimation, Qt
from PyQt5.QtWidgets import QApplication


def run() -> int:
    if hasattr(Qt, "AA_EnableHighDpiScaling"):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    if hasattr(Qt, "AA_UseHighDpiPixmaps"):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    from App.ui.resources import app_font, load_fonts
    from App.ui.splash import SplashScreen

    family = load_fonts()
    app.setFont(app_font(family, 10))
    splash = SplashScreen(family)
    splash.show()
    app.processEvents()

    splash.set_progress(14, "Loading fonts…", 160)
    from App.settings.config import AppSettings
    AppSettings.load()
    splash.set_progress(32, "Reading settings…", 140)

    import openpyxl  # noqa: F401  (the slow import: do it while the splash is visible)
    try:
        import xlrd  # noqa: F401
    except ImportError:
        pass
    splash.set_progress(55, "Loading comparison engine…", 140)

    from PyQt5 import QtPrintSupport, QtSvg  # noqa: F401
    from App.output import report_generator  # noqa: F401
    splash.set_progress(74, "Preparing Excel and PDF reports…", 140)

    from App.ui.app import MainWindow
    splash.set_progress(88, "Building interface…", 60)
    window = MainWindow(family)
    splash.set_progress(100, "Ready", 320)

    window.setWindowOpacity(0.0)
    splash.finish(window)
    fade = QPropertyAnimation(window, b"windowOpacity", window)
    fade.setDuration(260)
    fade.setStartValue(0.0)
    fade.setEndValue(1.0)
    fade.start()
    window._fade = fade
    return app.exec_()
