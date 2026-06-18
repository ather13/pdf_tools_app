import io
import os
import pikepdf
from PIL import Image


def extract_pdf_images(input_path: str, output_dir: str) -> list[str]:
    """
    Extract all images from a PDF and save them as individual files.

    Args:
        input_path: Path to input PDF
        output_dir: Directory to save extracted images

    Returns:
        List of paths to extracted image files
    """
    image_paths = []

    with pikepdf.open(input_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            resources = page.get("/Resources")
            if not resources:
                continue
            xobjects = resources.get("/XObject")
            if not xobjects:
                continue

            img_index = 0
            for name in xobjects.keys():
                xobj = xobjects[name]
                if xobj.get("/Subtype") != "/Image":
                    continue

                try:
                    filt = xobj.get("/Filter")
                    filt_str = str(filt) if filt is not None else ""

                    # Preserve original JPEG encoding where possible
                    if "DCTDecode" in filt_str:
                        ext = "jpg"
                        data = b"".join(xobj.read_raw_bytes())
                    else:
                        pil_img = pikepdf.PdfImage(xobj).as_pil_image()
                        buf = io.BytesIO()
                        pil_img.save(buf, format="PNG")
                        data = buf.getvalue()
                        ext = "png"

                    filename = f"page_{page_num + 1}_image_{img_index + 1}.{ext}"
                    filepath = os.path.join(output_dir, filename)
                    with open(filepath, "wb") as f:
                        f.write(data)
                    image_paths.append(filepath)
                    img_index += 1
                except Exception:
                    pass

    if not image_paths:
        raise ValueError("No images found in the PDF")

    return image_paths
