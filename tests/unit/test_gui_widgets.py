"""Unit tests for GUI widgets, async worker lifecycle, and tab interactions."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtWidgets import QApplication, QPushButton

from manipdf.core.utils import get_pdf_thumbnails
from manipdf.gui.main import (
    BasePanel,
    FileDropZone,
    MergeTab,
    PageActionTab,
    PdfWorker,
    SelectiveExtractTab,
    SplitTab,
    ToolTab,
)
from manipdf.gui.widgets import ThemeSegmentedToggle


def test_pdf_worker_emits_finished_and_error(qapp: QApplication) -> None:
    finished_results: list[object] = []
    errors: list[str] = []

    worker_ok = PdfWorker(lambda a, b: a + b, 3, 4)
    worker_ok.signals.finished.connect(finished_results.append)
    worker_ok.run()
    assert finished_results == [7]

    def boom() -> None:
        raise ValueError("simulated failure")

    worker_err = PdfWorker(boom)
    worker_err.signals.error.connect(errors.append)
    worker_err.run()
    assert errors == ["simulated failure"]


def test_tool_tab_busy_guard_and_cleanup(qapp: QApplication) -> None:
    panel = BasePanel("Test", "Test panel")
    panel.show_toast = MagicMock()  # type: ignore[method-assign]
    tab = ToolTab()
    tab.parent_panel = panel  # type: ignore[attr-defined]
    btn = QPushButton("Run Action")

    # Simulate already-busy tab ignoring duplicate calls
    tab._is_busy = True
    with patch("manipdf.gui.main.QThreadPool.globalInstance") as mock_pool:
        tab.run_task(btn, "Working...", lambda: None)
        mock_pool.assert_not_called()

    # Simulate cleanup restoring button state
    tab._active_btn = btn
    tab._original_btn_text = "Run Action"
    btn.setEnabled(False)
    btn.setText("⏳ Working...")
    tab._handle_task_error("boom")
    assert tab._is_busy is False
    assert btn.isEnabled() is True
    assert btn.text() == "Run Action"
    panel.show_toast.assert_called_once_with("Error: boom", "error")


def test_file_drop_zone_drag_and_drop_single_vs_multiple(
    qapp: QApplication, tmp_path: Path
) -> None:
    p1 = tmp_path / "a.pdf"
    p2 = tmp_path / "b.pdf"
    p1.write_bytes(b"%PDF")
    p2.write_bytes(b"%PDF")

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p1)), QUrl.fromLocalFile(str(p2))])

    class DummyEvent:
        def __init__(self, data: QMimeData) -> None:
            self._data = data
            self.accepted = False
            self.ignored = False

        def mimeData(self) -> QMimeData:
            return self._data

        def accept(self) -> None:
            self.accepted = True

        def ignore(self) -> None:
            self.ignored = True

    single_zone = FileDropZone(multiple=False)
    received_single: list[list[Path]] = []
    single_zone.files_dropped.connect(received_single.append)

    enter_evt = DummyEvent(mime)
    single_zone.dragEnterEvent(enter_evt)
    assert enter_evt.accepted is True
    assert single_zone.property("hover") is True

    single_zone.dropEvent(DummyEvent(mime))
    assert single_zone.property("hover") is False
    assert received_single == [[p1]]

    multi_zone = FileDropZone(multiple=True)
    received_multi: list[list[Path]] = []
    multi_zone.files_dropped.connect(received_multi.append)
    multi_zone.dropEvent(DummyEvent(mime))
    assert received_multi == [[p1, p2]]


def test_merge_and_split_tab_unit_state(
    qapp: QApplication, sample_pdf: Path, another_pdf: Path
) -> None:
    panel = BasePanel("Org", "Desc")
    merge_tab = MergeTab(panel)

    # Deduplication on add_files
    merge_tab.add_files([sample_pdf, another_pdf, sample_pdf])
    assert merge_tab.selected_files == [sample_pdf, another_pdf]
    assert merge_tab.file_list.count() == 2

    split_tab = SplitTab(panel)
    split_tab.set_file([sample_pdf])
    assert split_tab.file_path == sample_pdf
    assert sample_pdf.name in split_tab.drop_zone.label.text()


def test_selective_extract_tab_validation_and_thumbnails(
    qapp: QApplication, sample_pdf: Path
) -> None:
    panel = BasePanel("Org", "Desc")
    tab = SelectiveExtractTab(panel)

    tab.validate_input("1-2, 3")
    assert "#4CAF50" in tab.intervals_input.styleSheet()

    tab.validate_input("bad-range!!")
    assert "#E53935" in tab.intervals_input.styleSheet()

    tab.validate_input("   ")
    assert tab.intervals_input.styleSheet() == ""

    thumbs = get_pdf_thumbnails(sample_pdf, dpi=36)
    tab.display_thumbnails(thumbs)
    assert tab.viewer_layout.count() == 3

    tab.clear_viewer()
    assert tab.viewer_layout.count() == 0


def test_page_action_tab_modes_and_invalid_input_toast(
    qapp: QApplication, sample_pdf: Path
) -> None:
    panel = BasePanel("Org", "Desc")
    panel.show_toast = MagicMock()  # type: ignore[method-assign]

    for mode in ("delete", "sort", "rotate", "redact"):
        tab = PageActionTab(panel, mode=mode)
        assert tab.mode == mode
        if mode == "rotate":
            assert hasattr(tab, "angle_combo")

    # Invalid interval triggers error toast instead of crashing
    del_tab = PageActionTab(panel, mode="delete")
    del_tab.file_path = sample_pdf
    del_tab.indices_input.setText("99")
    del_tab.run()
    panel.show_toast.assert_called_once()
    assert panel.show_toast.call_args.args[1] == "error"


def test_theme_segmented_toggle_standalone(qapp: QApplication) -> None:
    toggle = ThemeSegmentedToggle(initial_theme="Light")
    assert toggle.current_theme() == "Light"
    assert toggle.light_btn.isChecked() is True
    assert toggle.dark_btn.isChecked() is False
    assert not toggle.light_btn.icon().isNull()
    assert not toggle.dark_btn.icon().isNull()

    changes: list[str] = []
    toggle.themeChanged.connect(changes.append)
    toggle.set_theme("dark")
    assert toggle.current_theme() == "Dark"
    assert changes == ["Dark"]
