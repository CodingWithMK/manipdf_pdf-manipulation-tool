"""Drive real widgets in a disposable window, retaining the Qt process."""

import os
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QLineEdit,
    QPushButton,
    QTabWidget,
)

from manipdf.gui.main import FileDropZone, MainWindow

app = QApplication.instance() or QApplication(["ManiPDF benchmark"])
if app.platformName() == "offscreen":
    from pathlib import Path

    import reportlab

    font = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"
    families = QFontDatabase.applicationFontFamilies(
        QFontDatabase.addApplicationFont(str(font))
    )
    if not families:
        raise RuntimeError("No benchmark font available")
    app.setFont(QFont(families[0], 10))
app.setQuitOnLastWindowClosed(False)
TABS = {
    "blank": "Create Blank",
    "nup": "N-up",
    "edit-text": "Edit Text",
    "number": "Page Numbers",
    "to-pdf": "Images to PDF",
    "from-pdf": "PDF to Images",
    "images": "PDF to Images",
    "ocr": "OCR",
    "wrong-password": "Decrypt",
    "no-match": "Redact",
    "separate": "Extract",
    "preview": "Extract",
}


def select(window, name):
    for panel in range(window.content_stack.count()):
        section = window.content_stack.widget(panel)
        tabs = section.findChild(QTabWidget)
        if not tabs:
            continue
        for i in range(tabs.count()):
            if tabs.tabText(i) == name:
                window.nav_buttons[panel].click()
                tabs.setCurrentIndex(i)
                app.processEvents()
                return section, tabs.widget(i)
    raise RuntimeError("Missing tab")


def execute(job):
    op = job.case.action
    win = MainWindow()
    win.show()
    app.processEvents()
    panel, tab = select(win, TABS.get(op, op.capitalize()))
    button = tab.findChild(QPushButton, "PrimaryButton")
    zones = tab.findChildren(FileDropZone)
    deadline = time.monotonic() + job.timeout
    gaps = []

    def settle():
        while True:
            app.processEvents()
            gaps.append(time.monotonic())
            if not tab._is_busy:
                break
            if gaps[-1] > deadline:
                raise TimeoutError
            time.sleep(0.005)

    try:
        with (
            patch.object(
                QFileDialog, "getSaveFileName", return_value=(str(job.output), "")
            ),
            patch.object(
                QFileDialog, "getExistingDirectory", return_value=str(job.folder)
            ),
            patch.object(panel, "show_toast", wraps=panel.show_toast) as toast,
        ):
            gaps.append(time.monotonic())
            if len(zones) == 1:
                zones[0].files_dropped.emit(job.inputs)
            elif op != "blank":
                for zone, path in zip(zones, job.inputs, strict=True):
                    zone.files_dropped.emit([path])
            settle()
            if op in ("preview", "extract", "separate"):
                if (
                    tab._page_count != job.profile.pages
                    or not tab.viewer_layout.count()
                ):
                    raise ValueError
                tab.separate_pages_checkbox.setChecked(op == "separate")
            if op != "preview":
                fields = [
                    e
                    for e in tab.findChildren(QLineEdit)
                    if e.objectName() != "qt_spinbox_lineedit"
                ]
                values = {
                    "encrypt": [job.secret],
                    "decrypt": [job.secret],
                    "wrong-password": [job.secret],
                    "redact": [job.term],
                    "no-match": [job.password],
                    "watermark": ["BenchMarker"],
                    "edit-text": [job.term, "BenchMarker"],
                    "delete": ["1"],
                    "rotate": ["1"],
                    "sort": [",".join(map(str, range(job.profile.pages, 0, -1)))],
                    "extract": [",".join(str(i + 1) for i in job.indices)],
                }
                if op == "separate":
                    values[op] = values["extract"]
                for field, value in zip(fields, values.get(op, []), strict=False):
                    field.setText(value)
                if op == "images":
                    tab.findChild(QComboBox).setCurrentText("Extract all images")
                if op == "rotate":
                    tab.findChild(QComboBox).setCurrentText(str(job.case.angle))
                toast.reset_mock()
                if not button.isEnabled():
                    raise RuntimeError("Disabled")
                button.click()
                if not tab._is_busy:
                    raise RuntimeError("Worker never started")
                settle()
                if not button.isEnabled() or not toast.called:
                    raise RuntimeError("Missing GUI completion")
                args = toast.call_args.args
                if (len(args) > 1 and args[1] == "error") != job.expected_error:
                    raise ValueError
                if (
                    job.expected_error
                    and ("No matches" if op == "no-match" else "Incorrect password")
                    not in args[0]
                ):
                    raise ValueError
            return {
                "max_event_gap_ms": round(
                    max(b - a for a, b in zip(gaps, gaps[1:], strict=False)) * 1000, 2
                )
            }
    finally:
        if not win.grab().save(str(job.folder / "window.png")):
            raise OSError
        win.close()
        win.deleteLater()
        app.processEvents()
