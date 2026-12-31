"""Segmented pill theme switcher widget for ManiPDF."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QWidget,
)

_THEME_LIGHT = "Light"
_THEME_DARK = "Dark"


def _draw_sun_icon(color: str, size: int = 16) -> QIcon:
    """Render a crisp vector sun icon tinted to the requested color."""
    scale = 2
    px_size = size * scale
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    qcolor = QColor(color)
    pen = QPen(qcolor, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    cx = px_size / 2.0
    cy = px_size / 2.0
    radius = px_size * 0.19
    painter.drawEllipse(QPointF(cx, cy), radius, radius)

    inner_r = px_size * 0.30
    outer_r = px_size * 0.42
    for i in range(8):
        angle = math.radians(i * 45)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        painter.drawLine(
            QPointF(cx + cos_a * inner_r, cy + sin_a * inner_r),
            QPointF(cx + cos_a * outer_r, cy + sin_a * outer_r),
        )

    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


def _draw_moon_icon(color: str, size: int = 16) -> QIcon:
    """Render a crisp vector crescent moon icon tinted to the requested color."""
    scale = 2
    px_size = size * scale
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    qcolor = QColor(color)
    outer = QPainterPath()
    outer.addEllipse(
        QRectF(px_size * 0.18, px_size * 0.18, px_size * 0.64, px_size * 0.64)
    )
    cutout = QPainterPath()
    cutout.addEllipse(
        QRectF(px_size * 0.36, px_size * 0.10, px_size * 0.56, px_size * 0.56)
    )
    crescent = outer.subtracted(cutout)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(qcolor)
    painter.drawPath(crescent)

    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


class ThemeSegmentedToggle(QFrame):
    """Two-state segmented pill switcher for toggling Light and Dark themes."""

    themeChanged = Signal(str)

    def __init__(
        self,
        initial_theme: str = _THEME_DARK,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._current_theme: str = _THEME_DARK

        self.setObjectName("ThemeToggleTrack")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(38)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        self.light_btn = self._build_segment_button(_THEME_LIGHT)
        self.dark_btn = self._build_segment_button(_THEME_DARK)

        self.button_group.addButton(self.light_btn)
        self.button_group.addButton(self.dark_btn)
        self.button_group.buttonClicked.connect(self._on_button_clicked)

        layout.addWidget(self.light_btn, 1)
        layout.addWidget(self.dark_btn, 1)

        normalized = self._normalize_theme(initial_theme)
        self._apply_visual_state(normalized)

    def _build_segment_button(self, label: str) -> QPushButton:
        button = QPushButton(label, self)
        button.setObjectName("ThemeToggleButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setFixedHeight(30)
        button.setIconSize(QSize(14, 14))
        return button

    @staticmethod
    def _normalize_theme(theme: str) -> str:
        lowered = theme.strip().lower()
        if lowered == "light":
            return _THEME_LIGHT
        if lowered == "dark":
            return _THEME_DARK
        raise ValueError(f"Unsupported theme '{theme}'. Expected 'Light' or 'Dark'.")

    def current_theme(self) -> str:
        """Return the currently active theme name ('Light' or 'Dark')."""
        return self._current_theme

    def set_theme(self, theme: str) -> None:
        """Select the given theme ('Light' or 'Dark') and emit if changed."""
        normalized = self._normalize_theme(theme)
        changed = normalized != self._current_theme
        self._apply_visual_state(normalized)
        if changed:
            self.themeChanged.emit(self._current_theme)

    def _on_button_clicked(self, button: QAbstractButton) -> None:
        target = _THEME_LIGHT if button is self.light_btn else _THEME_DARK
        if target != self._current_theme:
            self._apply_visual_state(target)
            self.themeChanged.emit(self._current_theme)
        else:
            # Ensure visual state stays locked to active segment
            self._apply_visual_state(target)

    def _apply_visual_state(self, theme: str) -> None:
        self._current_theme = theme
        is_dark = theme == _THEME_DARK

        with QSignalBlocker(self.button_group):
            self.light_btn.setChecked(not is_dark)
            self.dark_btn.setChecked(is_dark)

        if is_dark:
            track_bg = "#1A1A1C"
            track_border = "#333336"
            inactive_text = "#9E9E9E"
            inactive_hover_bg = "rgba(255, 255, 255, 0.06)"
            inactive_hover_text = "#E0E0E0"
            active_bg = "#2E2E32"
            active_border = "#45454A"
            active_text = "#FFFFFF"
        else:
            track_bg = "#EBEBED"
            track_border = "#DCDCE0"
            inactive_text = "#616161"
            inactive_hover_bg = "rgba(0, 0, 0, 0.05)"
            inactive_hover_text = "#212121"
            active_bg = "#FFFFFF"
            active_border = "#D2D2D7"
            active_text = "#1A1A1A"

        self.light_btn.setIcon(
            _draw_sun_icon(active_text if not is_dark else inactive_text)
        )
        self.dark_btn.setIcon(
            _draw_moon_icon(active_text if is_dark else inactive_text)
        )

        self.setStyleSheet(
            f"""
            QFrame#ThemeToggleTrack {{
                background-color: {track_bg};
                border: 1px solid {track_border};
                border-radius: 8px;
            }}
            QPushButton#ThemeToggleButton {{
                background-color: transparent;
                color: {inactive_text};
                border: 1px solid transparent;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
                padding: 0px 8px;
            }}
            QPushButton#ThemeToggleButton:hover:!checked {{
                background-color: {inactive_hover_bg};
                color: {inactive_hover_text};
            }}
            QPushButton#ThemeToggleButton:checked {{
                background-color: {active_bg};
                color: {active_text};
                border: 1px solid {active_border};
                border-radius: 6px;
                font-weight: 600;
            }}
            """
        )
