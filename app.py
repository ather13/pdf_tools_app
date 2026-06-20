import streamlit as st
import streamlit.components.v1 as components
import tempfile
import os
import io
import zipfile
import hashlib
import pathlib
from urllib.parse import quote
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from pypdf import PdfReader as _PdfReader
import streamlit.elements.image as _st_img_mod
if not hasattr(_st_img_mod, "image_to_url"):
    from streamlit.elements.lib.image_utils import image_to_url as _itu
    _st_img_mod.image_to_url = _itu

# streamlit_drawable_canvas calls image_to_url(image, int_width, ...) but newer
# Streamlit expects image_to_url(image, LayoutConfig, ...).  Wrap to fix it.
def _patch_canvas_image_to_url():
    from streamlit.elements.lib.layout_utils import LayoutConfig
    _orig = _st_img_mod.image_to_url
    def _wrapped(image, layout_config, *args, **kwargs):
        if isinstance(layout_config, int):
            layout_config = LayoutConfig(width=layout_config)
        return _orig(image, layout_config, *args, **kwargs)
    _st_img_mod.image_to_url = _wrapped

_patch_canvas_image_to_url()
from streamlit_drawable_canvas import st_canvas
from tools.edit import render_page_png
from tools import (
    merge_pdfs, split_pdf, rotate_pdf, encrypt_pdf, decrypt_pdf,
    pdf_to_images, images_to_pdf, compress_pdf,
    remove_pdf_pages, extract_pdf_pages, rearrange_pdf_pages, overlay_pdf,
    annotate_pdf, sign_pdf, add_watermark, add_page_numbers,
    extract_pdf_images, web_optimize_pdf, compare_pdfs_as_images, redact_pdf,
    create_pdf, pdf_to_docx, pdf_to_txt, pdf_to_html,
    ocr_pdf, webpage_to_pdf,
)
from tools.viewer_server import start_viewer_server

st.set_page_config(
    page_title="PDF Tools",
    page_icon="📄",
    layout="centered",
)

st.markdown("""
<style>
    .tool-header { font-size: 1.1rem; font-weight: 600; margin-bottom: 0.2rem; }
    .tool-desc   { font-size: 0.85rem; color: #888; margin-bottom: 1rem; }
    .stAlert     { border-radius: 8px; }
    .reset-spacer { padding-top: 1.55rem; }
</style>
""", unsafe_allow_html=True)

st.title("📄 PDF Tools")
st.caption("Merge · Split · Rotate · Encrypt · Convert · Compress — all processed locally, never uploaded anywhere.")

TOOLS = [
    "Merge PDFs", "Split PDF", "Compress PDF", "Rotate Pages",
    "Protect PDF", "Unlock PDF", "PDF → Images", "Images → PDF",
    "─ Page Operations ─",
    "Remove Pages", "Extract Pages", "Rearrange Pages",
    "─ Annotations ─",
    "Edit PDF", "Sign PDF", "Add Watermark", "Add Page Numbers",
    "PDF Overlay", "Redact PDF",
    "─ Conversion ─",
    "PDF Converter", "Extract PDF Images", "Create PDF",
    "─ Advanced ─",
    "PDF OCR", "Compare PDFs", "Web Optimize", "Webpage → PDF",
]

with st.sidebar:
    # Live JS filter: hides/shows radio rows as the user types (no Enter needed).
    st.iframe(
        """
        <input id="toolFilter" placeholder="🔍 Filter tools" autocomplete="off"
               style="width:100%;box-sizing:border-box;padding:8px 10px;border:1px solid #ccc;
                      border-radius:8px;font-size:0.9rem;" />
        <script>
        const doc = window.parent.document;
        const box = document.getElementById('toolFilter');

        function applyFilter() {
            const q = box.value.trim().toLowerCase();
            localStorage.setItem('toolFilter', box.value);
            const labels = doc.querySelectorAll('section[data-testid="stSidebar"] div[data-testid="stRadio"] label');
            labels.forEach(l => {
                const txt = l.innerText.trim();
                const isSep = txt.startsWith('\\u2500');           // "─" category separator
                const match = txt.toLowerCase().includes(q);
                // While filtering, hide separators; show only matching tools.
                l.style.display = (q === '' ? '' : (!isSep && match) ? '' : 'none');
            });
        }

        box.value = localStorage.getItem('toolFilter') || '';
        box.addEventListener('input', applyFilter);
        // Re-apply after Streamlit re-renders the radio (selection causes a rerun).
        const obs = new MutationObserver(applyFilter);
        obs.observe(doc.body, {childList: true, subtree: true});
        setTimeout(applyFilter, 100);
        </script>
        """,
        height=46,
    )

    tool = st.sidebar.radio("Select a tool", TOOLS, index=0, label_visibility="collapsed")

# Skip separator lines
if tool.startswith("─"):
    st.info("Select a tool from the sidebar.")
    st.stop()

# ─── Helpers ──────────────────────────────────────────────────────────────────

def save_upload(uploaded_file, suffix=".pdf") -> str:
    """Save an UploadedFile to a temp file and return its path."""
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(uploaded_file.read())
    tmp.flush()
    return tmp.name


def download_button(path: str, label: str = "Download PDF", file_name: str = "output.pdf"):
    with open(path, "rb") as f:
        st.download_button(label=label, data=f, file_name=file_name, mime="application/pdf")


# ─── Reset helpers ────────────────────────────────────────────────────────────

def _tool_gen(slug: str) -> int:
    """Return the current generation counter for a tool (used to key widgets for reset)."""
    k = f"_gen_{slug}"
    if k not in st.session_state:
        st.session_state[k] = 0
    return st.session_state[k]


def _reset_tool(slug: str):
    """Increment the generation counter (forces all keyed widgets to reset) and rerun."""
    st.session_state[f"_gen_{slug}"] = st.session_state.get(f"_gen_{slug}", 0) + 1
    if slug == "sign":
        for k in list(st.session_state.keys()):
            if any(k.startswith(p) for p in ("sig_", "ini_", "_sig_", "_ini_", "_sign_src_")):
                del st.session_state[k]
    elif slug == "redact":
        st.session_state.redactions = []
    st.rerun()


# ─── Sign PDF helpers ─────────────────────────────────────────────────────────

_FONT_URL = "https://github.com/google/fonts/raw/main/ofl/dancingscript/DancingScript%5Bwght%5D.ttf"
_FONT_CACHE = pathlib.Path.home() / ".cache" / "pdf_tools_fonts" / "DancingScript.ttf"


def _get_font_path() -> str | None:
    if _FONT_CACHE.exists():
        return str(_FONT_CACHE)
    try:
        import urllib.request
        _FONT_CACHE.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(_FONT_URL, _FONT_CACHE)
        return str(_FONT_CACHE)
    except Exception:
        return None


def _render_typed_sig(text: str, color_hex: str, font_size: int) -> str:
    font_path = _get_font_path()
    try:
        font = ImageFont.truetype(font_path, size=font_size) if font_path else None
        if font is None:
            raise ValueError
    except Exception:
        font = ImageFont.load_default()
    dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0] + 20
    h = bbox[3] - bbox[1] + 20
    img = Image.new("RGBA", (max(w, 1), max(h, 1)), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    r = int(color_hex[1:3], 16)
    g = int(color_hex[3:5], 16)
    b = int(color_hex[5:7], 16)
    draw.text((10 - bbox[0], 10 - bbox[1]), text, font=font, fill=(r, g, b, 255))
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    img.save(tmp.name, "PNG")
    return tmp.name


def _save_canvas_sig(image_data) -> str:
    img = Image.fromarray(image_data.astype("uint8"), "RGBA")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    img.save(tmp.name, "PNG")
    return tmp.name


def _sig_input_section(prefix: str, placeholder: str):
    """Render Upload/Type/Draw controls for one signature panel.

    Returns (ready: bool, method: str, state: dict).
    """
    method = st.radio(
        "Method",
        ["Upload", "Type", "Draw"],
        horizontal=True,
        label_visibility="collapsed",
        key=f"{prefix}_method",
    )
    ready = False
    state = {"method": method}

    if method == "Upload":
        uploaded = st.file_uploader(
            "Upload image", type=["png", "jpg", "jpeg"], key=f"{prefix}_upload"
        )
        state["upload"] = uploaded
        ready = uploaded is not None

    elif method == "Type":
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            text = st.text_input("Type text", placeholder=placeholder, key=f"{prefix}_text")
        with col2:
            color = st.color_picker("Color", "#000080", key=f"{prefix}_color")
        with col3:
            size = st.slider("Size", min_value=20, max_value=100, value=60, key=f"{prefix}_size")
        state.update({"typed_text": text, "ink_color": color, "font_size": size})
        if text.strip():
            ready = True
            preview_path = _render_typed_sig(text.strip(), color, size)
            st.image(preview_path, caption="Preview", use_container_width=True)

    elif method == "Draw":
        col1, col2 = st.columns(2)
        with col1:
            stroke_width = st.slider("Stroke", min_value=1, max_value=10, value=3, key=f"{prefix}_stroke")
        with col2:
            pen_color = st.color_picker("Pen", "#000000", key=f"{prefix}_pen")
        canvas_key_name = f"{prefix}_canvas_key"
        if canvas_key_name not in st.session_state:
            st.session_state[canvas_key_name] = 0
        canvas_result = st_canvas(
            fill_color="rgba(255,255,255,0)",
            stroke_width=stroke_width,
            stroke_color=pen_color,
            background_color="rgba(0,0,0,0)",
            height=130,
            width=320,
            drawing_mode="freedraw",
            display_toolbar=False,
            key=f"{prefix}_canvas_{st.session_state[canvas_key_name]}_{pen_color}",
        )
        if st.button("Clear", key=f"{prefix}_clear"):
            st.session_state[canvas_key_name] += 1
            st.rerun()
        state.update({"canvas_result": canvas_result, "pen_color": pen_color, "stroke_width": stroke_width})
        if (
            canvas_result is not None
            and canvas_result.image_data is not None
            and canvas_result.image_data[..., :3].sum() < canvas_result.image_data[..., :3].size * 255 * 0.999
        ):
            ready = True

    return ready, method, state


def _get_page_dims(pdf_path: str, page_index: int):
    reader = _PdfReader(pdf_path)
    mb = reader.pages[page_index].mediabox
    return float(mb.width), float(mb.height)


def _render_page_preview(pdf_path: str, page_num_1based: int, max_width: int = 320, dpi: int = 100):
    """Render a PDF page to a PIL Image scaled to max_width for the click-to-place canvas."""
    img_bytes, w, h, zoom = render_page_png(pdf_path, page_num_1based - 1, dpi=dpi)
    img = Image.open(io.BytesIO(img_bytes))
    scale = min(1.0, max_width / w)
    dw, dh = int(w * scale), int(h * scale)
    display_zoom = zoom * scale
    if scale < 1.0:
        img = img.resize((dw, dh), Image.LANCZOS)
    return img, dw, dh, display_zoom


# ─── Merge ────────────────────────────────────────────────────────────────────

if tool == "Merge PDFs":
    _gen = _tool_gen("merge")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Merge PDFs</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Combine multiple PDF files into a single document.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_merge", help="Clear all inputs"):
            _reset_tool("merge")

    uploads = st.file_uploader("Upload PDFs (select multiple)", type="pdf", accept_multiple_files=True, key=f"fu_merge_{_gen}")

    if uploads:
        st.caption(f"{len(uploads)} file(s) selected — they will be merged in the order listed above.")

    if st.button("Merge", disabled=not uploads or len(uploads) < 2):
        with st.spinner("Merging…"):
            try:
                input_paths = [save_upload(u) for u in uploads]
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                merge_pdfs(input_paths, out.name)
                st.success("Done!")
                download_button(out.name, "⬇ Download merged PDF", "merged.pdf")
            except Exception as e:
                st.error(f"Error: {e}")
    elif uploads and len(uploads) < 2:
        st.info("Please upload at least 2 PDF files to merge.")


# ─── Split ────────────────────────────────────────────────────────────────────

elif tool == "Split PDF":
    _gen = _tool_gen("split")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Split PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Extract individual pages or custom page ranges from a PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_split", help="Clear all inputs"):
            _reset_tool("split")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_split_{_gen}")
    mode = st.radio("Split mode", ["Every page into its own file", "Custom page ranges"], horizontal=True)

    ranges_input = ""
    if mode == "Custom page ranges":
        ranges_input = st.text_input(
            "Page ranges (e.g. 1-3, 5, 7-9)",
            placeholder="1-3, 5, 7-9",
        )

    if st.button("Split", disabled=not upload):
        with st.spinner("Splitting…"):
            try:
                src = save_upload(upload)
                out_dir = tempfile.mkdtemp()

                if mode == "Every page into its own file":
                    paths = split_pdf(src, out_dir)
                else:
                    # Parse ranges like "1-3, 5, 7-9"
                    parsed = []
                    for part in ranges_input.replace(" ", "").split(","):
                        if "-" in part:
                            a, b = part.split("-", 1)
                            parsed.append((int(a), int(b)))
                        elif part:
                            parsed.append((int(part), int(part)))
                    if not parsed:
                        st.error("Please enter valid page ranges.")
                        st.stop()
                    paths = split_pdf(src, out_dir, page_ranges=parsed)

                # Zip results
                zip_path = tempfile.NamedTemporaryFile(delete=False, suffix=".zip").name
                with zipfile.ZipFile(zip_path, "w") as zf:
                    for p in paths:
                        zf.write(p, os.path.basename(p))

                st.success(f"Done — {len(paths)} file(s) created.")
                with open(zip_path, "rb") as f:
                    st.download_button("⬇ Download split PDFs (.zip)", data=f, file_name="split_pages.zip", mime="application/zip")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Rotate ───────────────────────────────────────────────────────────────────

elif tool == "Rotate Pages":
    _gen = _tool_gen("rotate")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Rotate Pages</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Rotate all or specific pages in a PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_rotate", help="Clear all inputs"):
            _reset_tool("rotate")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_rotate_{_gen}")
    degrees = st.select_slider("Rotation angle", options=[90, 180, 270], value=90)
    page_input = st.text_input(
        "Pages to rotate (leave blank for all pages)",
        placeholder="e.g. 1, 3, 5-7",
    )

    if st.button("Rotate", disabled=not upload):
        with st.spinner("Rotating…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                pages = None
                if page_input.strip():
                    pages = []
                    for part in page_input.replace(" ", "").split(","):
                        if "-" in part:
                            a, b = part.split("-", 1)
                            pages.extend(range(int(a), int(b) + 1))
                        elif part:
                            pages.append(int(part))

                rotate_pdf(src, out.name, degrees=degrees, pages=pages)
                st.success("Done!")
                download_button(out.name, "⬇ Download rotated PDF", "rotated.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Protect PDF ──────────────────────────────────────────────────────────────

elif tool == "Protect PDF":
    _gen = _tool_gen("protect")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Protect PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Password-protect a PDF file.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_protect", help="Clear all inputs"):
            _reset_tool("protect")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_protect_{_gen}")
    user_pw = st.text_input("Password (required to open the PDF)", type="password")
    owner_pw = st.text_input("Owner password (optional — for full permissions)", type="password")

    if st.button("Encrypt", disabled=not upload or not user_pw):
        with st.spinner("Encrypting…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                encrypt_pdf(src, out.name, user_pw, owner_pw or None)
                st.success("Done! Keep your password safe — it cannot be recovered.")
                download_button(out.name, "⬇ Download encrypted PDF", "encrypted.pdf")
            except Exception as e:
                st.error(f"Error: {e}")


# ─── Unlock PDF ───────────────────────────────────────────────────────────────

elif tool == "Unlock PDF":
    _gen = _tool_gen("unlock")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Unlock PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Remove password protection from a PDF you own.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_unlock", help="Clear all inputs"):
            _reset_tool("unlock")

    upload = st.file_uploader("Upload an encrypted PDF", type="pdf", key=f"fu_unlock_{_gen}")
    password = st.text_input("PDF password", type="password")

    if st.button("Decrypt", disabled=not upload or not password):
        with st.spinner("Decrypting…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                decrypt_pdf(src, out.name, password)
                st.success("Done!")
                download_button(out.name, "⬇ Download decrypted PDF", "decrypted.pdf")
            except Exception as e:
                st.error(f"Error: {e}")


# ─── PDF → Images ────────────────────────────────────────────────────────────

elif tool == "PDF → Images":
    _gen = _tool_gen("pdf2img")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">PDF → Images</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Convert each page of a PDF to a PNG or JPEG image. Downloaded as a ZIP.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_pdf2img", help="Clear all inputs"):
            _reset_tool("pdf2img")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_pdf2img_{_gen}")

    col1, col2 = st.columns(2)
    with col1:
        fmt = st.selectbox("Image format", ["PNG", "JPEG"])
    with col2:
        dpi = st.select_slider("Resolution (DPI)", options=[72, 96, 150, 200, 300], value=150)

    st.caption("Higher DPI = sharper images but larger file sizes. 150 DPI is suitable for screen viewing; 300 DPI for print quality.")

    if st.button("Convert", disabled=not upload):
        with st.spinner("Rendering pages…"):
            try:
                src = save_upload(upload)
                out_dir = tempfile.mkdtemp()
                paths = pdf_to_images(src, out_dir, fmt=fmt.lower(), dpi=dpi)

                zip_path = tempfile.NamedTemporaryFile(delete=False, suffix=".zip").name
                with zipfile.ZipFile(zip_path, "w") as zf:
                    for p in paths:
                        zf.write(p, os.path.basename(p))

                st.success(f"Done — {len(paths)} image(s) created.")
                with open(zip_path, "rb") as f:
                    st.download_button(
                        "⬇ Download images (.zip)",
                        data=f,
                        file_name="pdf_pages.zip",
                        mime="application/zip",
                    )
            except Exception as e:
                st.error(f"Error: {e}")


# ─── Images → PDF ────────────────────────────────────────────────────────────

elif tool == "Images → PDF":
    _gen = _tool_gen("img2pdf")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Images → PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Combine multiple images (PNG, JPEG, etc.) into a single PDF. Images are added in the order they are listed.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_img2pdf", help="Clear all inputs"):
            _reset_tool("img2pdf")

    uploads = st.file_uploader(
        "Upload images (select multiple)",
        type=["png", "jpg", "jpeg", "bmp", "tiff", "gif"],
        accept_multiple_files=True,
        key=f"fu_img2pdf_{_gen}",
    )

    if uploads:
        st.caption(f"{len(uploads)} image(s) selected — each becomes one page.")

    if st.button("Create PDF", disabled=not uploads):
        with st.spinner("Building PDF…"):
            try:
                image_paths = [save_upload(u, suffix=os.path.splitext(u.name)[1]) for u in uploads]
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                images_to_pdf(image_paths, out.name)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "images.pdf")
            except Exception as e:
                st.error(f"Error: {e}")


# ─── Compress PDF ─────────────────────────────────────────────────────────────

elif tool == "Compress PDF":
    _gen = _tool_gen("compress")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Compress PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Reduce PDF file size with stream cleanup, plus image downsampling and re-encoding for scanned / image-based PDFs.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_compress", help="Clear all inputs"):
            _reset_tool("compress")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_compress_{_gen}")

    _level_labels = {
        "Balanced — recommended": "balanced",
        "Maximum — smallest file": "maximum",
        "Lossless — no quality loss": "lossless",
    }
    level_label = st.radio(
        "Compression level",
        list(_level_labels.keys()),
        help="Balanced / Maximum recompress embedded images (lossy) — best for scans. "
             "Lossless only optimizes streams and never alters image quality.",
    )
    level = _level_labels[level_label]

    if st.button("Compress", disabled=not upload):
        with st.spinner("Compressing…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                original_bytes, compressed_bytes = compress_pdf(src, out.name, level=level)

                reduction_pct = (1 - compressed_bytes / original_bytes) * 100 if original_bytes > 0 else 0

                def _fmt_size(n: int) -> str:
                    if n < 1024:
                        return f"{n} B"
                    elif n < 1024 * 1024:
                        return f"{n / 1024:.1f} KB"
                    else:
                        return f"{n / (1024 * 1024):.2f} MB"

                col1, col2, col3 = st.columns(3)
                col1.metric("Original size", _fmt_size(original_bytes))
                col2.metric("Compressed size", _fmt_size(compressed_bytes),
                            delta=f"-{_fmt_size(original_bytes - compressed_bytes)}",
                            delta_color="inverse")
                col3.metric("Size reduction", f"{reduction_pct:.1f}%")

                if reduction_pct < 1:
                    if level != "maximum":
                        st.info("Minimal size reduction at this level. Try a stronger level "
                                "(Balanced or Maximum) — most savings on scans come from image recompression.")
                    else:
                        st.info("This PDF is already well-compressed. Minimal size reduction was possible.")

                download_button(out.name, "⬇ Download compressed PDF", "compressed.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Remove Pages ─────────────────────────────────────────────────────────────

elif tool == "Remove Pages":
    _gen = _tool_gen("remove")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Remove Pages</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Delete specified pages from a PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_remove", help="Clear all inputs"):
            _reset_tool("remove")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_remove_{_gen}")
    pages_input = st.text_input(
        "Pages to remove (e.g. 1, 3, 5-7)",
        placeholder="1, 3, 5-7",
    )

    if st.button("Remove", disabled=not upload or not pages_input.strip()):
        with st.spinner("Removing pages…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                pages = []
                for part in pages_input.replace(" ", "").split(","):
                    if "-" in part:
                        a, b = part.split("-", 1)
                        pages.extend(range(int(a), int(b) + 1))
                    elif part:
                        pages.append(int(part))

                remove_pdf_pages(src, out.name, pages)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "removed_pages.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Extract Pages ────────────────────────────────────────────────────────────

elif tool == "Extract Pages":
    _gen = _tool_gen("extract")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Extract Pages</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Extract specific pages from a PDF into a new file.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_extract", help="Clear all inputs"):
            _reset_tool("extract")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_extract_{_gen}")
    pages_input = st.text_input(
        "Pages to keep (e.g. 1, 3, 5-7)",
        placeholder="1, 3, 5-7",
    )

    if st.button("Extract", disabled=not upload or not pages_input.strip()):
        with st.spinner("Extracting pages…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                pages = []
                for part in pages_input.replace(" ", "").split(","):
                    if "-" in part:
                        a, b = part.split("-", 1)
                        pages.extend(range(int(a), int(b) + 1))
                    elif part:
                        pages.append(int(part))

                extract_pdf_pages(src, out.name, pages)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "extracted_pages.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Rearrange Pages ──────────────────────────────────────────────────────────

elif tool == "Rearrange Pages":
    _gen = _tool_gen("rearrange")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Rearrange Pages</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Reorder pages in a PDF by specifying a new page order.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_rearrange", help="Clear all inputs"):
            _reset_tool("rearrange")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_rearrange_{_gen}")
    order_input = st.text_input(
        "New page order (e.g. 3,1,2 to move page 3 to front)",
        placeholder="3,1,2",
    )

    if st.button("Rearrange", disabled=not upload or not order_input.strip()):
        with st.spinner("Rearranging pages…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                pages = [int(p.strip()) for p in order_input.split(",") if p.strip()]
                rearrange_pdf_pages(src, out.name, pages)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "rearranged.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Edit PDF ──────────────────────────────────────────────────────────────────

elif tool == "Edit PDF":
    _gen = _tool_gen("edit")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Edit PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Edit your PDF live in the browser — add text, draw, then click <b>Save</b> (the download icon) to get the edited PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_edit", help="Clear all inputs"):
            _reset_tool("edit")

    PDFJS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "pdfjs")
    UPLOADS_DIR = os.path.join(PDFJS_ROOT, "uploads")

    if not os.path.isdir(PDFJS_ROOT):
        st.error(
            "PDF.js viewer assets are missing. Expected them at `vendor/pdfjs`. "
            "See README for the bundling step."
        )
    else:
        upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_edit_{_gen}")

        if upload:
            try:
                # Write the upload into the served directory under a content-hashed
                # name (dedupes reruns; the file never leaves this machine).
                os.makedirs(UPLOADS_DIR, exist_ok=True)
                data = upload.getvalue()
                name = hashlib.sha1(data).hexdigest()[:16] + ".pdf"
                dest = os.path.join(UPLOADS_DIR, name)
                if not os.path.exists(dest):
                    with open(dest, "wb") as f:
                        f.write(data)

                port = start_viewer_server(PDFJS_ROOT)
                file_url = quote(f"/uploads/{name}")
                viewer_url = f"http://localhost:{port}/web/viewer.html?file={file_url}"

                st.caption(
                    "Use the **Text** (T) and **Draw** tools in the toolbar to edit. "
                    "When finished, click the **Save / download** icon to export the edited PDF."
                )
                components.iframe(viewer_url, height=820, scrolling=True)
                st.markdown(
                    f'<a href="{viewer_url}" target="_blank">↗ Open the editor in a new tab</a> '
                    "(use this if the in-page Save button is blocked by your browser).",
                    unsafe_allow_html=True,
                )
            except Exception as e:
                st.error(f"Error: {e}")


# ─── Sign PDF ──────────────────────────────────────────────────────────────────

elif tool == "Sign PDF":
    _gen = _tool_gen("sign")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Sign PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Add a signature and/or initials to a PDF page. Configure each independently and mix input methods.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_sign", help="Clear all inputs"):
            _reset_tool("sign")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_sign_{_gen}")

    # Save upload early so the page preview is available before the Sign button is clicked
    src_preview = None
    if upload is not None:
        _sign_src_key = f"_sign_src_{upload.name}_{upload.size}"
        if _sign_src_key not in st.session_state:
            st.session_state[_sign_src_key] = save_upload(upload)
        src_preview = st.session_state[_sign_src_key]

    col_sig, col_ini = st.columns(2)

    with col_sig:
        st.markdown("### ✍ Signature")
        sig_enabled = st.checkbox("Include Signature", value=True, key="sig_enabled")
        sig_ready, sig_method, sig_state = _sig_input_section("sig", "Your Name")
        st.markdown("---")
        st.markdown("**Placement**")
        sig_page = st.number_input("Page", min_value=1, value=1, key="sig_page")
        if src_preview:
            with st.expander("📍 Draw box to place & size signature", expanded=True):
                try:
                    p_img, pw, ph, pzoom = _render_page_preview(src_preview, int(sig_page), max_width=320)
                    sig_cv = st_canvas(
                        background_image=p_img,
                        drawing_mode="rect",
                        fill_color="rgba(229, 57, 53, 0.15)",
                        stroke_color="#e53935",
                        stroke_width=2,
                        width=pw,
                        height=ph,
                        display_toolbar=False,
                        key=f"sig_place_canvas_p{int(sig_page)}_{st.session_state.get('_sig_cv_reset', 0)}",
                    )
                    if sig_cv.json_data and sig_cv.json_data.get("objects"):
                        last = sig_cv.json_data["objects"][-1]
                        st.session_state["sig_x"] = round(last["left"] / pzoom, 1)
                        st.session_state["sig_y"] = round(last["top"] / pzoom, 1)
                        st.session_state["sig_width"] = max(10.0, round(last["width"] * last.get("scaleX", 1) / pzoom, 1))
                        st.session_state["sig_height"] = max(10.0, round(last["height"] * last.get("scaleY", 1) / pzoom, 1))
                        st.caption(f"Box: X={st.session_state['sig_x']}, Y={st.session_state['sig_y']}, "
                                   f"W={st.session_state['sig_width']}, H={st.session_state['sig_height']} pts")
                    if st.button("Reset", key="sig_reset_canvas"):
                        st.session_state["_sig_cv_reset"] = st.session_state.get("_sig_cv_reset", 0) + 1
                        st.rerun()
                except Exception as e:
                    st.warning(f"PDF preview unavailable: {e}")
                    st_canvas(
                        drawing_mode="rect",
                        fill_color="rgba(229, 57, 53, 0.15)",
                        stroke_color="#e53935",
                        stroke_width=2,
                        width=320,
                        height=400,
                        display_toolbar=False,
                        key=f"sig_place_canvas_p{int(sig_page)}_{st.session_state.get('_sig_cv_reset', 0)}_fallback",
                    )
        else:
            st.info("Upload a PDF above to enable click-to-place.")
        sc1, sc2 = st.columns(2)
        with sc1:
            sig_x = st.number_input("X (pts from left)", value=50.0, key="sig_x")
            sig_y = st.number_input("Y (pts from top)", value=700.0, key="sig_y")
        with sc2:
            sig_width = st.number_input("Width (pts)", min_value=10.0, value=150.0, key="sig_width")
            sig_height = st.number_input("Height (pts)", min_value=10.0, value=60.0, key="sig_height")

    with col_ini:
        st.markdown("### 🔤 Initials")
        ini_enabled = st.checkbox("Include Initials", value=True, key="ini_enabled")
        ini_ready, ini_method, ini_state = _sig_input_section("ini", "A.H.")
        st.markdown("---")
        st.markdown("**Placement**")
        ini_page = st.number_input("Page", min_value=1, value=1, key="ini_page")
        if src_preview:
            with st.expander("📍 Draw box to place & size initials", expanded=True):
                try:
                    p_img, pw, ph, pzoom = _render_page_preview(src_preview, int(ini_page), max_width=320)
                    ini_cv = st_canvas(
                        background_image=p_img,
                        drawing_mode="rect",
                        fill_color="rgba(21, 101, 192, 0.15)",
                        stroke_color="#1565c0",
                        stroke_width=2,
                        width=pw,
                        height=ph,
                        display_toolbar=False,
                        key=f"ini_place_canvas_p{int(ini_page)}_{st.session_state.get('_ini_cv_reset', 0)}",
                    )
                    if ini_cv.json_data and ini_cv.json_data.get("objects"):
                        last = ini_cv.json_data["objects"][-1]
                        st.session_state["ini_x"] = round(last["left"] / pzoom, 1)
                        st.session_state["ini_y"] = round(last["top"] / pzoom, 1)
                        st.session_state["ini_width"] = max(10.0, round(last["width"] * last.get("scaleX", 1) / pzoom, 1))
                        st.session_state["ini_height"] = max(10.0, round(last["height"] * last.get("scaleY", 1) / pzoom, 1))
                        st.caption(f"Box: X={st.session_state['ini_x']}, Y={st.session_state['ini_y']}, "
                                   f"W={st.session_state['ini_width']}, H={st.session_state['ini_height']} pts")
                    if st.button("Reset", key="ini_reset_canvas"):
                        st.session_state["_ini_cv_reset"] = st.session_state.get("_ini_cv_reset", 0) + 1
                        st.rerun()
                except Exception as e:
                    st.warning(f"PDF preview unavailable: {e}")
                    st_canvas(
                        drawing_mode="rect",
                        fill_color="rgba(21, 101, 192, 0.15)",
                        stroke_color="#1565c0",
                        stroke_width=2,
                        width=320,
                        height=400,
                        display_toolbar=False,
                        key=f"ini_place_canvas_p{int(ini_page)}_{st.session_state.get('_ini_cv_reset', 0)}_fallback",
                    )
        else:
            st.info("Upload a PDF above to enable click-to-place.")
        ic1, ic2 = st.columns(2)
        with ic1:
            ini_x = st.number_input("X (pts from left)", value=450.0, key="ini_x")
            ini_y = st.number_input("Y (pts from top)", value=700.0, key="ini_y")
        with ic2:
            ini_width = st.number_input("Width (pts)", min_value=10.0, value=80.0, key="ini_width")
            ini_height = st.number_input("Height (pts)", min_value=10.0, value=40.0, key="ini_height")

    at_least_one = (sig_enabled and sig_ready) or (ini_enabled and ini_ready)
    if st.button("Sign PDF", disabled=not upload or not at_least_one):
        with st.spinner("Adding to PDF…"):
            try:
                src = src_preview  # already saved above
                current = src

                if sig_enabled and sig_ready:
                    if sig_method == "Upload":
                        sig_path = save_upload(sig_state["upload"], suffix=os.path.splitext(sig_state["upload"].name)[1])
                    elif sig_method == "Type":
                        sig_path = _render_typed_sig(sig_state["typed_text"].strip(), sig_state["ink_color"], sig_state["font_size"])
                    else:
                        sig_path = _save_canvas_sig(sig_state["canvas_result"].image_data)
                    tmp1 = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                    tmp1.close()
                    sign_pdf(current, tmp1.name, sig_path, sig_page, sig_x, sig_y, width=sig_width, height=sig_height)
                    current = tmp1.name

                if ini_enabled and ini_ready:
                    if ini_method == "Upload":
                        ini_path = save_upload(ini_state["upload"], suffix=os.path.splitext(ini_state["upload"].name)[1])
                    elif ini_method == "Type":
                        ini_path = _render_typed_sig(ini_state["typed_text"].strip(), ini_state["ink_color"], ini_state["font_size"])
                    else:
                        ini_path = _save_canvas_sig(ini_state["canvas_result"].image_data)
                    tmp2 = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                    tmp2.close()
                    sign_pdf(current, tmp2.name, ini_path, ini_page, ini_x, ini_y, width=ini_width, height=ini_height)
                    current = tmp2.name

                st.success("Done!")
                download_button(current, "⬇ Download PDF", "signed.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Add Watermark ────────────────────────────────────────────────────────────

elif tool == "Add Watermark":
    _gen = _tool_gen("watermark")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Add Watermark</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Add a diagonal text watermark to all pages.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_watermark", help="Clear all inputs"):
            _reset_tool("watermark")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_watermark_{_gen}")
    text = st.text_input("Watermark text", placeholder="DRAFT")

    if upload:
        col1, col2 = st.columns(2)
        with col1:
            opacity = st.slider("Opacity", min_value=0.0, max_value=1.0, value=0.3, step=0.05)
            font_size = st.slider("Font size", min_value=12, max_value=120, value=48)
        with col2:
            angle = st.slider("Rotation angle (degrees)", min_value=0, max_value=90, value=45)

    if st.button("Add watermark", disabled=not upload or not text.strip()):
        with st.spinner("Adding watermark…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                add_watermark(src, out.name, text, opacity, font_size, (0.5, 0.5, 0.5), angle)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "watermarked.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Add Page Numbers ──────────────────────────────────────────────────────────

elif tool == "Add Page Numbers":
    _gen = _tool_gen("pagenums")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Add Page Numbers</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Add page numbers to all pages of a PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_pagenums", help="Clear all inputs"):
            _reset_tool("pagenums")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_pagenums_{_gen}")

    if upload:
        col1, col2 = st.columns(2)
        with col1:
            position = st.selectbox(
                "Position",
                ["bottom-center", "bottom-right", "bottom-left", "top-center"],
            )
            start_num = st.number_input("Starting number", min_value=1, value=1)
        with col2:
            font_size = st.slider("Font size", min_value=6, max_value=24, value=10)

    if st.button("Add page numbers", disabled=not upload):
        with st.spinner("Adding page numbers…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                add_page_numbers(src, out.name, position, font_size, start_num)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "numbered.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── PDF Overlay ───────────────────────────────────────────────────────────────

elif tool == "PDF Overlay":
    _gen = _tool_gen("overlay")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">PDF Overlay</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Overlay one PDF on top of another PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_overlay", help="Clear all inputs"):
            _reset_tool("overlay")

    col1, col2 = st.columns(2)
    with col1:
        base_upload = st.file_uploader("Upload base PDF", type="pdf", key=f"fu_overlay_base_{_gen}")
    with col2:
        overlay_upload = st.file_uploader("Upload overlay PDF", type="pdf", key=f"fu_overlay_over_{_gen}")

    if st.button("Overlay", disabled=not base_upload or not overlay_upload):
        with st.spinner("Creating overlay…"):
            try:
                base_src = save_upload(base_upload)
                overlay_src = save_upload(overlay_upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                overlay_pdf(base_src, overlay_src, out.name)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "overlaid.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Redact PDF ───────────────────────────────────────────────────────────────

elif tool == "Redact PDF":
    _gen = _tool_gen("redact")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Redact PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Permanently redact (blackout) sensitive areas.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_redact", help="Clear all inputs"):
            _reset_tool("redact")

    st.info("Coordinates are in PDF points (1 inch = 72 points). A4 page = 595×842 pt; US Letter = 612×792 pt.")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_redact_{_gen}")

    if "redactions" not in st.session_state:
        st.session_state.redactions = []

    if upload:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            page = st.number_input("Page", min_value=1, value=1)
            x0 = st.number_input("X0", value=0.0)
        with col2:
            y0 = st.number_input("Y0", value=0.0)
            x1 = st.number_input("X1", value=100.0)
        with col3:
            y1 = st.number_input("Y1", value=50.0)

        if st.button("Add redaction box"):
            st.session_state.redactions.append({"page": page, "x0": x0, "y0": y0, "x1": x1, "y1": y1})
            st.success(f"Box added. Total boxes: {len(st.session_state.redactions)}")

    if st.session_state.redactions:
        st.write("Redaction boxes:")
        for i, red in enumerate(st.session_state.redactions):
            st.caption(f"{i+1}. Page {red['page']}: ({red['x0']}, {red['y0']}) to ({red['x1']}, {red['y1']})")

        if st.button("Clear all redactions"):
            st.session_state.redactions = []
            st.rerun()

    if st.button("Apply redactions", disabled=not upload or not st.session_state.redactions):
        with st.spinner("Applying redactions…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                redact_pdf(src, out.name, st.session_state.redactions)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "redacted.pdf")
                st.session_state.redactions = []

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Extract PDF Images ───────────────────────────────────────────────────────

elif tool == "Extract PDF Images":
    _gen = _tool_gen("extractimg")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Extract PDF Images</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Extract all images from a PDF as a ZIP file.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_extractimg", help="Clear all inputs"):
            _reset_tool("extractimg")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_extractimg_{_gen}")

    if st.button("Extract", disabled=not upload):
        with st.spinner("Extracting images…"):
            try:
                src = save_upload(upload)
                out_dir = tempfile.mkdtemp()
                paths = extract_pdf_images(src, out_dir)

                zip_path = tempfile.NamedTemporaryFile(delete=False, suffix=".zip").name
                with zipfile.ZipFile(zip_path, "w") as zf:
                    for p in paths:
                        zf.write(p, os.path.basename(p))

                st.success(f"Done — {len(paths)} image(s) extracted.")
                with open(zip_path, "rb") as f:
                    st.download_button(
                        "⬇ Download images (.zip)",
                        data=f,
                        file_name="pdf_images.zip",
                        mime="application/zip",
                    )

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Create PDF ────────────────────────────────────────────────────────────────

elif tool == "Create PDF":
    _gen = _tool_gen("createpdf")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Create PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Create a PDF from text content.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_createpdf", help="Clear all inputs"):
            _reset_tool("createpdf")

    title = st.text_input("Title (optional)", placeholder="My Document", key=f"createpdf_title_{_gen}")
    content = st.text_area("Content", placeholder="Enter your text here. Use blank lines for paragraphs.", height=250, key=f"createpdf_content_{_gen}")
    font_size = st.slider("Font size", min_value=8, max_value=24, value=12, key=f"createpdf_fontsize_{_gen}")

    if st.button("Create PDF", disabled=not content.strip()):
        with st.spinner("Creating PDF…"):
            try:
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                create_pdf(out.name, content, font_size, title=title)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "created.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── PDF Converter ────────────────────────────────────────────────────────────

elif tool == "PDF Converter":
    _gen = _tool_gen("converter")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">PDF Converter</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Convert PDF to Word (.docx), text (.txt), or HTML.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_converter", help="Clear all inputs"):
            _reset_tool("converter")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_converter_{_gen}")
    output_format = st.selectbox("Output format", ["Word (.docx)", "Plain text (.txt)", "HTML (.html)"])

    if st.button("Convert", disabled=not upload):
        with st.spinner("Converting…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                if output_format == "Word (.docx)":
                    out_path = tempfile.NamedTemporaryFile(delete=False, suffix=".docx").name
                    pdf_to_docx(src, out_path)
                    label, file_name = "⬇ Download Word document", "converted.docx"
                elif output_format == "Plain text (.txt)":
                    out_path = tempfile.NamedTemporaryFile(delete=False, suffix=".txt").name
                    pdf_to_txt(src, out_path)
                    label, file_name = "⬇ Download text file", "converted.txt"
                else:  # HTML
                    out_path = tempfile.NamedTemporaryFile(delete=False, suffix=".html").name
                    pdf_to_html(src, out_path)
                    label, file_name = "⬇ Download HTML file", "converted.html"

                st.success("Done!")
                with open(out_path, "rb") as f:
                    st.download_button(label, data=f, file_name=file_name)

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Compare PDFs ────────────────────────────────────────────────────────────

elif tool == "Compare PDFs":
    _gen = _tool_gen("compare")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Compare PDFs</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">View two PDFs side-by-side for comparison.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_compare", help="Clear all inputs"):
            _reset_tool("compare")

    col1, col2 = st.columns(2)
    with col1:
        upload_a = st.file_uploader("Upload first PDF", type="pdf", key=f"fu_compare_a_{_gen}")
    with col2:
        upload_b = st.file_uploader("Upload second PDF", type="pdf", key=f"fu_compare_b_{_gen}")

    if st.button("Compare", disabled=not upload_a or not upload_b):
        with st.spinner("Rendering pages…"):
            try:
                path_a = save_upload(upload_a)
                path_b = save_upload(upload_b)
                images_a, images_b = compare_pdfs_as_images(path_a, path_b, dpi=100)

                max_pages = max(len(images_a), len(images_b))
                page_num = st.slider("Page", 1, max_pages, 1)

                col1, col2 = st.columns(2)
                with col1:
                    st.caption(f"PDF 1 - Page {page_num}")
                    if page_num <= len(images_a):
                        st.image(images_a[page_num - 1])
                    else:
                        st.info("No more pages in first PDF")

                with col2:
                    st.caption(f"PDF 2 - Page {page_num}")
                    if page_num <= len(images_b):
                        st.image(images_b[page_num - 1])
                    else:
                        st.info("No more pages in second PDF")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── Web Optimize ────────────────────────────────────────────────────────────

elif tool == "Web Optimize":
    _gen = _tool_gen("webopt")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Web Optimize</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Linearize PDF for fast web streaming.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_webopt", help="Clear all inputs"):
            _reset_tool("webopt")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_webopt_{_gen}")

    if st.button("Optimize", disabled=not upload):
        with st.spinner("Optimizing…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()
                original_bytes, optimized_bytes = web_optimize_pdf(src, out.name)

                reduction_pct = (1 - optimized_bytes / original_bytes) * 100 if original_bytes > 0 else 0

                def _fmt_size(n: int) -> str:
                    if n < 1024:
                        return f"{n} B"
                    elif n < 1024 * 1024:
                        return f"{n / 1024:.1f} KB"
                    else:
                        return f"{n / (1024 * 1024):.2f} MB"

                col1, col2, col3 = st.columns(3)
                col1.metric("Original size", _fmt_size(original_bytes))
                col2.metric("Optimized size", _fmt_size(optimized_bytes),
                            delta=f"-{_fmt_size(original_bytes - optimized_bytes)}",
                            delta_color="inverse")
                col3.metric("Reduction", f"{reduction_pct:.1f}%")

                download_button(out.name, "⬇ Download optimized PDF", "optimized.pdf")

            except Exception as e:
                st.error(f"Error: {e}")


# ─── PDF OCR ──────────────────────────────────────────────────────────────────

elif tool == "PDF OCR":
    _gen = _tool_gen("ocr")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">PDF OCR</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Make a scanned PDF searchable using OCR.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_ocr", help="Clear all inputs"):
            _reset_tool("ocr")

    st.caption("Requires Tesseract binary. Install from: https://github.com/UB-Mannheim/tesseract/wiki")

    upload = st.file_uploader("Upload a PDF", type="pdf", key=f"fu_ocr_{_gen}")
    dpi = st.select_slider("OCR resolution (DPI)", options=[100, 150, 200, 300], value=200)

    if st.button("Run OCR", disabled=not upload):
        with st.spinner("Running OCR (this may take a while)…"):
            try:
                src = save_upload(upload)
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                ocr_pdf(src, out.name, dpi=dpi)
                st.success("Done!")
                download_button(out.name, "⬇ Download searchable PDF", "ocr.pdf")

            except RuntimeError as e:
                st.warning(str(e))
            except Exception as e:
                st.error(f"Error: {e}")


# ─── Webpage to PDF ───────────────────────────────────────────────────────────

elif tool == "Webpage → PDF":
    _gen = _tool_gen("webpage")
    _hc, _rc = st.columns([6, 1])
    with _hc:
        st.markdown('<div class="tool-header">Webpage to PDF</div>', unsafe_allow_html=True)
        st.markdown('<div class="tool-desc">Convert a web page to PDF.</div>', unsafe_allow_html=True)
    with _rc:
        st.markdown('<div class="reset-spacer"></div>', unsafe_allow_html=True)
        if st.button("↺ Reset", key="reset_webpage", help="Clear all inputs"):
            _reset_tool("webpage")

    st.caption("Requires wkhtmltopdf binary. Install from: https://wkhtmltopdf.org/downloads.html")

    url = st.text_input("URL", placeholder="https://example.com", key=f"webpage_url_{_gen}")

    if st.button("Convert", disabled=not url.strip()):
        with st.spinner("Converting webpage…"):
            try:
                out = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                out.close()

                webpage_to_pdf(url, out.name)
                st.success("Done!")
                download_button(out.name, "⬇ Download PDF", "webpage.pdf")

            except RuntimeError as e:
                st.warning(str(e))
            except Exception as e:
                st.error(f"Error: {e}")
