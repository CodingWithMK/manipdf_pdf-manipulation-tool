"""PySide6 desktop GUI for ManiPDF."""

from __future__ import annotations

import re
import sys
import tempfile
import traceback
from collections.abc import Callable
from functools import lru_cache, partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QObject,
    QPointF,
    QPropertyAnimation,
    QRunnable,
    QSignalBlocker,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from manipdf.core import utils
from manipdf.core.runtime import get_bundle_root
from manipdf.gui.widgets import ThemeSegmentedToggle

# --- Styles & Constants ---
ACCENT_RED = "#E53935"
DARK_BG = "#1E1E1E"
DARK_SIDEBAR = "#252526"
LIGHT_BG = "#FAFAFA"
LIGHT_SIDEBAR = "#FFFFFF"

INPUT_HEIGHT = 38
INPUT_MAX_WIDTH = 520
DROP_ZONE_HEIGHT = 135
DROP_ZONE_COMPACT_HEIGHT = 105

STYLE_SHEET = """
QMainWindow {
    background-color: %BG_COLOR%;
}

QWidget#Sidebar {
    background-color: %SIDEBAR_COLOR%;
    border-right: 1px solid %BORDER_COLOR%;
}

QFrame#SidebarFooter {
    background-color: transparent;
    border-top: 1px solid %BORDER_COLOR%;
}

QLabel#SidebarFooterLabel {
    color: %DESC_COLOR%;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
}

QPushButton#SidebarButton {
    background-color: transparent;
    color: %TEXT_COLOR%;
    border: none;
    text-align: left;
    padding: 12px 20px;
    font-size: 14px;
    font-weight: 500;
}

QPushButton#SidebarButton:hover {
    background-color: %HOVER_COLOR%;
}

QPushButton#SidebarButton[active="true"] {
    color: %ACCENT_RED%;
    font-weight: bold;
    background-color: %HOVER_COLOR%;
}

QWidget#SidebarActiveIndicator {
    background-color: %ACCENT_RED%;
}

QPushButton#PrimaryButton {
    background-color: %ACCENT_RED%;
    color: white;
    border: none;
    border-radius: 6px;
    padding: 10px 22px;
    font-weight: bold;
    font-size: 14px;
    min-height: 18px;
}

QPushButton#PrimaryButton:hover {
    background-color: #C62828;
}

QPushButton#PrimaryButton:pressed {
    background-color: #B71C1C;
}

QPushButton#PrimaryButton:disabled {
    background-color: #EF9A9A;
    color: #EEEEEE;
}

QFrame#DropZone {
    border: 2px dashed %BORDER_COLOR%;
    border-radius: 10px;
    background-color: %DROP_ZONE_BG%;
}

QFrame#DropZone[hover="true"] {
    border: 2px dashed %ACCENT_RED%;
    background-color: %HOVER_COLOR%;
}

QLabel {
    color: %TEXT_COLOR%;
}

QLabel#HeaderTitle {
    color: %TEXT_COLOR%;
    font-size: 24px;
    font-weight: bold;
}

QLabel#HeaderDesc {
    color: %DESC_COLOR%;
    font-size: 13px;
}

QLabel#TabDesc {
    color: %DESC_COLOR%;
    font-size: 13px;
}

QLabel#FieldLabel {
    color: %TEXT_COLOR%;
    font-size: 13px;
    font-weight: 500;
}

QTabWidget::pane {
    border: none;
    border-top: 1px solid %BORDER_COLOR%;
    background-color: transparent;
}

QTabBar::tab {
    background-color: transparent;
    color: %TAB_INACTIVE_COLOR%;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 500;
    border-bottom: 2px solid transparent;
}

QTabBar::tab:hover {
    color: %TAB_HOVER_COLOR%;
}

QTabBar::tab:selected {
    color: %ACCENT_RED%;
    font-weight: 600;
    border-bottom: 2px solid %ACCENT_RED%;
}

QLineEdit {
    background-color: %INPUT_BG%;
    color: %TEXT_COLOR%;
    border: 1px solid %BORDER_COLOR%;
    padding: 6px 12px;
    border-radius: 6px;
    font-size: 13px;
}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid %ACCENT_RED%;
}

QLineEdit::placeholder {
    color: %PLACEHOLDER_COLOR%;
}

QSpinBox, QDoubleSpinBox {
    background-color: %INPUT_BG%;
    color: %TEXT_COLOR%;
    border: 1px solid %BORDER_COLOR%;
    padding: 6px 28px 6px 12px;
    border-radius: 6px;
    font-size: 13px;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 24px;
    border: 1px solid %BORDER_COLOR%;
    border-top-right-radius: 6px;
    background-color: %STEPPER_BG%;
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 24px;
    border: 1px solid %BORDER_COLOR%;
    border-top: none;
    border-bottom-right-radius: 6px;
    background-color: %STEPPER_BG%;
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: %STEPPER_HOVER%;
}

QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
    background-color: %STEPPER_PRESSED%;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("%UP_ARROW_URL%");
    width: 10px;
    height: 10px;
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("%DOWN_ARROW_URL%");
    width: 10px;
    height: 10px;
}

QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {
    image: url("%UP_ARROW_DISABLED_URL%");
}

QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {
    image: url("%DOWN_ARROW_DISABLED_URL%");
}

QComboBox {
    background-color: %INPUT_BG%;
    color: %TEXT_COLOR%;
    border: 1px solid %BORDER_COLOR%;
    padding: 8px 32px 8px 12px;
    border-radius: 6px;
    font-size: 13px;
}

QComboBox:hover {
    border-color: %ARROW_COLOR%;
}

QComboBox::drop-down {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 28px;
    border: 1px solid %BORDER_COLOR%;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background-color: %STEPPER_BG%;
}

QComboBox::drop-down:hover {
    background-color: %STEPPER_HOVER%;
}

QComboBox::down-arrow {
    image: url("%COMBO_ARROW_URL%");
    width: 12px;
    height: 12px;
}

QComboBox QAbstractItemView {
    background-color: %INPUT_BG%;
    color: %TEXT_COLOR%;
    selection-background-color: %ACCENT_RED%;
    selection-color: #FFFFFF;
    border: 1px solid %BORDER_COLOR%;
    border-radius: 6px;
    padding: 4px;
    outline: 0px;
}

QComboBox QAbstractItemView::item {
    min-height: 28px;
    padding: 4px 10px;
    border-radius: 4px;
}

QComboBox QAbstractItemView::item:hover {
    background-color: %HOVER_COLOR%;
    color: %TEXT_COLOR%;
}

QCheckBox {
    color: %TEXT_COLOR%;
    spacing: 8px;
    font-size: 13px;
}

QListWidget {
    background-color: %INPUT_BG%;
    color: %TEXT_COLOR%;
    border: 1px solid %BORDER_COLOR%;
    border-radius: 6px;
    padding: 4px;
}

QScrollArea {
    background-color: %SCROLL_BG%;
    border: 1px solid %BORDER_COLOR%;
    border-radius: 6px;
}
"""


# --- Layout & Icon Helpers ---


@lru_cache(maxsize=16)
def _get_chevron_icon_url(direction: str, color: str, size: int = 24) -> str:
    """Render a crisp anti-aliased chevron PNG and return its POSIX path for QSS."""
    icon_dir = Path(tempfile.gettempdir()) / "manipdf_gui_icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    safe_color = color.lstrip("#").lower()
    icon_path = icon_dir / f"chevron_{direction}_{safe_color}_{size}.png"

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(
        QColor(color),
        max(2.2, size * 0.12),
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)

    path = QPainterPath()
    if direction == "up":
        path.moveTo(QPointF(size * 0.22, size * 0.64))
        path.lineTo(QPointF(size * 0.50, size * 0.34))
        path.lineTo(QPointF(size * 0.78, size * 0.64))
    else:
        path.moveTo(QPointF(size * 0.22, size * 0.36))
        path.lineTo(QPointF(size * 0.50, size * 0.66))
        path.lineTo(QPointF(size * 0.78, size * 0.36))
    painter.drawPath(path)
    painter.end()

    pixmap.save(str(icon_path), "PNG")
    return icon_path.as_posix()


def _configure_tab_layout(layout: QVBoxLayout) -> None:
    """Apply standardized margins, spacing, and top alignment to a tab layout."""
    layout.setContentsMargins(24, 20, 24, 24)
    layout.setSpacing(14)
    layout.setAlignment(Qt.AlignmentFlag.AlignTop)


def _create_field_group(label_text: str, widget: QWidget) -> QWidget:
    """Pair a field label tightly above its input widget with zero outer margins."""
    container = QWidget()
    container.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )
    group_layout = QVBoxLayout(container)
    group_layout.setContentsMargins(0, 0, 0, 0)
    group_layout.setSpacing(6)

    label = QLabel(label_text)
    label.setObjectName("FieldLabel")
    group_layout.addWidget(label)
    group_layout.addWidget(widget)

    container.label = label  # type: ignore[attr-defined]
    container.field_widget = widget  # type: ignore[attr-defined]
    return container


def _create_action_row(button: QPushButton) -> QHBoxLayout:
    """Right-align a primary action button with consistent top separation."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 12, 0, 0)
    row.setSpacing(0)
    row.addStretch(1)
    row.addWidget(button)
    return row


def _create_description_label(text: str) -> QLabel:
    """Create a consistently styled tab description label."""
    label = QLabel(text)
    label.setObjectName("TabDesc")
    label.setWordWrap(True)
    return label


def _configure_text_input(
    line_edit: QLineEdit,
    placeholder: str = "",
    max_width: int = INPUT_MAX_WIDTH,
) -> QLineEdit:
    """Apply consistent height and bounded width to a single-line input."""
    line_edit.setFixedHeight(INPUT_HEIGHT)
    line_edit.setMaximumWidth(max_width)
    if placeholder:
        line_edit.setPlaceholderText(placeholder)
    return line_edit


# --- Async Worker Pattern ---


class WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)


class PdfWorker(QRunnable):
    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            # Only functional arguments are passed here
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as e:
            err_msg = f"{e}\n\n{traceback.format_exc()}"
            print(f"Worker Error: {err_msg}")
            self.signals.error.emit(str(e))


# --- Custom Widgets ---


class ToastNotification(QWidget):
    def __init__(
        self,
        parent_window: QWidget,
        message: str,
        toast_type: str = "success",
    ) -> None:
        super().__init__(
            parent_window,
            Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        container = QFrame()
        bg_color = (
            "rgba(76, 175, 80, 230)"
            if toast_type == "success"
            else "rgba(244, 67, 54, 230)"
        )
        container.setStyleSheet(f"background-color: {bg_color}; border-radius: 10px;")
        container_layout = QHBoxLayout(container)
        container_layout.setContentsMargins(20, 15, 20, 15)

        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(
            "color: white; font-weight: bold; font-size: 14px; background: transparent;"
        )
        container_layout.addWidget(label)

        layout.addWidget(container)
        self.setFixedWidth(500)
        self.adjustSize()

        p_geo = parent_window.geometry()
        x = p_geo.x() + (p_geo.width() - self.width()) // 2
        y = p_geo.y() + p_geo.height() - self.height() - 80
        self.move(x, y)

        self.opacity_anim = QPropertyAnimation(self, b"windowOpacity")
        self.opacity_anim.setDuration(400)
        self.setWindowOpacity(0)
        self.show()
        self.opacity_anim.setStartValue(0)
        self.opacity_anim.setEndValue(1)
        self.opacity_anim.start()
        QTimer.singleShot(5000, self.fade_out)

    def fade_out(self) -> None:
        self.opacity_anim.setDirection(QPropertyAnimation.Direction.Backward)
        self.opacity_anim.finished.connect(self.deleteLater)
        self.opacity_anim.start()


class SidebarButton(QPushButton):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setObjectName("SidebarButton")
        self.setCheckable(True)
        self.setProperty("active", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(50)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.indicator = QWidget()
        self.indicator.setObjectName("SidebarActiveIndicator")
        self.indicator.setFixedWidth(4)
        self.indicator.setVisible(False)
        layout.addWidget(self.indicator)
        layout.addSpacing(16)
        layout.addStretch()

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        self.indicator.setVisible(active)
        self.style().unpolish(self)
        self.style().polish(self)


class FileDropZone(QFrame):
    files_dropped = Signal(list)

    def __init__(self, multiple: bool = True, compact: bool = False) -> None:
        super().__init__()
        self.multiple = multiple
        self.compact = compact
        self.setObjectName("DropZone")
        self.setProperty("hover", False)
        self.setAcceptDrops(True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setFixedHeight(DROP_ZONE_COMPACT_HEIGHT if compact else DROP_ZONE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.label = QLabel("Drag and drop PDF files here\nor click to browse")
        self.label.setObjectName("HeaderDesc")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("background: transparent;")
        layout.addWidget(self.label)

    def mousePressEvent(self, event: Any) -> None:
        if self.multiple:
            files, _ = QFileDialog.getOpenFileNames(
                self,
                "Select PDF Files",
                "",
                "PDF Files (*.pdf);;All Files (*)",
            )
        else:
            file, _ = QFileDialog.getOpenFileName(
                self,
                "Select PDF File",
                "",
                "PDF Files (*.pdf);;All Files (*)",
            )
            files = [file] if file else []
        if files:
            self.files_dropped.emit([Path(f) for f in files])

    def dragEnterEvent(self, event: Any) -> None:
        if event.mimeData().hasUrls():
            self.setProperty("hover", True)
            self.style().unpolish(self)
            self.style().polish(self)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: Any) -> None:
        self.setProperty("hover", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragMoveEvent(self, event: Any) -> None:
        event.accept()

    def dropEvent(self, event: Any) -> None:
        self.setProperty("hover", False)
        self.style().unpolish(self)
        self.style().polish(self)
        files = [Path(u.toLocalFile()) for u in event.mimeData().urls()]
        if not self.multiple and len(files) > 1:
            files = files[:1]
        self.files_dropped.emit(files)


# --- Base Panels ---


class BasePanel(QWidget):
    def __init__(self, title: str, description: str) -> None:
        super().__init__()
        panel_layout = QVBoxLayout(self)
        panel_layout.setContentsMargins(30, 24, 30, 24)
        panel_layout.setSpacing(14)

        header_layout = QVBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("HeaderTitle")
        desc_label = QLabel(description)
        desc_label.setObjectName("HeaderDesc")
        header_layout.addWidget(title_label)
        header_layout.addWidget(desc_label)
        panel_layout.addLayout(header_layout)

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.addLayout(self.content_layout, 1)

    def show_toast(self, message: str, toast_type: str = "success") -> None:
        ToastNotification(self.window(), message, toast_type)


class ToolTab(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.content_layout = QVBoxLayout(self)
        _configure_tab_layout(self.content_layout)
        self._is_busy = False

    _configure_tab_layout = staticmethod(_configure_tab_layout)
    _create_field_group = staticmethod(_create_field_group)
    _create_action_row = staticmethod(_create_action_row)

    def run_task(
        self,
        btn: QPushButton,
        loading_text: str,
        fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Standardized way to run a background PDF task with guaranteed cleanup."""
        if self._is_busy:
            return

        # Pop GUI context before passing kwargs to the functional worker
        self._task_context = kwargs.pop("gui_context", {})

        self._is_busy = True
        self._active_btn = btn
        self._original_btn_text = btn.text()

        btn.setEnabled(False)
        btn.setText("⏳ " + loading_text)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        worker = PdfWorker(fn, *args, **kwargs)
        worker.signals.finished.connect(self._handle_task_finished)
        worker.signals.error.connect(self._handle_task_error)
        QThreadPool.globalInstance().start(worker)

    @Slot(object)
    def _handle_task_finished(self, result: Any) -> None:
        self._cleanup_ui()
        self.on_task_success(result)

    @Slot(str)
    def _handle_task_error(self, error_msg: str) -> None:
        self._cleanup_ui()
        self.on_task_error(error_msg)

    def _cleanup_ui(self) -> None:
        self._is_busy = False
        if hasattr(self, "_active_btn") and self._active_btn:
            self._active_btn.setEnabled(True)
            self._active_btn.setText(self._original_btn_text)
        QApplication.restoreOverrideCursor()

    success_callback: Callable[[Any], None] | None = None

    def on_task_success(self, result: Any) -> None:
        if self.success_callback is not None:
            self.success_callback(result)

    def on_task_error(self, error_msg: str) -> None:
        if hasattr(self, "parent_panel"):
            self.parent_panel.show_toast(f"Error: {error_msg}", "error")


# --- Organization Tools ---


class MergeTab(ToolTab):
    def __init__(self, parent_panel: BasePanel) -> None:
        super().__init__()
        self.parent_panel = parent_panel
        self.content_layout.addWidget(
            _create_description_label(
                "Combine multiple PDF files into one sequential document."
            )
        )
        self.drop_zone = FileDropZone(multiple=True)
        self.content_layout.addWidget(self.drop_zone)

        list_section = QVBoxLayout()
        list_section.setContentsMargins(0, 0, 0, 0)
        list_section.setSpacing(6)
        list_label = QLabel("Selected Files (Drag to reorder):")
        list_label.setObjectName("FieldLabel")
        self.file_list = QListWidget()
        self.file_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.file_list.setMinimumHeight(140)
        self.file_list.setCursor(Qt.CursorShape.PointingHandCursor)
        list_section.addWidget(list_label)
        list_section.addWidget(self.file_list, 1)
        self.content_layout.addLayout(list_section, 1)

        self.action_btn = QPushButton("Merge Files")
        self.action_btn.setObjectName("PrimaryButton")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self.run)
        self.content_layout.addLayout(_create_action_row(self.action_btn))

        self.drop_zone.files_dropped.connect(self.add_files)
        self.selected_files: list[Path] = []

    def add_files(self, paths: list[Path]) -> None:
        for p in paths:
            if p not in self.selected_files:
                self.selected_files.append(p)
                self.file_list.addItem(p.name)

    def run(self) -> None:
        from manipdf.core import organization

        if not self.selected_files or self._is_busy:
            return
        output, _ = QFileDialog.getSaveFileName(
            self, "Save Merged PDF", "merged.pdf", "PDF Files (*.pdf)"
        )
        if not output:
            return
        ordered = []
        for i in range(self.file_list.count()):
            name = self.file_list.item(i).text()
            for p in self.selected_files:
                if p.name == name:
                    ordered.append(p)
                    break
        self.run_task(
            self.action_btn,
            "Merging...",
            organization.merge_pdfs,
            ordered,
            Path(output),
            gui_context={"out": output},
        )

    def on_task_success(self, result: Any) -> None:
        self.file_list.clear()
        self.selected_files = []
        self.parent_panel.show_toast(
            f"PDFs merged successfully to:\n{self._task_context['out']}"
        )


class SplitTab(ToolTab):
    def __init__(self, parent_panel: BasePanel) -> None:
        super().__init__()
        self.parent_panel = parent_panel
        self.content_layout.addWidget(
            _create_description_label("Split a PDF into individual pages.")
        )
        self.drop_zone = FileDropZone(multiple=False)
        self.content_layout.addWidget(self.drop_zone)
        self.file_path: Path | None = None

        self.action_btn = QPushButton("Split PDF")
        self.action_btn.setObjectName("PrimaryButton")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self.run)
        self.content_layout.addLayout(_create_action_row(self.action_btn))
        self.content_layout.addStretch(1)

        self.drop_zone.files_dropped.connect(self.set_file)

    def set_file(self, paths: list[Path]) -> None:
        if paths:
            self.file_path = paths[0]
            self.drop_zone.label.setText(f"Selected: {self.file_path.name}")

    def run(self) -> None:
        from manipdf.core import organization

        if not self.file_path or self._is_busy:
            return
        output_dir = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if not output_dir:
            return
        self.run_task(
            self.action_btn,
            "Splitting...",
            organization.split_pdf,
            self.file_path,
            Path(output_dir),
            gui_context={"out": output_dir},
        )

    def on_task_success(self, result: Any) -> None:
        self.file_path = None
        self.drop_zone.label.setText("Drag and drop PDF files here\nor click to browse")
        self.parent_panel.show_toast(
            f"PDF split into directory:\n{self._task_context['out']}"
        )


class SelectiveExtractTab(ToolTab):
    PAGE_WIDTH = 190

    def __init__(self, parent_panel: BasePanel) -> None:
        super().__init__()
        self.parent_panel = parent_panel
        self.file_path: Path | None = None
        self._page_count = 0
        self._generation = 0
        self._window = (0, 0)

        self.content_layout.addWidget(
            _create_description_label(
                "Select specific page intervals to extract into a new document."
            )
        )

        self.drop_zone = FileDropZone(multiple=False, compact=True)
        self.drop_zone.files_dropped.connect(self.load_pdf)
        self.content_layout.addWidget(self.drop_zone)

        # Viewer Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setMinimumHeight(200)
        self.viewer_widget = QWidget()
        self.viewer_layout = QHBoxLayout(self.viewer_widget)
        self.viewer_layout.setContentsMargins(10, 10, 10, 10)
        self.viewer_layout.setSpacing(20)
        self.viewer_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.scroll_area.setWidget(self.viewer_widget)
        self.content_layout.addWidget(self.scroll_area, 1)

        # Input Area
        self.intervals_input = _configure_text_input(
            QLineEdit(), placeholder="Enter ranges or page numbers..."
        )
        self.intervals_input.textChanged.connect(self.validate_input)
        intervals_group = _create_field_group(
            "Page Intervals (e.g., 1-5, 8, 11-13):", self.intervals_input
        )
        self.input_label: QLabel = intervals_group.label  # type: ignore[attr-defined]
        self.content_layout.addWidget(intervals_group)

        # Separate pages checkbox
        self.separate_pages_checkbox = QCheckBox(
            "Extract each page as separate PDF file\n"
            "(Creates individual files named: "
            "originalname_p001.pdf, originalname_p002.pdf, ...)"
        )
        self.separate_pages_checkbox.setToolTip(
            "When enabled, each selected page is saved as an individual PDF file "
            "inside a folder you choose. When disabled (default), all pages are "
            "combined into a single PDF."
        )
        self.content_layout.addWidget(self.separate_pages_checkbox)

        self.action_btn = QPushButton("Extract Selected Pages")
        self.action_btn.setObjectName("PrimaryButton")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self.run)
        self.content_layout.addLayout(_create_action_row(self.action_btn))

        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(80)
        self._scroll_timer.timeout.connect(self._refresh_preview)
        bar = self.scroll_area.horizontalScrollBar()
        bar.valueChanged.connect(self._schedule)
        bar.rangeChanged.connect(self._schedule)

    @Slot()
    def _schedule(self) -> None:
        self._scroll_timer.start()

    def load_pdf(self, paths: list[Path]) -> None:
        if not paths:
            return
        if self._is_busy and self._task_context.get("mode") != "loading_thumbnails":
            self.parent_panel.show_toast("Wait for extraction to finish.", "error")
            return
        self._generation += 1
        self.file_path = paths[0]
        self.drop_zone.label.setText(f"Selected: {self.file_path.name}")
        self.intervals_input.clear()
        self._page_count = 0
        self._window = (0, 0)
        self.clear_viewer()
        self.viewer_layout.setContentsMargins(10, 10, 10, 10)
        self.viewer_widget.setMinimumWidth(0)
        self.scroll_area.horizontalScrollBar().setValue(0)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        if self._is_busy or not self.file_path:
            return
        first = self.scroll_area.horizontalScrollBar().value() // self.PAGE_WIDTH
        visible = self.scroll_area.viewport().width() // self.PAGE_WIDTH + 2
        left, right = self._window
        if (
            self._page_count
            and left <= first
            and right >= min(first + visible, self._page_count)
        ):
            return
        start = max(0, first - 3)
        self.run_task(
            self.action_btn,
            "Loading Viewer...",
            utils.preview_window,
            self.file_path,
            start,
            max(8, visible + 6),
            gui_context={
                "mode": "loading_thumbnails",
                "generation": self._generation,
                "start": start,
            },
        )

    def on_task_error(self, error_msg: str) -> None:
        if self._task_context.get("mode") == "loading_thumbnails":
            if self._task_context["generation"] != self._generation:
                self._refresh_preview()
                return
            self.file_path = None
            self.clear_viewer()
            self.drop_zone.label.setText("Select a PDF")
        super().on_task_error(error_msg)

    def clear_viewer(self) -> None:
        while self.viewer_layout.count():
            item = self.viewer_layout.takeAt(0)
            if item and (widget := item.widget()):
                widget.deleteLater()

    def validate_input(self, text: str) -> None:
        if not text.strip():
            self.intervals_input.setStyleSheet("")
            return

        # Basic regex for "1-5, 8, 11-13"
        pattern = r"^(\d+(-\d+)?)(,\s*\d+(-\d+)?)*$"
        if re.match(pattern, text.strip()):
            self.intervals_input.setStyleSheet(
                "border: 1px solid #4CAF50; border-radius: 6px;"
            )
        else:
            self.intervals_input.setStyleSheet(
                f"border: 1px solid {ACCENT_RED}; border-radius: 6px;"
            )

    def run(self) -> None:
        from manipdf.core import organization

        if not self.file_path or self._is_busy:
            return
        interval_str = self.intervals_input.text().strip()
        if not interval_str:
            self.parent_panel.show_toast("Please enter page intervals.", "error")
            return

        try:
            indices = utils.parse_page_intervals(interval_str, self._page_count)
        except ValueError as e:
            self.parent_panel.show_toast(str(e), "error")
            return

        if self.separate_pages_checkbox.isChecked():
            output_dir = QFileDialog.getExistingDirectory(self, "Select Output Folder")
            if not output_dir:
                return

            self.run_task(
                self.action_btn,
                "Extracting as separate PDFs...",
                organization.extract_pages_as_separate_pdfs,
                self.file_path,
                indices,
                Path(output_dir),
                self.file_path.stem,
                gui_context={
                    "out": output_dir,
                    "mode": "extracting_separate",
                    "count": len(indices),
                },
            )
        else:
            output, _ = QFileDialog.getSaveFileName(
                self, "Save Extracted PDF", "extracted.pdf", "PDF Files (*.pdf)"
            )
            if not output:
                return

            self.run_task(
                self.action_btn,
                "Extracting...",
                organization.extract_pages,
                self.file_path,
                indices,
                Path(output),
                gui_context={"out": output, "mode": "extracting"},
            )

    def on_task_success(self, result: Any) -> None:
        mode = self._task_context.get("mode")
        if mode == "loading_thumbnails":
            if self._task_context["generation"] == self._generation:
                self._page_count, images = result
                if not self._page_count:
                    self.on_task_error("PDF has no pages")
                    return
                start = self._task_context["start"]
                self._window = (start, start + len(images))
                self.viewer_widget.setMinimumWidth(self._page_count * self.PAGE_WIDTH)
                self.viewer_layout.setContentsMargins(
                    10 + start * self.PAGE_WIDTH, 10, 10, 10
                )
                self.display_thumbnails(images, start)
            self._refresh_preview()
        elif mode == "extracting":
            self.parent_panel.show_toast(
                f"Pages extracted successfully to:\n{self._task_context['out']}"
            )
        elif mode == "extracting_separate":
            count = self._task_context.get("count", len(result) if result else 0)
            self.parent_panel.show_toast(
                f"Extracted {count} pages as separate PDFs to:\n"
                f"{self._task_context['out']}"
            )

    def display_thumbnails(self, thumbnails_data: list[bytes], start: int = 0) -> None:
        self.clear_viewer()
        for i, data in enumerate(thumbnails_data, start):
            pixmap = QPixmap()
            pixmap.loadFromData(data)

            label = QLabel()
            label.setPixmap(
                pixmap.scaled(
                    150,
                    200,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            label.setFrameShape(QFrame.Shape.StyledPanel)

            page_num = QLabel(f"Page {i + 1}")
            page_num.setAlignment(Qt.AlignmentFlag.AlignCenter)

            container_widget = QWidget()
            container_widget.setFixedWidth(self.PAGE_WIDTH - 20)
            container_layout = QVBoxLayout(container_widget)
            container_layout.addWidget(label)
            container_layout.addWidget(page_num)

            self.viewer_layout.addWidget(container_widget)


class PageActionTab(ToolTab):
    def __init__(self, parent_panel: BasePanel, mode: str = "delete") -> None:
        super().__init__()
        self.parent_panel = parent_panel
        self.mode = mode
        desc = {
            "delete": "Remove specific pages.",
            "extract": "Extract pages.",
            "sort": "Reorder pages.",
            "redact": "Mask searchable text. Verify flattened pages.",
            "rotate": "Rotate pages.",
        }
        self.content_layout.addWidget(
            _create_description_label(desc.get(mode, "Perform operation."))
        )
        self.drop_zone = FileDropZone(multiple=False)
        self.content_layout.addWidget(self.drop_zone)
        self.file_path: Path | None = None

        field_label = (
            "Page Numbers (e.g., 1, 2, 5-8):" if mode != "redact" else "Search Text:"
        )
        placeholder = (
            "e.g., 1, 2, 5-8" if mode != "redact" else "Enter text to redact..."
        )
        self.indices_input = _configure_text_input(QLineEdit(), placeholder=placeholder)
        pages_group = _create_field_group(field_label, self.indices_input)
        self.input_label: QLabel = pages_group.label  # type: ignore[attr-defined]

        if mode == "rotate":
            self.angle_combo = QComboBox()
            self.angle_combo.addItems(["90", "180", "270"])
            self.angle_combo.setFixedWidth(160)
            self.angle_combo.setFixedHeight(INPUT_HEIGHT)
            self.angle_combo.setCursor(Qt.CursorShape.PointingHandCursor)

            angle_group = _create_field_group("Rotation Angle:", self.angle_combo)
            angle_group.setSizePolicy(
                QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
            )
            self.angle_label: QLabel = angle_group.label  # type: ignore[attr-defined]

            pages_group.setMaximumWidth(INPUT_MAX_WIDTH)
            fields_row = QHBoxLayout()
            fields_row.setContentsMargins(0, 0, 0, 0)
            fields_row.setSpacing(16)
            fields_row.addWidget(pages_group, 3)
            fields_row.addWidget(angle_group, 0)
            fields_row.addStretch(1)
            self.content_layout.addLayout(fields_row)
        else:
            self.content_layout.addWidget(pages_group)

        self.action_btn = QPushButton(f"{mode.capitalize()} Pages")
        self.action_btn.setObjectName("PrimaryButton")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self.run)
        self.content_layout.addLayout(_create_action_row(self.action_btn))
        self.content_layout.addStretch(1)

        self.drop_zone.files_dropped.connect(self._on_file_dropped)

    def _on_file_dropped(self, paths: list[Path]) -> None:
        if paths:
            self.file_path = paths[0]
            self.drop_zone.label.setText(paths[0].name)

    def run(self) -> None:
        from manipdf.core import organization, security

        if not self.file_path or self._is_busy:
            return
        if self.mode == "redact":
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "redacted.pdf", "PDF (*.pdf)"
            )
            if not out:
                return
            self.run_task(
                self.action_btn,
                "Redacting...",
                security.redact_text,
                self.file_path,
                self.indices_input.text(),
                Path(out),
                gui_context={"out": out},
            )
            return

        try:
            max_pages = utils.get_page_count(self.file_path)
            sort_and_dedup = self.mode != "sort"
            idx = utils.parse_page_intervals(
                self.indices_input.text(),
                max_pages,
                sort_and_deduplicate=sort_and_dedup,
            )
        except Exception as e:
            self.parent_panel.show_toast(str(e), "error")
            return

        if not idx:
            self.parent_panel.show_toast(
                "Invalid page format or no pages selected.", "error"
            )
            return

        out, _ = QFileDialog.getSaveFileName(
            self, "Save", f"{self.mode}_result.pdf", "PDF (*.pdf)"
        )
        if not out:
            return
        if self.mode == "rotate":
            worker_fn: Callable[..., Any] = organization.rotate_pages
            args: tuple[Any, ...] = (
                self.file_path,
                {i: int(self.angle_combo.currentText()) for i in idx},
                Path(out),
            )
        else:
            fn_map = {
                "delete": organization.delete_pages,
                "extract": organization.extract_pages,
                "sort": organization.sort_pages,
            }
            worker_fn = fn_map[self.mode]
            args = (self.file_path, idx, Path(out))
        self.run_task(
            self.action_btn,
            "Processing...",
            worker_fn,
            *args,
            gui_context={"out": out},
        )

    def on_task_success(self, result: Any) -> None:
        context = self._task_context.get("out", "Operation complete")
        self.file_path = None
        self.indices_input.clear()
        self.drop_zone.label.setText("Browse File")
        self.parent_panel.show_toast(f"Success:\n{context}")


# --- Category Panels ---


class OrganizationPanel(BasePanel):
    def __init__(self) -> None:
        super().__init__("Organization", "Manage PDF pages and structure.")
        tabs = QTabWidget()
        tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        tabs.tabBar().setCursor(Qt.CursorShape.PointingHandCursor)

        tabs.addTab(MergeTab(self), "Merge")
        tabs.addTab(SplitTab(self), "Split")
        tabs.addTab(PageActionTab(self, "delete"), "Delete")
        tabs.addTab(SelectiveExtractTab(self), "Extract")
        tabs.addTab(PageActionTab(self, "sort"), "Sort")
        tabs.addTab(PageActionTab(self, "rotate"), "Rotate")

        # N-up tab
        nup = ToolTab()
        nup.parent_panel = self  # type: ignore[attr-defined]
        nup.content_layout.addWidget(
            _create_description_label("Layout multiple pages on a single sheet.")
        )
        dz = FileDropZone(multiple=False)
        nup.content_layout.addWidget(dz)

        grid = QHBoxLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        rows_label = QLabel("Rows:")
        rows_label.setObjectName("FieldLabel")
        rows = QSpinBox()
        rows.setRange(1, 10)
        rows.setValue(2)
        rows.setFixedWidth(110)
        rows.setFixedHeight(INPUT_HEIGHT)
        rows.setCursor(Qt.CursorShape.PointingHandCursor)

        cols_label = QLabel("Cols:")
        cols_label.setObjectName("FieldLabel")
        cols = QSpinBox()
        cols.setRange(1, 10)
        cols.setValue(2)
        cols.setFixedWidth(110)
        cols.setFixedHeight(INPUT_HEIGHT)
        cols.setCursor(Qt.CursorShape.PointingHandCursor)

        grid.addWidget(rows_label)
        grid.addSpacing(8)
        grid.addWidget(rows)
        grid.addSpacing(24)
        grid.addWidget(cols_label)
        grid.addSpacing(8)
        grid.addWidget(cols)
        grid.addStretch(1)
        nup.content_layout.addLayout(grid)

        nup.rows_spin = rows  # type: ignore[attr-defined]
        nup.cols_spin = cols  # type: ignore[attr-defined]
        nup.drop_zone = dz  # type: ignore[attr-defined]

        btn = QPushButton("Create N-up")
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        nup.content_layout.addLayout(_create_action_row(btn))
        nup.content_layout.addStretch(1)

        def on_nup_success(_r: Any) -> None:
            nup.path = None  # type: ignore[attr-defined]
            dz.label.setText("Browse File")
            self.show_toast(f"N-up created:\n{nup._task_context['out']}")

        def on_nup_drop(paths: list[Path]) -> None:
            if paths:
                nup.path = paths[0]  # type: ignore[attr-defined]
                dz.label.setText(paths[0].name)

        def on_nup_run() -> None:

            from manipdf.core import organization

            if not getattr(nup, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(self, "Save", "nup.pdf", "PDF (*.pdf)")
            if out:
                nup.run_task(
                    btn,
                    "Creating...",
                    organization.nup_pdf,
                    nup.path,  # type: ignore[attr-defined]
                    rows.value(),
                    cols.value(),
                    Path(out),
                    gui_context={"out": out},
                )

        nup.success_callback = on_nup_success
        dz.files_dropped.connect(on_nup_drop)
        btn.clicked.connect(on_nup_run)
        tabs.addTab(nup, "N-up")

        # Overlay tab
        ovl = ToolTab()
        ovl.parent_panel = self  # type: ignore[attr-defined]
        ovl.content_layout.addWidget(
            _create_description_label("Overlay (stamp) one PDF onto another.")
        )
        dz1 = FileDropZone(multiple=False, compact=True)
        dz1.label.setText("Main PDF")
        dz2 = FileDropZone(multiple=False, compact=True)
        dz2.label.setText("Overlay PDF")

        dual_zones = QVBoxLayout()
        dual_zones.setContentsMargins(0, 0, 0, 0)
        dual_zones.setSpacing(12)
        dual_zones.addWidget(dz1)
        dual_zones.addWidget(dz2)
        ovl.content_layout.addLayout(dual_zones)

        ovl.main_drop_zone = dz1  # type: ignore[attr-defined]
        ovl.overlay_drop_zone = dz2  # type: ignore[attr-defined]

        mapping = QComboBox()
        mapping.addItems(["Repeat first stamp", "Match corresponding pages"])
        preview = QLabel()
        preview.setWordWrap(True)

        def show_mapping(index: int) -> None:
            preview.setText(
                "Stamp 1 on every page, including any title text."
                if index == 0 else
                "Stamp 1 on page 1, stamp 2 on page 2. Extra base pages stay unchanged."
            )

        mapping.currentIndexChanged.connect(show_mapping)
        show_mapping(0)
        ovl.content_layout.addWidget(_create_field_group("Stamp pages", mapping))
        ovl.content_layout.addWidget(preview)
        blend = QSpinBox()
        blend.setRange(1, 100)
        blend.setValue(35)
        blend.setSuffix("%")
        blend.setMaximumWidth(110)
        ovl.content_layout.addWidget(_create_field_group("Stamp opacity", blend))
        btn_ovl = QPushButton("Overlay PDFs")
        btn_ovl.setObjectName("PrimaryButton")
        btn_ovl.setCursor(Qt.CursorShape.PointingHandCursor)
        ovl.content_layout.addLayout(_create_action_row(btn_ovl))
        ovl.content_layout.addStretch(1)

        def on_ovl_success(_r: Any) -> None:
            ovl.main = None  # type: ignore[attr-defined]
            ovl.ovl = None  # type: ignore[attr-defined]
            dz1.label.setText("Main PDF")
            dz2.label.setText("Overlay PDF")
            self.show_toast(f"Overlay complete:\n{ovl._task_context['out']}")

        def on_ovl_main_drop(paths: list[Path]) -> None:
            if paths:
                ovl.main = paths[0]  # type: ignore[attr-defined]
                dz1.label.setText(paths[0].name)

        def on_ovl_stamp_drop(paths: list[Path]) -> None:
            if paths:
                ovl.ovl = paths[0]  # type: ignore[attr-defined]
                dz2.label.setText(paths[0].name)

        def on_ovl_run() -> None:

            from manipdf.core import organization

            if not (getattr(ovl, "main", None) and getattr(ovl, "ovl", None)):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "overlay.pdf", "PDF (*.pdf)"
            )
            if out:
                ovl.run_task(
                    btn_ovl,
                    "Overlaying...",
                    organization.overlay_pdf,
                    ovl.main,  # type: ignore[attr-defined]
                    ovl.ovl,  # type: ignore[attr-defined]
                    Path(out),
                    blend.value() / 100,
                    mapping.currentIndex() == 1,
                    gui_context={"out": out},
                )

        ovl.success_callback = on_ovl_success
        dz1.files_dropped.connect(on_ovl_main_drop)
        dz2.files_dropped.connect(on_ovl_stamp_drop)
        btn_ovl.clicked.connect(on_ovl_run)
        tabs.addTab(ovl, "Overlay")

        self.content_layout.addWidget(tabs)


class SecurityPanel(BasePanel):
    def __init__(self) -> None:
        super().__init__("Security", "Protect and redact sensitive information.")
        tabs = QTabWidget()
        tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        tabs.tabBar().setCursor(Qt.CursorShape.PointingHandCursor)

        # Encrypt tab
        enc = ToolTab()
        enc.parent_panel = self  # type: ignore[attr-defined]
        enc.content_layout.addWidget(
            _create_description_label("Encrypt PDF with password.")
        )
        dz = FileDropZone(multiple=False)
        enc.content_layout.addWidget(dz)
        pw = _configure_text_input(QLineEdit(), placeholder="Enter password...")
        pw.setEchoMode(QLineEdit.EchoMode.Password)
        enc.content_layout.addWidget(_create_field_group("Password:", pw))
        btn = QPushButton("Encrypt PDF")
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        enc.content_layout.addLayout(_create_action_row(btn))
        enc.content_layout.addStretch(1)

        def on_enc_success(_r: Any) -> None:
            enc.path = None  # type: ignore[attr-defined]
            pw.clear()
            dz.label.setText("Browse File")
            self.show_toast(f"Encrypted:\n{enc._task_context['out']}")

        def on_enc_drop(paths: list[Path]) -> None:
            if paths:
                enc.path = paths[0]  # type: ignore[attr-defined]
                dz.label.setText(paths[0].name)

        def on_enc_run() -> None:

            from manipdf.core import security

            if not (getattr(enc, "path", None) and pw.text()):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "protected.pdf", "PDF (*.pdf)"
            )
            if out:
                enc.run_task(
                    btn,
                    "Encrypting...",
                    security.encrypt_pdf,
                    enc.path,  # type: ignore[attr-defined]
                    pw.text(),
                    Path(out),
                    gui_context={"out": out},
                )

        enc.success_callback = on_enc_success
        dz.files_dropped.connect(on_enc_drop)
        btn.clicked.connect(on_enc_run)
        tabs.addTab(enc, "Encrypt")

        # Decrypt tab
        dec = ToolTab()
        dec.parent_panel = self  # type: ignore[attr-defined]
        dec.content_layout.addWidget(
            _create_description_label("Remove password from PDF.")
        )
        dz_d = FileDropZone(multiple=False)
        dec.content_layout.addWidget(dz_d)
        pw_d = _configure_text_input(QLineEdit(), placeholder="Enter password...")
        pw_d.setEchoMode(QLineEdit.EchoMode.Password)
        dec.content_layout.addWidget(_create_field_group("Password:", pw_d))
        btn_d = QPushButton("Decrypt PDF")
        btn_d.setObjectName("PrimaryButton")
        btn_d.setCursor(Qt.CursorShape.PointingHandCursor)
        dec.content_layout.addLayout(_create_action_row(btn_d))
        dec.content_layout.addStretch(1)

        def on_dec_success(result: Any) -> None:
            if result:
                dec.path = None  # type: ignore[attr-defined]
                pw_d.clear()
                dz_d.label.setText("Browse File")
                self.show_toast(f"Decrypted:\n{dec._task_context['out']}")
            else:
                self.show_toast("Incorrect password.", "error")

        def on_dec_drop(paths: list[Path]) -> None:
            if paths:
                dec.path = paths[0]  # type: ignore[attr-defined]
                dz_d.label.setText(paths[0].name)

        def on_dec_run() -> None:

            from manipdf.core import security

            if not getattr(dec, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "unprotected.pdf", "PDF (*.pdf)"
            )
            if out:
                dec.run_task(
                    btn_d,
                    "Decrypting...",
                    security.decrypt_pdf,
                    dec.path,  # type: ignore[attr-defined]
                    pw_d.text(),
                    Path(out),
                    gui_context={"out": out},
                )

        dec.success_callback = on_dec_success
        dz_d.files_dropped.connect(on_dec_drop)
        btn_d.clicked.connect(on_dec_run)
        tabs.addTab(dec, "Decrypt")

        # Redact tab
        tabs.addTab(PageActionTab(self, "redact"), "Redact")

        # Watermark tab
        wm = ToolTab()
        wm.parent_panel = self  # type: ignore[attr-defined]
        wm.content_layout.addWidget(_create_description_label("Add text watermark."))
        dz_w = FileDropZone(multiple=False)
        wm.content_layout.addWidget(dz_w)
        txt = _configure_text_input(QLineEdit(), placeholder="Enter watermark text...")
        wm.content_layout.addWidget(_create_field_group("Watermark Text:", txt))
        placement = QComboBox()
        placement.addItems(["Diagonal", "Bottom", "Center", "Top"])
        placement.setMaximumWidth(160)
        wm.content_layout.addWidget(_create_field_group("Position", placement))
        btn_w = QPushButton("Add Watermark")
        btn_w.setObjectName("PrimaryButton")
        btn_w.setCursor(Qt.CursorShape.PointingHandCursor)
        wm.content_layout.addLayout(_create_action_row(btn_w))
        wm.content_layout.addStretch(1)

        def on_wm_success(_r: Any) -> None:
            wm.path = None  # type: ignore[attr-defined]
            txt.clear()
            dz_w.label.setText("Browse File")
            self.show_toast(f"Watermark added:\n{wm._task_context['out']}")

        def on_wm_drop(paths: list[Path]) -> None:
            if paths:
                wm.path = paths[0]  # type: ignore[attr-defined]
                dz_w.label.setText(paths[0].name)

        def on_wm_run() -> None:

            from manipdf.core import security

            if not getattr(wm, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "watermarked.pdf", "PDF (*.pdf)"
            )
            if out:
                wm.run_task(
                    btn_w,
                    "Watermarking...",
                    security.add_watermark_text,
                    wm.path,  # type: ignore[attr-defined]
                    txt.text(),
                    Path(out),
                    0.5,
                    0,
                    0,
                    placement.currentText().lower(),
                    gui_context={"out": out},
                )

        wm.success_callback = on_wm_success
        dz_w.files_dropped.connect(on_wm_drop)
        btn_w.clicked.connect(on_wm_run)
        tabs.addTab(wm, "Watermark")

        self.content_layout.addWidget(tabs)


class ModificationPanel(BasePanel):
    def __init__(self) -> None:
        super().__init__("Modification", "Edit content and properties.")
        tabs = QTabWidget()
        tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        tabs.tabBar().setCursor(Qt.CursorShape.PointingHandCursor)

        # Edit Text tab
        et = ToolTab()
        et.parent_panel = self  # type: ignore[attr-defined]
        et.content_layout.addWidget(_create_description_label("Find and Replace Text."))
        dz = FileDropZone(multiple=False)
        et.content_layout.addWidget(dz)
        f_in = _configure_text_input(QLineEdit(), placeholder="Text to find...")
        r_in = _configure_text_input(QLineEdit(), placeholder="Replacement text...")
        et.content_layout.addWidget(_create_field_group("Find:", f_in))
        et.content_layout.addWidget(_create_field_group("Replace:", r_in))
        btn = QPushButton("Replace Text")
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        et.content_layout.addLayout(_create_action_row(btn))
        et.content_layout.addStretch(1)

        def on_et_success(count: Any) -> None:
            et.path = None  # type: ignore[attr-defined]
            f_in.clear()
            r_in.clear()
            dz.label.setText("Browse File")
            self.show_toast(
                f"Replaced {count} instances.\nSaved to: {et._task_context['out']}"
            )

        def on_et_drop(paths: list[Path]) -> None:
            if paths:
                et.path = paths[0]  # type: ignore[attr-defined]
                dz.label.setText(paths[0].name)

        def on_et_run() -> None:

            from manipdf.core import modification

            if not getattr(et, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "edited.pdf", "PDF (*.pdf)"
            )
            if out:
                et.run_task(
                    btn,
                    "Replacing...",
                    modification.find_replace_text,
                    et.path,  # type: ignore[attr-defined]
                    f_in.text(),
                    r_in.text(),
                    Path(out),
                    gui_context={"out": out},
                )

        et.success_callback = on_et_success
        dz.files_dropped.connect(on_et_drop)
        btn.clicked.connect(on_et_run)
        tabs.addTab(et, "Edit Text")

        # Page Numbers tab
        pn = ToolTab()
        pn.parent_panel = self  # type: ignore[attr-defined]
        pn.content_layout.addWidget(_create_description_label("Add page numbers."))
        dz_p = FileDropZone(multiple=False)
        pn.content_layout.addWidget(dz_p)
        fmt = _configure_text_input(QLineEdit())
        fmt.setText("{page}")
        pn.content_layout.addWidget(_create_field_group("Format:", fmt))
        btn_p = QPushButton("Add Page Numbers")
        btn_p.setObjectName("PrimaryButton")
        btn_p.setCursor(Qt.CursorShape.PointingHandCursor)
        pn.content_layout.addLayout(_create_action_row(btn_p))
        pn.content_layout.addStretch(1)

        def on_pn_success(_x: Any) -> None:
            pn.path = None  # type: ignore[attr-defined]
            dz_p.label.setText("Browse File")
            self.show_toast(f"Numbered:\n{pn._task_context['out']}")

        def on_pn_drop(paths: list[Path]) -> None:
            if paths:
                pn.path = paths[0]  # type: ignore[attr-defined]
                dz_p.label.setText(paths[0].name)

        def on_pn_run() -> None:

            from manipdf.core import modification

            if not getattr(pn, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "numbered.pdf", "PDF (*.pdf)"
            )
            if out:
                pn.run_task(
                    btn_p,
                    "Adding...",
                    modification.add_page_numbers,
                    pn.path,  # type: ignore[attr-defined]
                    Path(out),
                    text_format=fmt.text(),
                    gui_context={"out": out},
                )

        pn.success_callback = on_pn_success
        dz_p.files_dropped.connect(on_pn_drop)
        btn_p.clicked.connect(on_pn_run)
        tabs.addTab(pn, "Page Numbers")

        # Compress tab
        comp = ToolTab()
        comp.parent_panel = self  # type: ignore[attr-defined]
        comp.content_layout.addWidget(_create_description_label("Compress PDF size."))
        dz_c = FileDropZone(multiple=False)
        comp.content_layout.addWidget(dz_c)
        btn_c = QPushButton("Compress")
        btn_c.setObjectName("PrimaryButton")
        btn_c.setCursor(Qt.CursorShape.PointingHandCursor)
        comp.content_layout.addLayout(_create_action_row(btn_c))
        comp.content_layout.addStretch(1)

        def on_comp_success(_x: Any) -> None:
            comp.path = None  # type: ignore[attr-defined]
            dz_c.label.setText("Browse File")
            self.show_toast(f"Compressed:\n{comp._task_context['out']}")

        def on_comp_drop(paths: list[Path]) -> None:
            if paths:
                comp.path = paths[0]  # type: ignore[attr-defined]
                dz_c.label.setText(paths[0].name)

        def on_comp_run() -> None:

            from manipdf.core import modification

            if not getattr(comp, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "compressed.pdf", "PDF (*.pdf)"
            )
            if out:
                comp.run_task(
                    btn_c,
                    "Compressing...",
                    modification.compress_pdf,
                    comp.path,  # type: ignore[attr-defined]
                    Path(out),
                    gui_context={"out": out},
                )

        comp.success_callback = on_comp_success
        dz_c.files_dropped.connect(on_comp_drop)
        btn_c.clicked.connect(on_comp_run)
        tabs.addTab(comp, "Compress")

        self.content_layout.addWidget(tabs)


class ConversionPanel(BasePanel):
    def __init__(self) -> None:
        super().__init__("Conversions", "Convert between PDF and other formats.")
        tabs = QTabWidget()
        tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        tabs.tabBar().setCursor(Qt.CursorShape.PointingHandCursor)

        # Images to PDF tab
        i2p = ToolTab()
        i2p.parent_panel = self  # type: ignore[attr-defined]
        i2p.content_layout.addWidget(
            _create_description_label(
                "Convert one or more image files into a single PDF document."
            )
        )
        dz = FileDropZone(multiple=True)
        i2p.content_layout.addWidget(dz)
        btn = QPushButton("Convert to PDF")
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        i2p.content_layout.addLayout(_create_action_row(btn))
        i2p.content_layout.addStretch(1)
        i2p.files = []  # type: ignore[attr-defined]

        def on_i2p_success(_x: Any) -> None:
            i2p.files = []  # type: ignore[attr-defined]
            dz.label.setText("Browse Images")
            self.show_toast(f"Converted:\n{i2p._task_context['out']}")

        def on_i2p_drop(paths: list[Path]) -> None:
            i2p.files.extend(paths)  # type: ignore[attr-defined]
            dz.label.setText(f"{len(i2p.files)} items selected")  # type: ignore[attr-defined]

        def on_i2p_run() -> None:

            from manipdf.core import conversions

            if not i2p.files:  # type: ignore[attr-defined]
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "images.pdf", "PDF (*.pdf)"
            )
            if out:
                i2p.run_task(
                    btn,
                    "Converting...",
                    conversions.images_to_pdf,
                    i2p.files,  # type: ignore[attr-defined]
                    Path(out),
                    gui_context={"out": out},
                )

        i2p.success_callback = on_i2p_success
        dz.files_dropped.connect(on_i2p_drop)
        btn.clicked.connect(on_i2p_run)
        tabs.addTab(i2p, "Images to PDF")

        # PDF to Images tab
        p2i = ToolTab()
        p2i.parent_panel = self  # type: ignore[attr-defined]
        p2i.content_layout.addWidget(
            _create_description_label(
                "Render pages or extract embedded images."
            )
        )
        dz_p = FileDropZone(multiple=False)
        p2i.content_layout.addWidget(dz_p)
        image_mode = QComboBox()
        image_mode.addItems(
            ["Render pages", "Extract all images", "Extract unique images"]
        )
        p2i.content_layout.addWidget(image_mode)
        btn_p = QPushButton("Convert to Images")
        btn_p.setObjectName("PrimaryButton")
        btn_p.setCursor(Qt.CursorShape.PointingHandCursor)
        p2i.content_layout.addLayout(_create_action_row(btn_p))
        p2i.content_layout.addStretch(1)

        def on_p2i_success(_x: Any) -> None:
            p2i.path = None  # type: ignore[attr-defined]
            dz_p.label.setText("Browse File")
            self.show_toast(f"Saved images to:\n{p2i._task_context['out']}")

        def on_p2i_drop(paths: list[Path]) -> None:
            if paths:
                p2i.path = paths[0]  # type: ignore[attr-defined]
                dz_p.label.setText(paths[0].name)

        def on_p2i_run() -> None:

            from manipdf.core import conversions

            if not getattr(p2i, "path", None):
                return
            out = QFileDialog.getExistingDirectory(self, "Select Output Folder")
            if out:
                mode = image_mode.currentIndex()
                export = (
                    partial(conversions.extract_images_from_pdf, unique=mode == 2)
                    if mode else conversions.pdf_to_images
                )
                p2i.run_task(
                    btn_p,
                    "Converting...",
                    export,
                    p2i.path,  # type: ignore[attr-defined]
                    Path(out),
                    gui_context={"out": out},
                )

        p2i.success_callback = on_p2i_success
        dz_p.files_dropped.connect(on_p2i_drop)
        btn_p.clicked.connect(on_p2i_run)
        tabs.addTab(p2i, "PDF to Images")

        self.content_layout.addWidget(tabs)


class AdvancedPanel(BasePanel):
    def __init__(self) -> None:
        super().__init__("Advanced", "OCR and complex PDF processing.")
        tabs = QTabWidget()
        tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        tabs.tabBar().setCursor(Qt.CursorShape.PointingHandCursor)

        # OCR tab
        ocr = ToolTab()
        ocr.parent_panel = self  # type: ignore[attr-defined]
        ocr.content_layout.addWidget(
            _create_description_label(
                "Run optical character recognition to make scanned PDFs searchable."
            )
        )
        dz = FileDropZone(multiple=False)
        ocr.content_layout.addWidget(dz)
        btn = QPushButton("Run OCR")
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ocr.content_layout.addLayout(_create_action_row(btn))
        ocr.content_layout.addStretch(1)

        def on_ocr_success(_x: Any) -> None:
            ocr.path = None  # type: ignore[attr-defined]
            dz.label.setText("Browse File")
            self.show_toast(f"OCR Complete:\n{ocr._task_context['out']}")

        def on_ocr_drop(paths: list[Path]) -> None:
            if paths:
                ocr.path = paths[0]  # type: ignore[attr-defined]
                dz.label.setText(paths[0].name)

        def on_ocr_run() -> None:

            from manipdf.core import advanced

            if not getattr(ocr, "path", None):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "searchable.pdf", "PDF (*.pdf)"
            )
            if out:
                ocr.run_task(
                    btn,
                    "Running OCR...",
                    advanced.ocr_pdf,
                    ocr.path,  # type: ignore[attr-defined]
                    Path(out),
                    gui_context={"out": out},
                )

        ocr.success_callback = on_ocr_success
        dz.files_dropped.connect(on_ocr_drop)
        btn.clicked.connect(on_ocr_run)
        tabs.addTab(ocr, "OCR")

        # Compare tab
        comp = ToolTab()
        comp.parent_panel = self  # type: ignore[attr-defined]
        comp.content_layout.addWidget(
            _create_description_label(
                "Mark changes in red on the first PDF through the shorter document."
            )
        )
        dz1 = FileDropZone(multiple=False, compact=True)
        dz1.label.setText("First PDF")
        dz2 = FileDropZone(multiple=False, compact=True)
        dz2.label.setText("Second PDF")

        compare_zones = QVBoxLayout()
        compare_zones.setContentsMargins(0, 0, 0, 0)
        compare_zones.setSpacing(12)
        compare_zones.addWidget(dz1)
        compare_zones.addWidget(dz2)
        comp.content_layout.addLayout(compare_zones)

        btn_c = QPushButton("Compare PDFs")
        btn_c.setObjectName("PrimaryButton")
        btn_c.setCursor(Qt.CursorShape.PointingHandCursor)
        comp.content_layout.addLayout(_create_action_row(btn_c))
        comp.content_layout.addStretch(1)

        def on_compare_success(_x: Any) -> None:
            comp.p1 = None  # type: ignore[attr-defined]
            comp.p2 = None  # type: ignore[attr-defined]
            dz1.label.setText("First PDF")
            dz2.label.setText("Second PDF")
            self.show_toast(f"Comparison saved:\n{comp._task_context['out']}")

        def on_compare_p1(paths: list[Path]) -> None:
            if paths:
                comp.p1 = paths[0]  # type: ignore[attr-defined]
                dz1.label.setText(paths[0].name)

        def on_compare_p2(paths: list[Path]) -> None:
            if paths:
                comp.p2 = paths[0]  # type: ignore[attr-defined]
                dz2.label.setText(paths[0].name)

        def on_compare_run() -> None:

            from manipdf.core import advanced

            if not (getattr(comp, "p1", None) and getattr(comp, "p2", None)):
                return
            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "compare.pdf", "PDF (*.pdf)"
            )
            if out:
                comp.run_task(
                    btn_c,
                    "Comparing...",
                    advanced.compare_pdfs,
                    comp.p1,  # type: ignore[attr-defined]
                    comp.p2,  # type: ignore[attr-defined]
                    Path(out),
                    gui_context={"out": out},
                )

        comp.success_callback = on_compare_success
        dz1.files_dropped.connect(on_compare_p1)
        dz2.files_dropped.connect(on_compare_p2)
        btn_c.clicked.connect(on_compare_run)
        tabs.addTab(comp, "Compare")

        # Create Blank tab
        bk = ToolTab()
        bk.parent_panel = self  # type: ignore[attr-defined]
        bk.content_layout.addWidget(
            _create_description_label("Create a new blank PDF document.")
        )
        pgs = QSpinBox()
        pgs.setRange(1, 9999)
        pgs.setValue(1)
        pgs.setFixedWidth(160)
        pgs.setFixedHeight(INPUT_HEIGHT)
        pgs.setCursor(Qt.CursorShape.PointingHandCursor)

        pages_group = _create_field_group("Number of Pages:", pgs)
        pages_group.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        bk.content_layout.addWidget(pages_group)
        bk.pages_spin = pgs  # type: ignore[attr-defined]

        btn_b = QPushButton("Create Blank")
        btn_b.setObjectName("PrimaryButton")
        btn_b.setCursor(Qt.CursorShape.PointingHandCursor)
        bk.content_layout.addLayout(_create_action_row(btn_b))
        bk.content_layout.addStretch(1)

        def on_blank_success(_x: Any) -> None:
            self.show_toast(f"Created:\n{bk._task_context['out']}")

        def on_blank_run() -> None:

            from manipdf.core import advanced

            out, _ = QFileDialog.getSaveFileName(
                self, "Save", "blank.pdf", "PDF (*.pdf)"
            )
            if out:
                bk.run_task(
                    btn_b,
                    "Creating...",
                    advanced.create_blank_pdf,
                    Path(out),
                    pgs.value(),
                    gui_context={"out": out},
                )

        bk.success_callback = on_blank_success
        btn_b.clicked.connect(on_blank_run)
        tabs.addTab(bk, "Create Blank")

        self.content_layout.addWidget(tabs)


# --- Main Window ---


class MainWindow(QMainWindow):
    _configure_tab_layout = staticmethod(_configure_tab_layout)
    _create_field_group = staticmethod(_create_field_group)
    _create_action_row = staticmethod(_create_action_row)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ManiPDF")
        self.resize(1100, 800)
        logo = Path(__file__).with_name("ManiPDF_Logo.png")
        if not logo.is_file():
            logo = get_bundle_root() / "assets/images/ManiPDF_Logo.png"
        logo_path = str(logo)
        if Path(logo_path).is_file():
            self.setWindowIcon(QIcon(logo_path))
            QApplication.setWindowIcon(QIcon(logo_path))

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = QWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(240)
        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setContentsMargins(0, 20, 0, 0)
        self.sidebar_layout.setSpacing(5)

        logo_layout = QHBoxLayout()
        logo_layout.setContentsMargins(20, 10, 20, 10)
        logo_layout.setSpacing(10)
        self.logo_label = QLabel()
        if Path(logo_path).is_file():
            self.logo_label.setPixmap(self.get_rounded_pixmap(logo_path, 36))
        logo_layout.addWidget(self.logo_label)
        title_label = QLabel("ManiPDF")
        title_label.setStyleSheet(
            f"color: {ACCENT_RED}; font-size: 20px; font-weight: bold;"
        )
        logo_layout.addWidget(title_label)
        logo_layout.addStretch()
        self.sidebar_layout.addLayout(logo_layout)
        self.sidebar_layout.addSpacing(20)

        self.nav_buttons: list[SidebarButton] = []
        categories = [
            ("Organization", 0),
            ("Security", 1),
            ("Modification", 2),
            ("Conversions", 3),
            ("Advanced", 4),
        ]
        for name, idx in categories:
            btn = SidebarButton(name)
            btn.clicked.connect(lambda _checked=False, i=idx: self.switch_page(i))
            self.sidebar_layout.addWidget(btn)
            self.nav_buttons.append(btn)
        self.sidebar_layout.addStretch(1)

        # Dedicated Sidebar Footer with Segmented Theme Toggle
        self.sidebar_footer = QFrame()
        self.sidebar_footer.setObjectName("SidebarFooter")
        self.sidebar_footer.setFrameShape(QFrame.Shape.NoFrame)
        footer_layout = QVBoxLayout(self.sidebar_footer)
        footer_layout.setContentsMargins(16, 14, 16, 16)
        footer_layout.setSpacing(8)

        footer_label = QLabel("THEME")
        footer_label.setObjectName("SidebarFooterLabel")
        footer_layout.addWidget(footer_label)

        self.theme_toggle = ThemeSegmentedToggle(initial_theme="Dark")
        self.theme_toggle.themeChanged.connect(self.apply_theme)
        footer_layout.addWidget(self.theme_toggle)
        self.sidebar_layout.addWidget(self.sidebar_footer)

        self.main_layout.addWidget(self.sidebar)

        self.content_stack = QStackedWidget()
        self.main_layout.addWidget(self.content_stack)
        self.content_stack.addWidget(OrganizationPanel())
        self.content_stack.addWidget(SecurityPanel())
        self.content_stack.addWidget(ModificationPanel())
        self.content_stack.addWidget(ConversionPanel())
        self.content_stack.addWidget(AdvancedPanel())

        self.switch_page(0)
        self.apply_theme("Dark")
        QTimer.singleShot(100, self.refresh_cursors)

    @property
    def theme_combo(self) -> ThemeSegmentedToggle:
        """Backward-compatible alias for the sidebar theme selector widget."""
        return self.theme_toggle

    def refresh_cursors(self) -> None:
        for btn in self.nav_buttons:
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_toggle.setCursor(Qt.CursorShape.PointingHandCursor)

    def get_rounded_pixmap(self, path: str, size: int) -> QPixmap:
        pixmap = QPixmap(path).scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        out_img = QPixmap(size, size)
        out_img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out_img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path_obj = QPainterPath()
        path_obj.addRoundedRect(0, 0, size, size, 10, 10)
        painter.setClipPath(path_obj)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        return out_img

    def switch_page(self, index: int) -> None:
        self.content_stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.set_active(i == index)

    def apply_theme(self, theme_name: str) -> None:
        is_dark = theme_name == "Dark"
        bg = DARK_BG if is_dark else LIGHT_BG
        sidebar = DARK_SIDEBAR if is_dark else LIGHT_SIDEBAR
        text = "#FFFFFF" if is_dark else "#212121"
        desc = "#B0B0B0" if is_dark else "#616161"
        placeholder = "#757575" if is_dark else "#9E9E9E"
        hover = "#333333" if is_dark else "#F5F5F5"
        border = "#3A3A3D" if is_dark else "#DFDFE3"
        drop_bg = "#2A2A2D" if is_dark else "#F5F6F8"
        input_bg = "#252526" if is_dark else "#FFFFFF"
        stepper_bg = "#2F2F33" if is_dark else "#F3F3F5"
        stepper_hover = "#3D3D42" if is_dark else "#E6E6EA"
        stepper_pressed = "#4A4A50" if is_dark else "#DCDCE0"
        arrow_color = "#E0E0E0" if is_dark else "#424242"
        arrow_disabled = "#666666" if is_dark else "#BDBDBD"
        tab_inactive = "#9E9E9E" if is_dark else "#757575"
        tab_hover = "#E0E0E0" if is_dark else "#212121"
        scroll_bg = "#232326" if is_dark else "#F5F5F7"

        up_arrow_url = _get_chevron_icon_url("up", arrow_color, 20)
        down_arrow_url = _get_chevron_icon_url("down", arrow_color, 20)
        up_arrow_disabled_url = _get_chevron_icon_url("up", arrow_disabled, 20)
        down_arrow_disabled_url = _get_chevron_icon_url("down", arrow_disabled, 20)
        combo_arrow_url = _get_chevron_icon_url("down", arrow_color, 24)

        qss = (
            STYLE_SHEET.replace("%BG_COLOR%", bg)
            .replace("%SIDEBAR_COLOR%", sidebar)
            .replace("%TEXT_COLOR%", text)
            .replace("%DESC_COLOR%", desc)
            .replace("%PLACEHOLDER_COLOR%", placeholder)
            .replace("%HOVER_COLOR%", hover)
            .replace("%BORDER_COLOR%", border)
            .replace("%ACCENT_RED%", ACCENT_RED)
            .replace("%DROP_ZONE_BG%", drop_bg)
            .replace("%INPUT_BG%", input_bg)
            .replace("%STEPPER_BG%", stepper_bg)
            .replace("%STEPPER_HOVER%", stepper_hover)
            .replace("%STEPPER_PRESSED%", stepper_pressed)
            .replace("%ARROW_COLOR%", arrow_color)
            .replace("%ARROW_DISABLED_COLOR%", arrow_disabled)
            .replace("%UP_ARROW_URL%", up_arrow_url)
            .replace("%DOWN_ARROW_URL%", down_arrow_url)
            .replace("%UP_ARROW_DISABLED_URL%", up_arrow_disabled_url)
            .replace("%DOWN_ARROW_DISABLED_URL%", down_arrow_disabled_url)
            .replace("%COMBO_ARROW_URL%", combo_arrow_url)
            .replace("%TAB_INACTIVE_COLOR%", tab_inactive)
            .replace("%TAB_HOVER_COLOR%", tab_hover)
            .replace("%SCROLL_BG%", scroll_bg)
        )
        self.setStyleSheet(qss)

        with QSignalBlocker(self.theme_toggle):
            self.theme_toggle.set_theme("Dark" if is_dark else "Light")


def main() -> None:
    QApplication.setApplicationName("ManiPDF")
    QApplication.setApplicationDisplayName("ManiPDF")
    app = QApplication(sys.argv)
    if sys.platform == "darwin":
        try:
            from Foundation import NSBundle

            bundle = NSBundle.mainBundle()
            if bundle:
                info = bundle.localizedInfoDictionary() or bundle.infoDictionary()
                if info:
                    info["CFBundleName"] = "ManiPDF"
                    info["CFBundleDisplayName"] = "ManiPDF"
        except Exception:
            pass
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    if "--smoke-test" in sys.argv:
        if window.windowIcon().isNull() or window.logo_label.pixmap().isNull():
            sys.exit(1)
        QTimer.singleShot(0, app.quit)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
