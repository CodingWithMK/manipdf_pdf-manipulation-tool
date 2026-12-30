"""GUI layout, theme selector, and QSS verification unit tests for ManiPDF."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QSizePolicy,
    QSpacerItem,
    QSpinBox,
    QTabWidget,
)

from manipdf.gui.main import (
    FileDropZone,
    MainWindow,
    PageActionTab,
    ToolTab,
)
from manipdf.gui.widgets import ThemeSegmentedToggle


def _get_tab_by_name(window: MainWindow, panel_index: int, tab_name: str) -> ToolTab:
    panel = window.content_stack.widget(panel_index)
    tabs = panel.findChild(QTabWidget)
    assert tabs is not None
    for idx in range(tabs.count()):
        if tabs.tabText(idx) == tab_name:
            widget = tabs.widget(idx)
            assert isinstance(widget, ToolTab)
            return widget
    raise AssertionError(f"Tab '{tab_name}' not found in panel {panel_index}")


def test_main_window_initialization(qapp: QApplication) -> None:
    """Verify window title and icon setup."""
    window = MainWindow()
    assert window.windowTitle() == "ManiPDF"
    assert not window.windowIcon().isNull()


def test_rounded_logo_logic(qapp: QApplication) -> None:
    """Verify that the rounded pixmap generator produces a valid image."""
    window = MainWindow()
    logo_path = Path(__file__).resolve().parents[2] / "assets/images/ManiPDF_Logo.png"
    pixmap = window.get_rounded_pixmap(str(logo_path), 36)
    assert not pixmap.isNull()
    assert pixmap.width() == pixmap.height() == 36


def test_navigation_and_state(qapp: QApplication) -> None:
    """Verify navigation stack and busy state flags."""
    window = MainWindow()
    assert window.content_stack.currentIndex() == 0

    org_panel = window.content_stack.widget(0)
    tabs = org_panel.findChild(QTabWidget)
    assert tabs is not None
    merge_tab = tabs.widget(0)
    assert hasattr(merge_tab, "_is_busy")
    assert merge_tab._is_busy is False


def test_sidebar_active_accent(qapp: QApplication) -> None:
    """Verify red accent property toggles on sidebar buttons."""
    window = MainWindow()
    btn = window.nav_buttons[0]

    window.switch_page(0)
    assert btn.property("active") is True

    window.switch_page(1)
    assert btn.property("active") is False


def test_theme_switching_integrity(qapp: QApplication) -> None:
    """Verify theme switching applies correctly without crashing."""
    window = MainWindow()
    window.apply_theme("Light")
    assert "background-color: #FAFAFA" in window.styleSheet()
    assert window.theme_toggle.current_theme() == "Light"
    assert window.theme_toggle.light_btn.isChecked() is True
    assert window.theme_toggle.dark_btn.isChecked() is False

    window.apply_theme("Dark")
    assert "background-color: #1E1E1E" in window.styleSheet()
    assert window.theme_toggle.current_theme() == "Dark"
    assert window.theme_toggle.dark_btn.isChecked() is True
    assert window.theme_toggle.light_btn.isChecked() is False


def test_theme_segmented_toggle_switches_window_theme(qapp: QApplication) -> None:
    """Verify clicking and scripting ThemeSegmentedToggle updates stylesheet/state."""
    window = MainWindow()
    emitted: list[str] = []
    window.theme_toggle.themeChanged.connect(emitted.append)

    assert window.theme_toggle.current_theme() == "Dark"
    assert window.theme_toggle.dark_btn.isChecked() is True

    window.theme_toggle.light_btn.click()
    assert window.theme_toggle.current_theme() == "Light"
    assert window.theme_toggle.light_btn.isChecked() is True
    assert window.theme_toggle.dark_btn.isChecked() is False
    assert "background-color: #FAFAFA" in window.styleSheet()
    assert emitted == ["Light"]

    # Clicking already-active Light segment should not re-emit
    window.theme_toggle.light_btn.click()
    assert emitted == ["Light"]

    window.theme_toggle.set_theme("Dark")
    assert window.theme_toggle.current_theme() == "Dark"
    assert window.theme_toggle.dark_btn.isChecked() is True
    assert window.theme_toggle.light_btn.isChecked() is False
    assert "background-color: #1E1E1E" in window.styleSheet()
    assert emitted == ["Light", "Dark"]

    with pytest.raises(ValueError, match="Unsupported theme"):
        window.theme_toggle.set_theme("Solarized")


def test_cursor_pointers(qapp: QApplication) -> None:
    """Verify that interactive elements use the hand cursor."""
    window = MainWindow()
    assert window.nav_buttons[0].cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert isinstance(window.theme_toggle, ThemeSegmentedToggle)
    assert window.theme_toggle.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert (
        window.theme_toggle.light_btn.cursor().shape()
        == Qt.CursorShape.PointingHandCursor
    )
    assert (
        window.theme_toggle.dark_btn.cursor().shape()
        == Qt.CursorShape.PointingHandCursor
    )
    assert window.theme_combo is window.theme_toggle
    assert window.theme_combo.cursor().shape() == Qt.CursorShape.PointingHandCursor


def test_file_drop_zone_height_constraints(qapp: QApplication) -> None:
    """Verify FileDropZone enforces bounded vertical height and policies."""
    standard = FileDropZone(multiple=True)
    compact = FileDropZone(multiple=False, compact=True)

    assert standard.maximumHeight() <= 150
    assert compact.maximumHeight() <= 115
    assert compact.maximumHeight() < standard.maximumHeight()

    for zone in (standard, compact):
        policy = zone.sizePolicy()
        assert policy.horizontalPolicy() == QSizePolicy.Policy.Expanding
        assert policy.verticalPolicy() == QSizePolicy.Policy.Fixed

    window = MainWindow()
    drop_zones = window.findChildren(FileDropZone)
    assert len(drop_zones) >= 18
    for dz in drop_zones:
        assert dz.maximumHeight() <= 150
        assert dz.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Fixed

    overlay_tab = _get_tab_by_name(window, 0, "Overlay")
    mapping = overlay_tab.findChild(QComboBox)
    assert mapping.currentText() == "Repeat first stamp"
    mapping.setCurrentIndex(1)
    assert any(
        "Extra base pages" in label.text() for label in overlay_tab.findChildren(QLabel)
    )
    overlay_zones = overlay_tab.findChildren(FileDropZone)
    assert len(overlay_zones) == 2
    assert all(z.maximumHeight() <= 115 for z in overlay_zones)

    compare_tab = _get_tab_by_name(window, 4, "Compare")
    compare_zones = compare_tab.findChildren(FileDropZone)
    assert len(compare_zones) == 2
    assert all(z.maximumHeight() <= 115 for z in compare_zones)


def test_spinbox_width_constraints(qapp: QApplication) -> None:
    """Verify spinboxes in N-up and Create Blank have constrained widths."""
    window = MainWindow()

    nup_tab = _get_tab_by_name(window, 0, "N-up")
    nup_spins = nup_tab.findChildren(QSpinBox)
    assert len(nup_spins) == 2
    for spin in nup_spins:
        assert spin.maximumWidth() <= 200
        assert spin.width() <= 200

    blank_tab = _get_tab_by_name(window, 4, "Create Blank")
    blank_spins = blank_tab.findChildren(QSpinBox)
    assert len(blank_spins) == 1
    assert blank_spins[0].maximumWidth() <= 200
    assert blank_spins[0].width() <= 200

    all_spins = window.findChildren(QSpinBox)
    assert len(all_spins) == 4
    opacity = _get_tab_by_name(window, 0, "Overlay").findChild(QSpinBox)
    assert (opacity.minimum(), opacity.value(), opacity.maximum()) == (1, 35, 100)
    assert all(spin.maximumWidth() <= 200 for spin in all_spins)


def test_rotate_and_create_blank_explicit_labels(qapp: QApplication) -> None:
    """Verify Rotate has Rotation Angle label/combo and Create Blank has description."""
    window = MainWindow()

    rotate_tab = _get_tab_by_name(window, 0, "Rotate")
    assert isinstance(rotate_tab, PageActionTab)
    rotate_labels = [lbl.text() for lbl in rotate_tab.findChildren(QLabel)]
    assert "Rotation Angle:" in rotate_labels
    angle_combos = rotate_tab.findChildren(QComboBox)
    assert len(angle_combos) == 1
    assert angle_combos[0].maximumWidth() <= 200
    assert [angle_combos[0].itemText(i) for i in range(angle_combos[0].count())] == [
        "90",
        "180",
        "270",
    ]

    blank_tab = _get_tab_by_name(window, 4, "Create Blank")
    blank_labels = [lbl.text() for lbl in blank_tab.findChildren(QLabel)]
    assert "Create a new blank PDF document." in blank_labels
    assert "Number of Pages:" in blank_labels


def test_all_sub_tabs_instantiate_with_standard_layout(qapp: QApplication) -> None:
    """Verify all category panels and sub-tabs instantiate cleanly with layout rules."""
    window = MainWindow()
    expected_tabs = {
        0: ["Merge", "Split", "Delete", "Extract", "Sort", "Rotate", "N-up", "Overlay"],
        1: ["Encrypt", "Decrypt", "Redact", "Watermark"],
        2: ["Edit Text", "Page Numbers", "Compress"],
        3: ["Images to PDF", "PDF to Images"],
        4: ["OCR", "Compare", "Create Blank"],
    }
    expandable_tabs = {"Merge", "Extract"}

    for panel_idx, tab_names in expected_tabs.items():
        window.switch_page(panel_idx)
        panel = window.content_stack.widget(panel_idx)
        tab_widget = panel.findChild(QTabWidget)
        assert tab_widget is not None
        actual_names = [tab_widget.tabText(i) for i in range(tab_widget.count())]
        assert actual_names == tab_names

        for tab_idx, name in enumerate(tab_names):
            tab = tab_widget.widget(tab_idx)
            assert isinstance(tab, ToolTab)
            margins = tab.layout().contentsMargins()
            assert (
                margins.left(),
                margins.top(),
                margins.right(),
                margins.bottom(),
            ) == (24, 20, 24, 24)
            assert tab.layout().spacing() == 14
            assert tab.layout().alignment() == Qt.AlignmentFlag.AlignTop

            if name not in expandable_tabs:
                last_item = tab.layout().itemAt(tab.layout().count() - 1)
                assert isinstance(last_item, QSpacerItem)


def test_qss_explicit_arrow_styling_in_both_themes(qapp: QApplication) -> None:
    """Verify Dark and Light stylesheets explicitly style spinbox and combo arrows."""
    window = MainWindow()
    for theme in ("Dark", "Light"):
        window.apply_theme(theme)
        qss = window.styleSheet()
        assert "QSpinBox::up-arrow" in qss
        assert "QSpinBox::down-arrow" in qss
        assert "QComboBox::down-arrow" in qss
        assert "QComboBox QAbstractItemView" in qss


def test_page_action_tab_reads_indices_input(
    qapp: QApplication, tmp_path: Path
) -> None:
    """Verify PageActionTab.run reads indices_input without AttributeError."""
    window = MainWindow()
    delete_tab = _get_tab_by_name(window, 0, "Delete")
    assert isinstance(delete_tab, PageActionTab)
    delete_tab.file_path = tmp_path / "sample.pdf"
    delete_tab.indices_input.setText("1, 2")

    with (
        patch("manipdf.core.utils.get_page_count", return_value=5),
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=("", ""),
        ) as mock_dialog,
    ):
        delete_tab.run()
        mock_dialog.assert_called_once()


def test_missing_redaction_shows_error(
    qapp: QApplication, sample_pdf: Path, tmp_path: Path
) -> None:
    from time import monotonic, sleep

    from manipdf.gui.main import BasePanel

    panel = BasePanel("Test", "Test")
    tab = PageActionTab(panel, "redact")
    tab.file_path = sample_pdf
    tab.indices_input.setText("absent")
    output = tmp_path / "existing.pdf"
    output.write_bytes(b"existing")
    with (
        patch(
            "manipdf.gui.main.QFileDialog.getSaveFileName",
            return_value=(str(output), ""),
        ),
        patch.object(panel, "show_toast") as toast,
    ):
        tab.run()
        deadline = monotonic() + 15
        while tab._is_busy and monotonic() < deadline:
            qapp.processEvents()
            sleep(0.005)
        assert not tab._is_busy
        assert "No matches" in toast.call_args.args[0]
        assert toast.call_args.args[1] == "error"
        assert output.read_bytes() == b"existing"
