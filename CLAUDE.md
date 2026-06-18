# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the App

```bash
# Install dependencies (one-time setup)
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt

# Run the Streamlit app
streamlit run app.py
```

The app opens at `http://localhost:8501`. There is no build step.

**Smoke test for the PDF.js viewer server:**
```bash
python _smoke_viewer.py
```

No other tests exist — there is no pytest setup.

## External Dependencies

Three external binaries are required or optional:
- **OCR tool** — Tesseract-OCR binary; Windows default path: `C:\Program Files\Tesseract-OCR\tesseract.exe`
- **Webpage → PDF tool** — wkhtmltopdf; Windows default path: `C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe`
- **PDF → Images / Compare / OCR / Edit tools** — Poppler (for `pdf2image` rendering). Set `POPPLER_PATH` env var to the Poppler `bin/` directory, or add it to system PATH.

If a binary is missing, the tool shows a Streamlit error message rather than crashing.

## Runtime Font Download

The typed-signature feature (Sign PDF) uses the **DancingScript** font from Google Fonts. `_get_font_path()` in `app.py` downloads it on first use via `urllib.request` and caches it at `~/.cache/pdf_tools_fonts/DancingScript.ttf`. There is no `fonts/` directory in the repo. Falls back to `ImageFont.load_default()` if the download fails.

## Architecture

The app is a local, browser-based PDF processing suite built on Streamlit. No files leave the machine.

### Core Flow

`app.py` owns the entire UI layer:
1. Sidebar renders a category-filtered tool selector
2. User selects a tool → the matching UI block is rendered
3. User uploads a PDF → processed via the corresponding `tools/*.py` function
4. Output is served as a Streamlit download button

Each tool is a single Python function in its own `tools/*.py` module. All tool functions are re-exported from `tools/__init__.py` for a flat import in `app.py`.

### Key Libraries

| Library | Role |
|---|---|
| `pypdf` | Structural operations: merge, split, rotate, encrypt; page merging for overlays |
| `pikepdf` | Compression, linearization, content stream injection (redaction, rect fill) |
| `pdfplumber` | Text extraction with positions, image listing |
| `pdf2image` | Page rendering to PIL images (requires Poppler binary) |
| `reportlab` | Building PDF overlays: text, images, watermarks |
| `pdf2docx` | PDF → Word conversion |
| `streamlit-drawable-canvas` | Signature drawing widget |

### Important Implementation Details

**Temporary files:** All tool functions take and return file system paths. `tempfile` is used for intermediate files; callers are responsible for cleanup.

**Page numbering:** Tool function signatures use 1-based page numbers (matching user-facing UI); internally most switch to 0-based indexing.

**Coordinate system:** PDF points (1/72 inch), origin at top-left for tool function parameters. Internally, reportlab overlays use bottom-left origin, so `rl_y = page_height - fitz_y` conversions appear throughout the overlay-building code. The signature canvas uses screen pixels and converts to PDF coordinates before calling `sign_pdf()`.

**Widget reset pattern:** `app.py` uses Streamlit session-state generation counters to force widget resets between tool selections via `_reset_tool()`. When adding new widgets, key them with the generation counter (e.g., `key=f"my_widget_{st.session_state.tool_gen}"`) so they reset correctly.

**Canvas patch:** `_patch_canvas_image_to_url()` in `app.py` monkey-patches the drawable canvas component for Streamlit compatibility — do not remove it.

**PDF.js viewer:** The "Edit PDF" tool embeds a PDF.js viewer via an iframe served by `tools/viewer_server.py`, which starts an ephemeral `http.server.HTTPServer` on a random localhost port. Assets live in `vendor/pdfjs/` (gitignored).

### Adding a New Tool

1. Create `tools/my_tool.py` with a single function that takes/returns file paths
2. Export it from `tools/__init__.py`
3. Add a sidebar entry in `app.py` (pick a category: Core Operations, Page Operations, Annotations, Conversion & Advanced)
4. Add the UI block in `app.py` following the existing `if selected_tool == "My Tool":` pattern
