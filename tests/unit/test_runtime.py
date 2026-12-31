"""Unit tests for bundled-first runtime resolution and vendor staging."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytesseract
import pytest

from manipdf.core import runtime
from manipdf.core.advanced import ocr_pdf
from manipdf.core.conversions import office_to_pdf

REPO_ROOT = Path(__file__).resolve().parents[2]
FETCH_VENDORS_SCRIPT = REPO_ROOT / "packaging" / "scripts" / "fetch_vendors.py"


def _bundled_tesseract_path(vendor_dir: Path) -> Path:
    if sys.platform == "win32":
        return vendor_dir / "tesseract" / "tesseract.exe"
    return vendor_dir / "tesseract" / "bin" / "tesseract"


def _bundled_libreoffice_path(vendor_dir: Path) -> Path:
    if sys.platform == "win32":
        return vendor_dir / "libreoffice" / "program" / "soffice.exe"
    if sys.platform == "darwin":
        return (
            vendor_dir
            / "libreoffice"
            / "LibreOffice.app"
            / "Contents"
            / "MacOS"
            / "soffice"
        )
    return vendor_dir / "libreoffice" / "program" / "soffice"


def _touch_file(path: Path, content: bytes = b"stub") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _isolate_runtime_root(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    """Point runtime discovery at an isolated temp root with no host fallbacks."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(root), raising=False)
    monkeypatch.setattr(sys, "executable", str(root / "ManiPDF"), raising=False)
    monkeypatch.setattr(runtime, "_tesseract_system_fallbacks", lambda: ())
    monkeypatch.setattr(runtime, "_libreoffice_system_fallbacks", lambda: ())
    monkeypatch.setattr(runtime, "_playwright_system_cache_candidates", lambda: [])
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)


def test_runtime_module_uses_only_stdlib_imports() -> None:
    """Ensure core/runtime.py stays free of PySide6, Typer, and 3rd-party deps."""
    source = (REPO_ROOT / "src" / "manipdf" / "core" / "runtime.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(source)
    imported_roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    assert "PySide6" not in imported_roots
    assert "typer" not in imported_roots
    assert imported_roots <= sys.stdlib_module_names


def test_get_bundle_root_dev_and_frozen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    assert runtime.is_frozen() is False
    assert runtime.get_bundle_root() == REPO_ROOT

    # Frozen with _MEIPASS
    meipass_dir = tmp_path / "meipass"
    meipass_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass_dir), raising=False)
    assert runtime.is_frozen() is True
    assert runtime.get_bundle_root() == meipass_dir

    # Frozen without _MEIPASS falls back to sys.executable parent
    exe_dir = tmp_path / "app_dir"
    exe_dir.mkdir()
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "ManiPDF.exe"), raising=False)
    assert runtime.get_bundle_root() == exe_dir.resolve()


def test_get_vendor_dir_frozen_checks_executable_sibling(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    meipass_dir = tmp_path / "dist" / "_internal"
    meipass_dir.mkdir(parents=True)
    exe_dir = tmp_path / "dist"
    sibling_vendor = exe_dir / "vendor"
    sibling_vendor.mkdir()

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass_dir), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "ManiPDF.exe"), raising=False)

    assert runtime.get_vendor_dir() == sibling_vendor.resolve()


def test_resolve_tesseract_bundled_takes_precedence_over_system(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    bundled_exe = _touch_file(_bundled_tesseract_path(tmp_path / "vendor"))
    system_exe = _touch_file(tmp_path / "sys_bin" / "tesseract")
    monkeypatch.setattr(shutil, "which", lambda _name: str(system_exe))

    path, source = runtime.resolve_tesseract_cmd()
    assert path == bundled_exe
    assert source == "bundled"


def test_resolve_tesseract_system_fallback_and_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    system_exe = _touch_file(tmp_path / "sys_bin" / "tesseract")
    monkeypatch.setattr(shutil, "which", lambda _name: str(system_exe))

    path, source = runtime.resolve_tesseract_cmd()
    assert path == system_exe
    assert source == "system"

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert runtime.resolve_tesseract_cmd() == (None, "missing")


def test_resolve_tessdata_bundled_env_adjacent_and_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    # Empty bundled tessdata (no .traineddata) must not qualify as bundled
    empty_bundled = tmp_path / "vendor" / "tesseract" / "tessdata"
    empty_bundled.mkdir(parents=True)
    assert runtime.resolve_tessdata_dir() == (None, "missing")

    # TESSDATA_PREFIX fallback
    env_tessdata = tmp_path / "env_tessdata"
    _touch_file(env_tessdata / "eng.traineddata")
    monkeypatch.setenv("TESSDATA_PREFIX", str(env_tessdata))
    assert runtime.resolve_tessdata_dir() == (env_tessdata, "system")

    # Bundled tessdata with .traineddata beats TESSDATA_PREFIX
    _touch_file(empty_bundled / "eng.traineddata")
    assert runtime.resolve_tessdata_dir() == (empty_bundled, "bundled")

    # Adjacent fallback next to resolved system tesseract binary
    (empty_bundled / "eng.traineddata").unlink()
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)
    sys_tess = _touch_file(tmp_path / "sys_tess" / "tesseract")
    adjacent_tessdata = tmp_path / "sys_tess" / "tessdata"
    _touch_file(adjacent_tessdata / "deu.traineddata")
    monkeypatch.setattr(shutil, "which", lambda _name: str(sys_tess))
    assert runtime.resolve_tessdata_dir() == (adjacent_tessdata, "system")


def test_configure_ocr_runtime_sets_pytesseract_and_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    bundled_exe = _touch_file(_bundled_tesseract_path(tmp_path / "vendor"))
    bundled_tessdata = tmp_path / "vendor" / "tesseract" / "tessdata"
    _touch_file(bundled_tessdata / "eng.traineddata")
    original_cmd = pytesseract.pytesseract.tesseract_cmd

    try:
        tess_cmd, tessdata_dir = runtime.configure_ocr_runtime()
        assert tess_cmd == bundled_exe
        assert tessdata_dir == bundled_tessdata
        assert pytesseract.pytesseract.tesseract_cmd == str(bundled_exe)
        assert os.environ["TESSDATA_PREFIX"] == str(bundled_tessdata)
    finally:
        pytesseract.pytesseract.tesseract_cmd = original_cmd


def test_configure_playwright_runtime_bundled_vs_system(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)

    # Empty vendor/playwright should not be treated as available
    empty_pw = tmp_path / "vendor" / "playwright"
    empty_pw.mkdir(parents=True)
    assert runtime.resolve_playwright_browsers_path() == (None, "missing")
    assert runtime.configure_playwright_runtime() is None
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ

    # System cache resolves as "system" without forcing PLAYWRIGHT_BROWSERS_PATH
    sys_cache = tmp_path / "ms-playwright"
    _touch_file(sys_cache / "chromium-1234" / "chrome")
    monkeypatch.setattr(
        runtime, "_playwright_system_cache_candidates", lambda: [sys_cache]
    )
    assert runtime.resolve_playwright_browsers_path() == (sys_cache, "system")
    assert runtime.configure_playwright_runtime() == sys_cache
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ

    # Non-empty bundled vendor/playwright takes precedence and sets env var
    _touch_file(empty_pw / "chromium-1234" / "chrome")
    assert runtime.resolve_playwright_browsers_path() == (empty_pw, "bundled")
    assert runtime.configure_playwright_runtime() == empty_pw
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == str(empty_pw)


def test_resolve_libreoffice_bundled_system_and_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert runtime.resolve_libreoffice_cmd() == (None, "missing")

    sys_soffice = _touch_file(tmp_path / "sys_lo" / "soffice")
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: str(sys_soffice) if name == "soffice" else None,
    )
    assert runtime.resolve_libreoffice_cmd() == (sys_soffice, "system")

    bundled_lo = _touch_file(_bundled_libreoffice_path(tmp_path / "vendor"))
    assert runtime.resolve_libreoffice_cmd() == (bundled_lo, "bundled")


def test_get_dependency_status_reports_all_dependencies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    bundled_tess = _touch_file(_bundled_tesseract_path(tmp_path / "vendor"))
    bundled_pw = tmp_path / "vendor" / "playwright"
    _touch_file(bundled_pw / "chromium" / "chrome")

    status = runtime.get_dependency_status()
    assert set(status.keys()) == {"tesseract", "tessdata", "playwright", "libreoffice"}
    assert status["tesseract"] == runtime.DependencyInfo(
        name="tesseract", available=True, path=bundled_tess, source="bundled"
    )
    assert status["tessdata"] == runtime.DependencyInfo(
        name="tessdata", available=False, path=None, source="missing"
    )
    assert status["playwright"] == runtime.DependencyInfo(
        name="playwright", available=True, path=bundled_pw, source="bundled"
    )
    assert status["libreoffice"] == runtime.DependencyInfo(
        name="libreoffice", available=False, path=None, source="missing"
    )


def test_office_to_pdf_uses_resolved_binary_and_isolated_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    bundled_lo = _touch_file(_bundled_libreoffice_path(tmp_path / "vendor"))
    docx_path = _touch_file(tmp_path / "sample.docx", b"fake docx")
    out_dir = tmp_path / "converted"

    with patch("manipdf.core.conversions.subprocess.run") as mock_run:
        result = office_to_pdf(docx_path, out_dir)
        assert result == out_dir / "sample.pdf"
        assert out_dir.is_dir()
        mock_run.assert_called_once()
        cmd = mock_run.call_args.args[0]
        assert cmd[0] == str(bundled_lo)
        profile_args = [arg for arg in cmd if arg.startswith("-env:UserInstallation=")]
        assert len(profile_args) == 1
        assert profile_args[0].startswith("-env:UserInstallation=file://")
        assert "--headless" in cmd
        assert "--convert-to" in cmd
        assert "pdf" in cmd


def test_office_to_pdf_missing_and_timeout_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    docx_path = _touch_file(tmp_path / "sample.docx", b"fake docx")
    out_dir = tmp_path / "out"

    with pytest.raises(RuntimeError, match="LibreOffice not found"):
        office_to_pdf(docx_path, out_dir)

    _touch_file(_bundled_libreoffice_path(tmp_path / "vendor"))
    with patch(
        "manipdf.core.conversions.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd=["soffice"], timeout=5),
    ):
        with pytest.raises(RuntimeError, match="timed out after 5 seconds"):
            office_to_pdf(docx_path, out_dir, timeout=5)


def test_ocr_pdf_missing_tesseract_and_missing_language_pack(
    monkeypatch: pytest.MonkeyPatch, sample_pdf: Path, tmp_path: Path
) -> None:
    _isolate_runtime_root(monkeypatch, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    out_pdf = tmp_path / "ocr.pdf"

    with pytest.raises(RuntimeError, match="Tesseract OCR was not found"):
        ocr_pdf(sample_pdf, out_pdf)

    _touch_file(_bundled_tesseract_path(tmp_path / "vendor"))
    tessdata_dir = tmp_path / "vendor" / "tesseract" / "tessdata"
    _touch_file(tessdata_dir / "eng.traineddata")

    with pytest.raises(RuntimeError, match="OCR language pack unavailable.*fra"):
        ocr_pdf(sample_pdf, out_pdf, language="eng+fra")


def test_fetch_vendors_dry_run_exits_cleanly_without_writing(tmp_path: Path) -> None:
    output_dir = tmp_path / "vendor_dry_run"
    result = subprocess.run(
        [
            sys.executable,
            str(FETCH_VENDORS_SCRIPT),
            "--dry-run",
            "--output-dir",
            str(output_dir),
            "--components",
            "all",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "[tessdata][dry-run]" in result.stdout
    assert "[playwright][dry-run]" in result.stdout
    assert "[tesseract][dry-run]" in result.stdout
    assert "[libreoffice][dry-run]" in result.stdout
    assert "[manifest][dry-run]" in result.stdout
    assert not output_dir.exists()


def test_fetch_vendors_stages_local_sources_and_writes_manifest(tmp_path: Path) -> None:
    fake_tess_src = tmp_path / "src_tess"
    if sys.platform == "win32":
        _touch_file(fake_tess_src / "tesseract.exe", b"exe")
        _touch_file(fake_tess_src / "leptonica.dll", b"dll")
    else:
        _touch_file(fake_tess_src / "bin" / "tesseract", b"elf")

    fake_lo_src = tmp_path / "src_lo"
    if sys.platform == "win32":
        _touch_file(fake_lo_src / "program" / "soffice.exe", b"lo")
    elif sys.platform == "darwin":
        _touch_file(
            fake_lo_src / "LibreOffice.app" / "Contents" / "MacOS" / "soffice", b"lo"
        )
    else:
        _touch_file(fake_lo_src / "program" / "soffice", b"lo")

    output_dir = tmp_path / "staged_vendor"
    result = subprocess.run(
        [
            sys.executable,
            str(FETCH_VENDORS_SCRIPT),
            "--output-dir",
            str(output_dir),
            "--components",
            "tesseract",
            "libreoffice",
            "--tesseract-source",
            str(fake_tess_src),
            "--libreoffice-source",
            str(fake_lo_src),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    manifest_path = output_dir / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["platform"] == sys.platform
    assert manifest["components"] == ["tesseract", "libreoffice"]
    assert manifest["total_files"] >= 2
    assert _bundled_tesseract_path(output_dir).is_file()
    assert _bundled_libreoffice_path(output_dir).is_file()
