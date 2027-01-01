# ManiPDF Advanced Dependencies: Installation & Integration Guide

To enable **OCR Recognition** and **Office-to-PDF Conversion**, ManiPDF requires two external system engines. Following our **100% local** architecture, these engines run entirely on your machine without cloud dependencies.

---

## 1. Tesseract OCR
Used for making scanned PDFs searchable by analyzing images and extracting text.

### Installation

#### macOS
```bash
brew install tesseract
brew install tesseract-lang # Optional: for multi-language support
```

#### Windows
1. Download the installer from the [UB Mannheim Tesseract Wiki](https://github.com/UB-Mannheim/tesseract/wiki).
2. Install to the default path (e.g., `C:\Program Files\Tesseract-OCR`).
3. **Critical**: Add this path to your System **PATH** environment variable.
4. Verify in a new terminal: `tesseract --version`

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install tesseract-ocr
# Install specific languages
sudo apt install tesseract-ocr-eng tesseract-ocr-deu
```

### Integration Details
ManiPDF resolves the bundled Tesseract executable first, then system locations. Add the executable directory to PATH for a custom installation. TESSDATA_PREFIX points to the directory containing language files.
```bash
export TESSDATA_PREFIX=/path/to/tessdata
```

---

## 2. LibreOffice
Used for high-fidelity conversion of `.docx`, `.xlsx`, and `.pptx` files to PDF.

### Installation

#### macOS
```bash
brew install --cask libreoffice
```
**Path Setup**: LibreOffice on macOS is installed as an App. To use it in the CLI/GUI, add the binary to your path:
```bash
export PATH="/Applications/LibreOffice.app/Contents/MacOS:$PATH"
```

#### Windows
1. Download from [libreoffice.org](https://www.libreoffice.org/download/download/).
2. Add the `program` folder (e.g., `C:\Program Files\LibreOffice\program`) to your System **PATH**.
3. Verify in CMD: `soffice --version`

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install libreoffice-writer libreoffice-calc libreoffice-impress
```

### Integration Details
ManiPDF integrates LibreOffice via a **headless subprocess**. When you trigger an Office conversion, ManiPDF executes:
```bash
soffice --headless --convert-to pdf --outdir [output_dir] [input_file]
```
The [runtime resolver](../../src/manipdf/core/runtime.py) checks bundled Office paths, then system commands including soffice and libreoffice. Conversion uses an isolated Office profile. Check fonts and page breaks in the result.

## Verify setup

Restart ManiPDF and try OCR with a scanned PDF and the selected language pack. Check that you can search for a visible word. For Office conversion, use a trusted local document and an existing output directory.

```powershell
uv run manipdf to-pdf example.docx -o output/example.pdf
```
