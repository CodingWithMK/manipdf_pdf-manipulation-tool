"""Bundled-first runtime resolution for external ManiPDF dependencies.

This module uses only the Python standard library so it remains strictly
decoupled from GUI (PySide6) and CLI (Typer) adapters.
"""

from __future__ import annotations

import importlib
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DependencySource = Literal["bundled", "system", "missing"]


@dataclass(frozen=True)
class DependencyInfo:
    """Resolved runtime metadata for an external dependency or asset."""

    name: str
    available: bool
    path: Path | None
    source: DependencySource


def is_frozen() -> bool:
    """Return True when running inside a frozen bundle (e.g. PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def get_bundle_root() -> Path:
    """Resolve the active application bundle root or repository root."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent

    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").is_file():
            return parent

    if len(current.parents) > 3:
        return current.parents[3]
    return current.parents[-1]


def _iter_vendor_dirs() -> list[Path]:
    """Return candidate vendor directories in priority order."""
    primary = get_bundle_root() / "vendor"
    candidates = [primary]
    if is_frozen():
        exe_vendor = Path(sys.executable).resolve().parent / "vendor"
        if exe_vendor != primary:
            candidates.append(exe_vendor)
    return candidates


def get_vendor_dir() -> Path:
    """Return the active vendor directory, checking next to sys.executable if frozen."""
    candidates = _iter_vendor_dirs()
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _has_traineddata(directory: Path) -> bool:
    try:
        return directory.is_dir() and any(directory.glob("*.traineddata"))
    except OSError:
        return False


def _is_non_empty_dir(directory: Path) -> bool:
    try:
        return directory.is_dir() and any(directory.iterdir())
    except OSError:
        return False


def _tesseract_bundled_relpaths() -> tuple[Path, ...]:
    if sys.platform == "win32":
        return (
            Path("tesseract") / "tesseract.exe",
            Path("tesseract") / "bin" / "tesseract.exe",
        )
    return (
        Path("tesseract") / "bin" / "tesseract",
        Path("tesseract") / "tesseract",
    )


def _tesseract_system_fallbacks() -> tuple[Path, ...]:
    if sys.platform == "win32":
        return (
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        )
    if sys.platform == "darwin":
        return (
            Path("/opt/homebrew/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
            Path("/usr/bin/tesseract"),
        )
    return (
        Path("/usr/bin/tesseract"),
        Path("/usr/local/bin/tesseract"),
    )


def resolve_tesseract_cmd() -> tuple[Path | None, DependencySource]:
    """Resolve the Tesseract OCR executable in strict bundled-first order."""
    for vendor_dir in _iter_vendor_dirs():
        for relpath in _tesseract_bundled_relpaths():
            candidate = vendor_dir / relpath
            if _is_file(candidate):
                return candidate, "bundled"

    found = shutil.which("tesseract")
    if found:
        return Path(found), "system"

    for fallback in _tesseract_system_fallbacks():
        if _is_file(fallback):
            return fallback, "system"

    return None, "missing"


def resolve_tessdata_dir() -> tuple[Path | None, DependencySource]:
    """Resolve the Tesseract traineddata directory in bundled-first order."""
    for vendor_dir in _iter_vendor_dirs():
        for relpath in (
            Path("tesseract") / "tessdata",
            Path("tesseract") / "share" / "tessdata",
        ):
            candidate = vendor_dir / relpath
            if _has_traineddata(candidate):
                return candidate, "bundled"

    env_prefix = os.environ.get("TESSDATA_PREFIX")
    if env_prefix:
        env_path = Path(env_prefix)
        if _has_traineddata(env_path):
            return env_path, "system"
        if _has_traineddata(env_path / "tessdata"):
            return env_path / "tessdata", "system"
        if env_path.is_dir():
            return env_path, "system"

    tesseract_cmd, _ = resolve_tesseract_cmd()
    if tesseract_cmd is not None:
        adjacent_candidates = (
            tesseract_cmd.parent / "tessdata",
            tesseract_cmd.parent.parent / "share" / "tessdata",
            tesseract_cmd.parent.parent / "tessdata",
        )
        for candidate in adjacent_candidates:
            if _has_traineddata(candidate):
                return candidate, "system"

    for fallback in (
        Path("/opt/homebrew/share/tessdata"),
        Path("/usr/local/share/tessdata"),
        Path("/usr/share/tessdata"),
    ):
        if _has_traineddata(fallback):
            return fallback, "system"

    return None, "missing"


def _playwright_system_cache_candidates() -> list[Path]:
    candidates: list[Path] = []
    if sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Caches" / "ms-playwright")
    elif sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "ms-playwright")
        candidates.append(Path.home() / "AppData" / "Local" / "ms-playwright")
    else:
        candidates.append(Path.home() / ".cache" / "ms-playwright")
    return candidates


def resolve_playwright_browsers_path() -> tuple[Path | None, DependencySource]:
    """Resolve the Playwright browser cache directory in bundled-first order."""
    for vendor_dir in _iter_vendor_dirs():
        bundled = vendor_dir / "playwright"
        if _is_non_empty_dir(bundled):
            return bundled, "bundled"

    env_browsers = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env_browsers:
        env_path = Path(env_browsers)
        if _is_non_empty_dir(env_path):
            return env_path, "system"

    for candidate in _playwright_system_cache_candidates():
        if _is_non_empty_dir(candidate):
            return candidate, "system"

    return None, "missing"


def _libreoffice_bundled_relpaths() -> tuple[Path, ...]:
    if sys.platform == "win32":
        return (Path("libreoffice") / "program" / "soffice.exe",)
    if sys.platform == "darwin":
        return (
            Path("libreoffice")
            / "LibreOffice.app"
            / "Contents"
            / "MacOS"
            / "soffice",
            Path("libreoffice") / "program" / "soffice",
        )
    return (Path("libreoffice") / "program" / "soffice",)


def _libreoffice_system_fallbacks() -> tuple[Path, ...]:
    if sys.platform == "win32":
        return (
            Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
            Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
        )
    if sys.platform == "darwin":
        return (
            Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
            Path("/opt/homebrew/bin/soffice"),
            Path("/usr/local/bin/soffice"),
        )
    return (
        Path("/usr/bin/soffice"),
        Path("/usr/bin/libreoffice"),
        Path("/usr/local/bin/soffice"),
    )


def resolve_libreoffice_cmd() -> tuple[Path | None, DependencySource]:
    """Resolve the LibreOffice (soffice) executable in bundled-first order."""
    for vendor_dir in _iter_vendor_dirs():
        for relpath in _libreoffice_bundled_relpaths():
            candidate = vendor_dir / relpath
            if _is_file(candidate):
                return candidate, "bundled"

    for exe_name in ("soffice", "libreoffice"):
        found = shutil.which(exe_name)
        if found:
            return Path(found), "system"

    for fallback in _libreoffice_system_fallbacks():
        if _is_file(fallback):
            return fallback, "system"

    return None, "missing"


def configure_ocr_runtime() -> tuple[Path | None, Path | None]:
    """Configure pytesseract and TESSDATA_PREFIX using bundled-first discovery."""
    tesseract_path, _ = resolve_tesseract_cmd()
    tessdata_dir, _ = resolve_tessdata_dir()

    if tesseract_path is not None:
        try:
            pytesseract_mod = importlib.import_module("pytesseract")
            pytesseract_mod.pytesseract.tesseract_cmd = str(tesseract_path)
        except ImportError:
            pass

    if tessdata_dir is not None:
        os.environ["TESSDATA_PREFIX"] = str(tessdata_dir)

    return tesseract_path, tessdata_dir


def configure_playwright_runtime() -> Path | None:
    """Pin PLAYWRIGHT_BROWSERS_PATH when bundled Playwright browsers are present."""
    browsers_path, source = resolve_playwright_browsers_path()
    if browsers_path is not None and source == "bundled":
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers_path)
    return browsers_path


def get_dependency_status() -> dict[str, DependencyInfo]:
    """Inspect all managed external dependencies and return structured status."""
    resolvers = (
        ("tesseract", resolve_tesseract_cmd),
        ("tessdata", resolve_tessdata_dir),
        ("playwright", resolve_playwright_browsers_path),
        ("libreoffice", resolve_libreoffice_cmd),
    )
    status: dict[str, DependencyInfo] = {}
    for name, resolver in resolvers:
        path, source = resolver()
        status[name] = DependencyInfo(
            name=name,
            available=path is not None,
            path=path,
            source=source,
        )
    return status
