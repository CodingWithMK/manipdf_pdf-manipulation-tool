import hashlib
import io
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path

from PIL import Image

from manipdf.core.runtime import resolve_libreoffice_cmd


def images_to_pdf(image_paths: list[Path], output_path: Path) -> None:
    from ._canvas import Canvas

    if not image_paths:
        raise ValueError("Select at least one image.")
    output = Canvas(str(output_path))
    for path in image_paths:
        with Image.open(path) as image:
            w, h = image.size
            dx, dy = image.info.get("dpi", (96, 96))
            width, height = 72 * w / (dx or 96), 72 * h / (dy or 96)
        output.setPageSize((width, height))
        output.drawImage(str(path), 0, 0, width, height, mask="auto")
        output.showPage()
    output.save()


def pdf_to_images(input_path: Path, output_dir: Path, dpi: int = 300) -> list[Path]:
    from manipdf.core.render import document, render_image

    output_dir.mkdir(parents=True, exist_ok=True)
    images = []
    with document(input_path) as doc:
        for i in range(len(doc)):
            path = output_dir / f"page_{i + 1}.png"
            with closing(doc[i]) as page, render_image(page, dpi / 72) as image:
                image.save(path, dpi=(dpi, dpi), compress_level=3)
            images.append(path)
    return images


def extract_images_from_pdf(
    input_path: Path, output_dir: Path, unique: bool = False
) -> list[Path]:
    from pypdf import PdfReader

    seen: set[tuple[int, int, bytes]] = set()
    output_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for i, page in enumerate(PdfReader(input_path).pages, 1):
        for j, image in enumerate(page.images, 1):
            if unique:
                with Image.open(io.BytesIO(image.data)) as decoded:
                    pixels = decoded.convert("RGBA")
                    key = (
                        pixels.width,
                        pixels.height,
                        hashlib.sha256(pixels.tobytes()).digest(),
                    )
                    pixels.close()
                if key in seen:
                    continue
                seen.add(key)
            path = output_dir / f"image_p{i}_{j}{Path(image.name).suffix}"
            path.write_bytes(image.data)
            files.append(path)
    return files


def office_to_pdf(input_path: Path, output_dir: Path, timeout: int = 120) -> Path:
    """Convert Office document to PDF using LibreOffice with an isolated profile."""
    libreoffice_cmd, _ = resolve_libreoffice_cmd()
    if libreoffice_cmd is None:
        raise RuntimeError(
            "LibreOffice not found in the bundled vendor/ directory or system "
            "PATH. Please install LibreOffice or stage bundled vendor payloads."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="manipdf_lo_profile_") as tmp_profile:
        user_install_uri = Path(tmp_profile).resolve().as_uri()
        cmd = [
            str(libreoffice_cmd),
            f"-env:UserInstallation={user_install_uri}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(input_path),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)
            pdf_name = input_path.stem + ".pdf"
            return output_dir / pdf_name
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(
                f"Office conversion timed out after {timeout} seconds."
            ) from e
        except subprocess.CalledProcessError as e:
            stderr_raw = e.stderr
            if isinstance(stderr_raw, bytes):
                stderr_msg = stderr_raw.decode(errors="replace").strip()
            else:
                stderr_msg = str(stderr_raw or "").strip()
            raise RuntimeError(f"Office conversion failed: {stderr_msg}") from e
        except FileNotFoundError as e:
            raise RuntimeError(
                "LibreOffice not found. Please install it or stage bundled "
                "vendor payloads."
            ) from e
