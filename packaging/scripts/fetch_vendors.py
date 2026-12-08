"""Stage platform-specific external runtime payloads into vendor/.

Usage:
    uv run python packaging/scripts/fetch_vendors.py
    uv run python packaging/scripts/fetch_vendors.py --dry-run
    uv run python packaging/scripts/fetch_vendors.py --components tessdata playwright
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ALL_COMPONENTS = ("tesseract", "tessdata", "playwright", "libreoffice")
DEFAULT_COMPONENTS = ("tesseract", "tessdata", "playwright")
TESSDATA_BASE_URL = (
    "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{lang}.traineddata"
)


def get_repo_root() -> Path:
    """Resolve the ManiPDF repository root relative to this script."""
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    return current.parents[2]


def parse_components(raw_components: list[str]) -> list[str]:
    """Expand 'all' and deduplicate requested component names in order."""
    ordered: list[str] = []
    for item in raw_components:
        expanded = ALL_COMPONENTS if item == "all" else (item,)
        for name in expanded:
            if name not in ordered:
                ordered.append(name)
    return ordered


def parse_languages(raw_languages: str) -> list[str]:
    """Parse comma-separated Tesseract language codes."""
    langs = [lang.strip() for lang in raw_languages.split(",") if lang.strip()]
    return list(dict.fromkeys(langs))


def _dir_stats(
    root: Path, *, exclude_names: frozenset[str] = frozenset()
) -> tuple[int, float]:
    """Return (file_count, size_mb) for all regular files under root."""
    if not root.exists():
        return 0, 0.0
    file_count = 0
    total_bytes = 0
    for item in root.rglob("*"):
        if item.is_file() and item.name not in exclude_names:
            file_count += 1
            total_bytes += item.stat().st_size
    return file_count, round(total_bytes / (1024 * 1024), 3)


def _extract_archive(archive_path: Path, destination: Path) -> None:
    """Extract a .zip or .tar.* archive into destination."""
    destination.mkdir(parents=True, exist_ok=True)
    name_lower = archive_path.name.lower()
    if name_lower.endswith(".zip"):
        with zipfile.ZipFile(archive_path) as zf:
            zf.extractall(destination)
        return
    if any(
        name_lower.endswith(ext)
        for ext in (".tar", ".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2")
    ):
        with tarfile.open(archive_path) as tf:
            tf.extractall(destination)
        return
    raise RuntimeError(
        f"Unsupported archive format for '{archive_path}'. "
        "Provide a directory, .zip, or .tar.* archive."
    )


def _copy_tree_contents(source_dir: Path, target_dir: Path) -> None:
    """Copy a directory tree into target_dir, overwriting existing files."""
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)


def _expected_tesseract_target(output_dir: Path) -> Path:
    if sys.platform == "win32":
        return output_dir / "tesseract" / "tesseract.exe"
    return output_dir / "tesseract" / "bin" / "tesseract"


def _detect_system_tesseract() -> Path | None:
    found = shutil.which("tesseract")
    if found:
        return Path(found).resolve()
    fallbacks: tuple[Path, ...]
    if sys.platform == "win32":
        fallbacks = (
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        )
    elif sys.platform == "darwin":
        fallbacks = (
            Path("/opt/homebrew/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
            Path("/usr/bin/tesseract"),
        )
    else:
        fallbacks = (
            Path("/usr/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
        )
    for candidate in fallbacks:
        if candidate.is_file():
            return candidate
    return None


def stage_tessdata(
    output_dir: Path,
    languages: list[str],
    *,
    force: bool,
    dry_run: bool,
) -> None:
    """Download Tesseract .traineddata models into vendor/tesseract/tessdata."""
    target_dir = output_dir / "tesseract" / "tessdata"
    print(f"[tessdata] Target directory: {target_dir}")
    for lang in languages:
        url = TESSDATA_BASE_URL.format(lang=lang)
        dest_file = target_dir / f"{lang}.traineddata"
        if dest_file.is_file() and dest_file.stat().st_size > 0 and not force:
            print(f"[tessdata] Skipping '{lang}' (already staged at {dest_file})")
            continue
        if dry_run:
            print(f"[tessdata][dry-run] Would download {url} -> {dest_file}")
            continue

        target_dir.mkdir(parents=True, exist_ok=True)
        temp_file = dest_file.with_suffix(".traineddata.part")
        print(f"[tessdata] Downloading {url} -> {dest_file}")
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                with open(temp_file, "wb") as out_fh:
                    shutil.copyfileobj(response, out_fh)
            temp_file.replace(dest_file)
        except Exception as exc:
            if temp_file.exists():
                temp_file.unlink()
            raise RuntimeError(
                f"Failed to download tessdata '{lang}' from {url}: {exc}"
            ) from exc


def stage_playwright(
    output_dir: Path,
    *,
    force: bool,
    dry_run: bool,
) -> None:
    """Stage Playwright Chromium inside vendor/playwright/."""
    target_dir = output_dir / "playwright"
    cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
    already_staged = target_dir.is_dir() and any(target_dir.iterdir())
    if already_staged and not force:
        print(f"[playwright] Skipping (already staged at {target_dir})")
        return

    if dry_run:
        print(
            f"[playwright][dry-run] Would run {' '.join(cmd)} "
            f"with PLAYWRIGHT_BROWSERS_PATH={target_dir}"
        )
        return

    if force and target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(target_dir)
    print(f"[playwright] Installing Chromium into {target_dir}")
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(
            "Failed to install Playwright Chromium. Ensure 'playwright' is "
            f"installed in this environment. Details: {details}"
        )


def stage_tesseract(
    output_dir: Path,
    *,
    source: Path | None,
    force: bool,
    dry_run: bool,
) -> None:
    """Stage portable Tesseract binary and required shared libraries."""
    target_root = output_dir / "tesseract"
    target_exe = _expected_tesseract_target(output_dir)

    if target_exe.is_file() and not force:
        print(f"[tesseract] Skipping (already staged at {target_exe})")
        return

    detected_source = source or _detect_system_tesseract()
    if dry_run:
        source_desc = (
            str(detected_source)
            if detected_source is not None
            else "<system/runner Tesseract or --tesseract-source required>"
        )
        print(
            f"[tesseract][dry-run] Would stage Tesseract from {source_desc} "
            f"-> {target_exe}"
        )
        return

    if detected_source is None or not detected_source.exists():
        raise RuntimeError(
            "Tesseract binary not found for staging. Install Tesseract on this "
            "machine/CI runner (Windows: choco install tesseract / UB Mannheim; "
            "macOS: brew install tesseract; Linux: apt-get install tesseract-ocr) "
            "or pass --tesseract-source <path-to-dir-or-archive>."
        )

    if source is not None and source.is_file() and not source.name.lower().endswith(
        (".exe", "tesseract")
    ):
        print(f"[tesseract] Extracting archive {source} -> {target_root}")
        _extract_archive(source, target_root)
        return

    if source is not None and source.is_dir():
        print(f"[tesseract] Copying directory {source} -> {target_root}")
        _copy_tree_contents(source, target_root)
        return

    # Copy pre-installed executable + sibling shared libraries
    exe_path = detected_source
    target_exe.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(exe_path, target_exe)
    print(f"[tesseract] Staged executable {exe_path} -> {target_exe}")

    if sys.platform == "win32":
        for dll in exe_path.parent.glob("*.dll"):
            shutil.copy2(dll, target_root / dll.name)
    else:
        lib_source = exe_path.parent.parent / "lib"
        if lib_source.is_dir():
            lib_target = target_root / "lib"
            lib_target.mkdir(parents=True, exist_ok=True)
            patterns = ("*tesseract*.dylib", "*leptonica*.dylib")
            if sys.platform != "darwin":
                patterns = ("*tesseract*.so*", "*leptonica*.so*")
            for pattern in patterns:
                for lib_file in lib_source.glob(pattern):
                    if lib_file.is_file():
                        shutil.copy2(lib_file, lib_target / lib_file.name)


def _expected_libreoffice_target(output_dir: Path) -> Path:
    if sys.platform == "win32":
        return output_dir / "libreoffice" / "program" / "soffice.exe"
    if sys.platform == "darwin":
        return (
            output_dir
            / "libreoffice"
            / "LibreOffice.app"
            / "Contents"
            / "MacOS"
            / "soffice"
        )
    return output_dir / "libreoffice" / "program" / "soffice"


def stage_libreoffice(
    output_dir: Path,
    *,
    source: Path | None,
    force: bool,
    dry_run: bool,
) -> None:
    """Stage optional portable LibreOffice runtime into vendor/libreoffice/."""
    target_root = output_dir / "libreoffice"
    target_exe = _expected_libreoffice_target(output_dir)

    if target_exe.is_file() and not force:
        print(f"[libreoffice] Skipping (already staged at {target_exe})")
        return

    if dry_run:
        source_desc = (
            str(source)
            if source is not None
            else "<provide --libreoffice-source <local-dir-or-archive>>"
        )
        print(
            f"[libreoffice][dry-run] Would stage LibreOffice from {source_desc} "
            f"-> {target_root} (expected binary: {target_exe})"
        )
        return

    if source is None:
        raise RuntimeError(
            "LibreOffice is an opt-in component. Pass "
            "--libreoffice-source <local-portable-dir-or-archive> to stage "
            f"it into {target_root}."
        )
    if not source.exists():
        raise RuntimeError(f"LibreOffice source path does not exist: {source}")

    if force and target_root.exists():
        shutil.rmtree(target_root)

    if source.is_dir():
        print(f"[libreoffice] Copying {source} -> {target_root}")
        _copy_tree_contents(source, target_root)
    else:
        print(f"[libreoffice] Extracting {source} -> {target_root}")
        _extract_archive(source, target_root)


def write_manifest(
    output_dir: Path,
    components: list[str],
    *,
    dry_run: bool,
) -> dict[str, Any]:
    """Generate and persist vendor/manifest.json describing staged payloads."""
    component_dirs = {
        "tesseract": output_dir / "tesseract",
        "tessdata": output_dir / "tesseract" / "tessdata",
        "playwright": output_dir / "playwright",
        "libreoffice": output_dir / "libreoffice",
    }
    component_summary: dict[str, dict[str, Any]] = {}
    for name in components:
        comp_path = component_dirs[name]
        count, size_mb = _dir_stats(comp_path)
        component_summary[name] = {
            "path": str(comp_path.relative_to(output_dir)),
            "file_count": count,
            "size_mb": size_mb,
        }

    total_files, total_size_mb = _dir_stats(
        output_dir, exclude_names=frozenset({"manifest.json"})
    )
    manifest: dict[str, Any] = {
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "platform": sys.platform,
        "machine": platform.machine(),
        "components": components,
        "details": component_summary,
        "total_files": total_files,
        "total_size_mb": total_size_mb,
    }

    manifest_path = output_dir / "manifest.json"
    if dry_run:
        print(f"[manifest][dry-run] Would write manifest to {manifest_path}")
        return manifest

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[manifest] Wrote {manifest_path} ({total_files} files, {total_size_mb} MB)")
    return manifest


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for fetch_vendors.py."""
    parser = argparse.ArgumentParser(
        description="Stage external ManiPDF runtime dependencies into vendor/."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=get_repo_root() / "vendor",
        help="Destination directory for staged payloads (default: <repo_root>/vendor).",
    )
    parser.add_argument(
        "--components",
        nargs="+",
        choices=("all", *ALL_COMPONENTS),
        default=list(DEFAULT_COMPONENTS),
        help=(
            "Components to stage (default: tesseract tessdata playwright). "
            "Use 'all' to include optional libreoffice."
        ),
    )
    parser.add_argument(
        "--languages",
        default="eng,deu",
        help=(
            "Comma-separated Tesseract language codes for tessdata (default: eng,deu)."
        ),
    )
    parser.add_argument(
        "--tesseract-source",
        type=Path,
        default=None,
        help="Optional local path (directory, archive, or binary) for Tesseract.",
    )
    parser.add_argument(
        "--libreoffice-source",
        type=Path,
        default=None,
        help="Optional local path (directory or archive) for portable LibreOffice.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download or overwrite components even if already staged.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned staging actions without writing any files.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for staging vendor runtime dependencies."""
    parser = build_parser()
    args = parser.parse_args(argv)

    output_dir: Path = args.output_dir.resolve()
    components = parse_components(args.components)
    languages = parse_languages(args.languages)

    print(
        f"ManiPDF vendor staging | platform={sys.platform}/{platform.machine()} "
        f"| output={output_dir} | components={','.join(components)}"
    )

    for component in components:
        if component == "tesseract":
            stage_tesseract(
                output_dir,
                source=args.tesseract_source,
                force=args.force,
                dry_run=args.dry_run,
            )
        elif component == "tessdata":
            stage_tessdata(
                output_dir,
                languages,
                force=args.force,
                dry_run=args.dry_run,
            )
        elif component == "playwright":
            stage_playwright(
                output_dir,
                force=args.force,
                dry_run=args.dry_run,
            )
        elif component == "libreoffice":
            stage_libreoffice(
                output_dir,
                source=args.libreoffice_source,
                force=args.force,
                dry_run=args.dry_run,
            )

    write_manifest(output_dir, components, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
