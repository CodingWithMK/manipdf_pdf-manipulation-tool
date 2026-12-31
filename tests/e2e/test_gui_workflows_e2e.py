"""End-to-end GUI-to-core workflow tests using real QThreadPool execution."""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication, QPushButton, QSpinBox, QTabWidget

from manipdf.gui.main import (
    MainWindow,
    MergeTab,
    PageActionTab,
    SelectiveExtractTab,
    SplitTab,
    ToolTab,
)


def _get_tab(window: MainWindow, panel_idx: int, name: str) -> ToolTab:
    panel = window.content_stack.widget(panel_idx)
    tabs = panel.findChild(QTabWidget)
    assert tabs is not None
    for i in range(tabs.count()):
        if tabs.tabText(i) == name:
            tab = tabs.widget(i)
            assert isinstance(tab, ToolTab)
            return tab
    raise AssertionError(f"Tab '{name}' not found")


def _wait_for_tab_idle(
    app: QApplication, tab: ToolTab, timeout_sec: float = 10.0
) -> None:
    """Drain QThreadPool and Qt events until the tab's async task finishes."""
    QThreadPool.globalInstance().waitForDone(int(timeout_sec * 1000))
    deadline = time.monotonic() + timeout_sec
    while tab._is_busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert tab._is_busy is False


def test_e2e_gui_merge_workflow(
    qapp: QApplication, sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    window = MainWindow()
    merge_tab = _get_tab(window, 0, "Merge")
    assert isinstance(merge_tab, MergeTab)
    out_pdf = tmp_path / "gui_merged.pdf"

    merge_tab.add_files([sample_pdf, another_pdf])
    with (
        patch("manipdf.gui.main.ToastNotification"),
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(out_pdf), "PDF Files (*.pdf)"),
        ),
    ):
        merge_tab.action_btn.click()
        _wait_for_tab_idle(qapp, merge_tab)

    assert out_pdf.exists()
    assert merge_tab.file_list.count() == 0
    with PdfReader(out_pdf) as doc:
        assert len(doc.pages) == 4


def test_e2e_gui_split_workflow(
    qapp: QApplication, sample_pdf: Path, tmp_path: Path
) -> None:
    window = MainWindow()
    split_tab = _get_tab(window, 0, "Split")
    assert isinstance(split_tab, SplitTab)
    out_dir = tmp_path / "gui_split"

    split_tab.set_file([sample_pdf])
    with (
        patch("manipdf.gui.main.ToastNotification"),
        patch(
            "manipdf.gui.main.QFileDialog.getExistingDirectory",
            return_value=str(out_dir),
        ),
    ):
        split_tab.action_btn.click()
        _wait_for_tab_idle(qapp, split_tab)

    assert len(list(out_dir.glob("page_*.pdf"))) == 3


def test_e2e_gui_delete_and_rotate_workflows(
    qapp: QApplication, sample_pdf: Path, tmp_path: Path
) -> None:
    window = MainWindow()

    # Delete page 2
    del_tab = _get_tab(window, 0, "Delete")
    assert isinstance(del_tab, PageActionTab)
    deleted_pdf = tmp_path / "gui_deleted.pdf"
    del_tab.file_path = sample_pdf
    del_tab.indices_input.setText("2")
    with (
        patch("manipdf.gui.main.ToastNotification"),
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(deleted_pdf), "PDF (*.pdf)"),
        ),
    ):
        del_tab.action_btn.click()
        _wait_for_tab_idle(qapp, del_tab)

    with PdfReader(deleted_pdf) as doc:
        assert len(doc.pages) == 2
        assert [p.extract_text().strip() for p in doc.pages] == ["Page 1", "Page 3"]

    # Rotate page 1 by 180 degrees
    rot_tab = _get_tab(window, 0, "Rotate")
    assert isinstance(rot_tab, PageActionTab)
    rotated_pdf = tmp_path / "gui_rotated.pdf"
    rot_tab.file_path = deleted_pdf
    rot_tab.indices_input.setText("1")
    rot_tab.angle_combo.setCurrentText("180")
    with (
        patch("manipdf.gui.main.ToastNotification"),
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(rotated_pdf), "PDF (*.pdf)"),
        ),
    ):
        rot_tab.action_btn.click()
        _wait_for_tab_idle(qapp, rot_tab)

    with PdfReader(rotated_pdf) as doc:
        assert doc.pages[0].rotation == 180
        assert doc.pages[1].rotation == 0


def test_e2e_gui_selective_extract_combined_and_separate(
    qapp: QApplication, sample_pdf: Path, tmp_path: Path
) -> None:
    window = MainWindow()
    extract_tab = _get_tab(window, 0, "Extract")
    assert isinstance(extract_tab, SelectiveExtractTab)

    with patch("manipdf.gui.main.ToastNotification"):
        # Load PDF asynchronously to populate thumbnails
        extract_tab.load_pdf([sample_pdf])
        _wait_for_tab_idle(qapp, extract_tab)
        assert extract_tab.viewer_layout.count() == 3

        # Combined extraction
        combined_pdf = tmp_path / "gui_extracted.pdf"
        extract_tab.intervals_input.setText("1, 3")
        extract_tab.separate_pages_checkbox.setChecked(False)
        with patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(combined_pdf), "PDF Files (*.pdf)"),
        ):
            extract_tab.action_btn.click()
            _wait_for_tab_idle(qapp, extract_tab)
        with PdfReader(combined_pdf) as doc:
            assert [p.extract_text().strip() for p in doc.pages] == ["Page 1", "Page 3"]

        # Separate-file extraction
        sep_dir = tmp_path / "gui_extract_sep"
        extract_tab.separate_pages_checkbox.setChecked(True)
        with patch(
            "manipdf.gui.main.QFileDialog.getExistingDirectory",
            return_value=str(sep_dir),
        ):
            extract_tab.action_btn.click()
            _wait_for_tab_idle(qapp, extract_tab)
        assert sorted(p.name for p in sep_dir.glob("*.pdf")) == [
            "sample_p001.pdf",
            "sample_p003.pdf",
        ]


def test_e2e_gui_create_blank_workflow(qapp: QApplication, tmp_path: Path) -> None:
    window = MainWindow()
    blank_tab = _get_tab(window, 4, "Create Blank")
    spin = blank_tab.findChild(QSpinBox)
    btn = blank_tab.findChild(QPushButton, "PrimaryButton")
    assert spin is not None and btn is not None

    out_pdf = tmp_path / "gui_blank.pdf"
    spin.setValue(4)
    with (
        patch("manipdf.gui.main.ToastNotification"),
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(out_pdf), "PDF (*.pdf)"),
        ),
    ):
        btn.click()
        _wait_for_tab_idle(qapp, blank_tab)

    assert out_pdf.exists()
    with PdfReader(out_pdf) as doc:
        assert len(doc.pages) == 4


def test_extract_changes_document_and_scrolls(
    qapp: QApplication, sample_pdf: Path, tmp_path: Path
) -> None:
    large = tmp_path / "large.pdf"
    from manipdf.core.advanced import create_blank_pdf

    create_blank_pdf(large, 100)
    window = MainWindow()
    tab = _get_tab(window, 0, "Extract")
    assert isinstance(tab, SelectiveExtractTab)
    tabs = window.content_stack.widget(0).findChild(QTabWidget)
    tabs.setCurrentWidget(tab)
    window.show()
    qapp.processEvents()
    tab.load_pdf([sample_pdf])
    tab.load_pdf([large])
    _wait_for_tab_idle(qapp, tab)
    assert tab._page_count == 100
    assert 0 < tab.viewer_layout.count() < 20
    bar = tab.scroll_area.horizontalScrollBar()
    assert bar.maximum() > 0
    bar.setValue(bar.maximum())
    tab._refresh_preview()
    _wait_for_tab_idle(qapp, tab)
    assert tab._window[1] == 100
    assert 0 < tab.viewer_layout.count() < 20
    tab.load_pdf([sample_pdf])
    _wait_for_tab_idle(qapp, tab)
    assert tab._window == (0, 3)
    window.close()
