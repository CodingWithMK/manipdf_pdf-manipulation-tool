"""Shared pytest fixtures for ManiPDF core, CLI, GUI, and E2E test suites."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from reportlab.pdfgen.canvas import Canvas

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    """Create or reuse the session-wide QApplication instance."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    assert isinstance(app, QApplication)
    return app


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    """Create a 3-page sample PDF."""
    path = tmp_path / "sample.pdf"
    doc = Canvas(str(path))
    for i in range(3):
        doc.drawString(50, 842 - 50, f"Page {i + 1}")
        doc.showPage()
    doc.save()
    return path


@pytest.fixture
def another_pdf(tmp_path: Path) -> Path:
    """Create another 1-page sample PDF."""
    path = tmp_path / "another.pdf"
    doc = Canvas(str(path))
    doc.drawString(50, 842 - 50, "Another Page")
    doc.save()
    return path


@pytest.fixture
def rust_pdf(tmp_path: Path) -> Path:
    """Return the real rust-for-beginners.pdf or a deterministic 6-page fallback."""
    candidate = REPO_ROOT / "rust-for-beginners.pdf"
    if candidate.exists():
        return candidate

    fallback = tmp_path / "rust-for-beginners.pdf"
    doc = Canvas(str(fallback))
    for i in range(6):
        header = "Rust for Beginners - Made with Obsidian" if i == 0 else f"Chapter {i}"
        doc.drawString(50, 842 - 72, header)
        doc.drawString(50, 842 - 110, f"Sample Rust content for page {i + 1}.")
        doc.showPage()
    doc.save()
    return fallback
