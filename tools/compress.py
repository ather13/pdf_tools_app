import io
import os
import shutil
import pikepdf
from PIL import Image


# Compression presets.
# - "lossless": stream/object optimization only — no image recompression, no quality loss.
# - "balanced"/"maximum": lossy. Re-encode embedded images as JPEG at target quality.
#   quality: JPEG quality 1-100. pixel_threshold: skip images smaller than this area.
PRESETS = {
    "lossless": None,
    "balanced": dict(quality=75, pixel_threshold=10_000),
    "maximum": dict(quality=45, pixel_threshold=5_000),
}


def _recompress_images(pdf: pikepdf.Pdf, quality: int, pixel_threshold: int) -> None:
    """Walk all page XObject images and re-encode them as JPEG via Pillow."""
    for page in pdf.pages:
        resources = page.get("/Resources")
        if not resources:
            continue
        xobjects = resources.get("/XObject")
        if not xobjects:
            continue

        for name in list(xobjects.keys()):
            xobj = xobjects[name]
            if xobj.get("/Subtype") != "/Image":
                continue
            try:
                pil_img = pikepdf.PdfImage(xobj).as_pil_image()
                if pil_img.width * pil_img.height < pixel_threshold:
                    continue
                pil_img = pil_img.convert("RGB")
                buf = io.BytesIO()
                pil_img.save(buf, format="JPEG", quality=quality, optimize=True)
                jpeg_bytes = buf.getvalue()

                xobj.stream_data = jpeg_bytes
                xobj["/Filter"] = pikepdf.Name("/DCTDecode")
                xobj["/ColorSpace"] = pikepdf.Name("/DeviceRGB")
                xobj["/BitsPerComponent"] = 8
                xobj["/Width"] = pil_img.width
                xobj["/Height"] = pil_img.height
                if "/DecodeParms" in xobj:
                    del xobj["/DecodeParms"]
            except Exception:
                pass


def compress_pdf(input_path: str, output_path: str, level: str = "balanced") -> tuple[int, int]:
    """
    Compress a PDF to reduce its file size.

    Always applies stream compression and object-stream packing. For the lossy
    levels ("balanced", "maximum"), embedded images are additionally re-encoded
    as JPEG — this is what shrinks image-heavy / scanned PDFs.

    Args:
        input_path: Path to the source PDF.
        output_path: Path for the compressed output PDF.
        level: One of "lossless", "balanced", or "maximum".

    Returns:
        Tuple of (original_size_bytes, compressed_size_bytes).
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")
    if level not in PRESETS:
        raise ValueError(f"Unknown compression level: {level!r}. "
                         f"Expected one of {sorted(PRESETS)}.")

    original_size = os.path.getsize(input_path)
    settings = PRESETS[level]

    with pikepdf.open(input_path) as pdf:
        if settings is not None:
            _recompress_images(pdf, **settings)

        pdf.save(
            output_path,
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )

    compressed_size = os.path.getsize(output_path)

    # Safety net: never hand back a file larger than the input.
    if compressed_size >= original_size:
        shutil.copyfile(input_path, output_path)
        compressed_size = original_size

    return original_size, compressed_size
