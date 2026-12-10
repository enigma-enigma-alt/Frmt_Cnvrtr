"""Light/dark theme handling.

We use Qt's "Fusion" style with our own colour palettes so the app looks the
same on Windows 10 and 11 (the native Windows 10 style has no dark mode).
"system" follows the Windows "app mode" setting and updates live when it changes.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

ACCENT_LIGHT = "#2f6fdf"
ACCENT_DARK = "#6c9bff"


def windows_prefers_dark() -> bool:
    """Read Windows' 'Choose your app mode' setting. Defaults to light."""
    hints = QGuiApplication.styleHints()
    scheme = hints.colorScheme() if hints is not None else Qt.ColorScheme.Unknown
    if scheme == Qt.ColorScheme.Dark:
        return True
    if scheme == Qt.ColorScheme.Light:
        return False
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return int(value) == 0
        except OSError:
            pass
    return False


def resolve(mode: str) -> str:
    """Turn 'system'/'light'/'dark' into the concrete 'light' or 'dark'."""
    if mode == "system":
        return "dark" if windows_prefers_dark() else "light"
    return "dark" if mode == "dark" else "light"


def _palette(dark: bool) -> QPalette:
    p = QPalette()
    if dark:
        c = {
            "window": "#1f2126", "base": "#2b2e35", "alt": "#262930",
            "text": "#e8eaed", "button": "#30333b", "mid": "#4a4f59",
            "disabled": "#7d828c", "accent": ACCENT_DARK, "hl_text": "#0d1117",
            "tooltip": "#2a2d34",
        }
    else:
        c = {
            "window": "#f4f5f7", "base": "#ffffff", "alt": "#f0f2f5",
            "text": "#1b1d21", "button": "#ffffff", "mid": "#c9ced6",
            "disabled": "#9aa0a8", "accent": ACCENT_LIGHT, "hl_text": "#ffffff",
            "tooltip": "#ffffff",
        }
    role = QPalette.ColorRole
    p.setColor(role.Window, QColor(c["window"]))
    p.setColor(role.WindowText, QColor(c["text"]))
    p.setColor(role.Base, QColor(c["base"]))
    p.setColor(role.AlternateBase, QColor(c["alt"]))
    p.setColor(role.Text, QColor(c["text"]))
    p.setColor(role.Button, QColor(c["button"]))
    p.setColor(role.ButtonText, QColor(c["text"]))
    p.setColor(role.ToolTipBase, QColor(c["tooltip"]))
    p.setColor(role.ToolTipText, QColor(c["text"]))
    p.setColor(role.PlaceholderText, QColor(c["disabled"]))
    p.setColor(role.Highlight, QColor(c["accent"]))
    p.setColor(role.HighlightedText, QColor(c["hl_text"]))
    p.setColor(role.Link, QColor(c["accent"]))
    p.setColor(role.Mid, QColor(c["mid"]))
    p.setColor(role.Midlight, QColor(c["alt"]))
    p.setColor(role.Dark, QColor(c["mid"]))
    p.setColor(role.Light, QColor(c["base"]))
    p.setColor(role.BrightText, QColor("#ff5c5c"))
    group = QPalette.ColorGroup.Disabled
    for r in (role.WindowText, role.Text, role.ButtonText):
        p.setColor(group, r, QColor(c["disabled"]))
    return p


def stylesheet(dark: bool) -> str:
    accent = ACCENT_DARK if dark else ACCENT_LIGHT
    border = "#3a3e46" if dark else "#c9ced6"
    zone_bg = "#1a1c21" if dark else "#fbfcfd"
    zone_hover = "#22262e" if dark else "#eef3fd"
    muted = "#9aa0a8" if dark else "#5f6670"
    indicator = "#9aa0a8" if dark else "#7a818b"
    field = "#2b2e35" if dark else "#ffffff"
    return f"""
    QWidget {{ font-size: 10pt; }}
    #DropZone {{
        border: 2px dashed {border}; border-radius: 12px; background: {zone_bg};
    }}
    #DropZone[hover="true"] {{ border-color: {accent}; background: {zone_hover}; }}
    #DropZoneTitle {{ font-size: 13pt; font-weight: 600; }}
    #UpdateBanner {{ background: {zone_hover}; border: 1px solid {accent}; border-radius: 8px; }}
    #Muted {{ color: {muted}; }}
    QPushButton {{
        padding: 6px 14px; border-radius: 6px; border: 1px solid {border};
    }}
    QPushButton#Primary {{
        background: {accent}; color: {"#0d1117" if dark else "#ffffff"};
        border: none; font-weight: 600; padding: 8px 22px;
    }}
    QPushButton#Primary:disabled {{ background: {border}; color: {muted}; }}
    QRadioButton::indicator {{
        width: 14px; height: 14px; border-radius: 8px;
        border: 1px solid {indicator}; background: {field};
    }}
    QRadioButton::indicator:checked {{
        width: 8px; height: 8px; border: 4px solid {accent}; background: {field};
    }}
    QRadioButton::indicator:disabled {{ border-color: {border}; }}
    QRadioButton::indicator:checked:disabled {{ border-color: {muted}; }}
    """


def apply_theme(app: QApplication, mode: str) -> str:
    """Apply a theme; returns the concrete theme used ('light' or 'dark')."""
    concrete = resolve(mode)
    dark = concrete == "dark"
    app.setStyle("Fusion")
    app.setPalette(_palette(dark))
    app.setStyleSheet(stylesheet(dark))
    return concrete
