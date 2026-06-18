# PDF Tools App

A local Python + Streamlit app for comprehensive PDF processing. No file uploads to external servers — everything runs on your machine. Access all tools via a sidebar menu organized into four categories.

## Features

### Core Operations

| Tool | Description |
|---|---|
| Merge PDFs | Combine multiple PDFs in any order into a single file |
| Split PDF | Split every page or custom ranges into separate files |
| Compress PDF | Reduce file size with configurable compression levels |
| Rotate Pages | Rotate all or specific pages (90°/180°/270°) |
| Protect PDF | Password-protect a PDF with user and/or owner passwords |
| Unlock PDF | Remove password protection from a PDF |

### Page Operations

| Tool | Description |
|---|---|
| PDF to Images | Render PDF pages to PNG or JPEG images at configurable DPI |
| Images to PDF | Convert multiple images (PNG, JPEG, BMP, TIFF, GIF) into a single PDF |
| Remove Pages | Delete specific pages or ranges from a PDF |
| Extract Pages | Extract specific pages or ranges into a new PDF |
| Rearrange Pages | Reorder pages in any custom sequence |
| PDF Overlay | Overlay one PDF on top of another |

### Annotations

| Tool | Description |
|---|---|
| Edit PDF | Add text annotations at specific coordinates with custom color |
| Sign PDF | Place a signature image on a specific page and location |
| Add Watermark | Stamp centered diagonal text on all pages with configurable opacity |
| Add Page Numbers | Add page numbers at 4 position options (top/bottom, left/center/right) |
| Redact PDF | Permanently blackout sensitive areas with redaction boxes |

### Conversion & Advanced

| Tool | Description |
|---|---|
| PDF Converter | Convert PDF to Word (.docx), plain text (.txt), or HTML (.html) |
| Extract PDF Images | Extract all embedded images from a PDF |
| Create PDF | Generate a PDF from plain text content with optional title |
| PDF OCR | Convert scanned PDFs into searchable, text-extractable PDFs |
| Compare PDFs | View two PDFs side-by-side with a page slider for visual comparison |
| Web Optimize | Linearize PDFs for faster web viewing and streaming |
| Webpage to PDF | Convert a webpage URL directly to PDF |

## Setup

### Basic Installation

```bash
# 1. Clone / navigate to the project folder
cd pdf_tools_app

# 2. Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate      # macOS/Linux
venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
streamlit run app.py
```

The app opens at **http://localhost:8501** in your browser.

### Fonts

The typed-signature feature uses the **DancingScript** font from Google Fonts. It is downloaded automatically on first use and cached at `~/.cache/pdf_tools_fonts/DancingScript.ttf` — no manual setup required. If the download fails (offline, firewall), the app falls back to a built-in monospace font.

### External Dependencies

Several tools require external binaries installed on your system:

- **PDF OCR** — Requires [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) (OCR engine). After install, ensure `tesseract` is in your PATH.
- **Webpage to PDF** — Requires [wkhtmltopdf](https://wkhtmltopdf.org/) (headless browser). On Windows, the app auto-detects the installation at `C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe` or looks in PATH.
- **PDF → Images, Compare PDFs, OCR, Edit PDF** — Require [Poppler](https://poppler.freedesktop.org/) for page rendering (used by `pdf2image`).
  - **Windows:** Download from [oschwartz10612/poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases), extract, and either add the `bin/` folder to PATH or set the `POPPLER_PATH` environment variable to the `bin/` folder.
  - **macOS:** `brew install poppler`
  - **Linux:** `apt install poppler-utils`

## Project Structure

```
pdf_tools_app/
├── app.py                    # Streamlit UI with sidebar menu and tool execution
├── requirements.txt          # Python dependencies
├── tools/
│   ├── __init__.py
│   ├── annotate.py          # add_watermark_text()
│   ├── compare.py           # compare_pdfs_as_images()
│   ├── compress.py          # compress_pdf()
│   ├── convert.py           # pdf_to_docx(), pdf_to_txt(), pdf_to_html()
│   ├── create_pdf.py        # create_pdf()
│   ├── encrypt.py           # encrypt_pdf(), decrypt_pdf()
│   ├── extract_images.py    # extract_pdf_images()
│   ├── extract_pages.py     # extract_pdf_pages()
│   ├── images_to_pdf.py     # images_to_pdf()
│   ├── merge.py             # merge_pdfs()
│   ├── ocr.py               # ocr_pdf()
│   ├── overlay.py           # overlay_pdf()
│   ├── page_numbers.py      # add_page_numbers()
│   ├── pdf_to_images.py     # pdf_to_images()
│   ├── rearrange.py         # rearrange_pdf_pages()
│   ├── redact.py            # redact_pdf()
│   ├── remove_pages.py      # remove_pdf_pages()
│   ├── rotate.py            # rotate_pdf()
│   ├── sign.py              # sign_pdf()
│   ├── split.py             # split_pdf()
│   ├── watermark.py         # add_watermark()
│   ├── web_optimize.py      # web_optimize_pdf()
│   └── webpage_to_pdf.py    # webpage_to_pdf()
└── README.md
```

## Technology Stack

All Python dependencies use permissive open-source licenses (MIT, BSD, Apache 2.0, MPL-2.0).

- **Streamlit** — Web UI framework (Apache 2.0)
- **PyPDF** — PDF reading/writing, merge, split, rotate, encrypt/decrypt (BSD-3-Clause)
- **pikepdf** — PDF compression, linearization, content stream manipulation (MPL-2.0)
- **pdfplumber** — Text and image extraction from PDFs (MIT)
- **pdf2image** — PDF page rendering to images via Poppler (MIT)
- **ReportLab** — PDF overlay creation, watermarks, annotations (BSD-3-Clause)
- **Pillow** — Image handling, images-to-PDF conversion (MIT)
- **pdf2docx** — PDF-to-Word conversion (MIT)
- **Tesseract** (external binary, optional) — OCR engine for scanned PDFs (Apache 2.0)
- **Poppler** (external binary, required for rendering tools) — PDF rendering engine (GPL-2.0)
- **pdfkit** (optional) — Webpage-to-PDF conversion via wkhtmltopdf (MIT)

## License

This project is licensed under the [MIT License](LICENSE) — © 2026 Ather Husain.

All dependencies are installed via `pip` and are not bundled in this repository, so no per-package copyright attribution is required. The `vendor/pdfjs/` directory (gitignored) contains PDF.js, which is [Apache 2.0](https://github.com/mozilla/pdf.js/blob/master/LICENSE) — its license file must be kept intact if that directory is ever committed.
