import os
from PIL import Image


def images_to_pdf(image_paths: list[str], output_path: str) -> str:
    """
    Combine multiple images into a single PDF document.

    Each image becomes one page. The page size matches the image's
    natural pixel dimensions at 72 dpi (no rescaling).

    Args:
        image_paths: Ordered list of paths to image files.
                     Supported formats: PNG, JPEG, BMP, TIFF, GIF.
        output_path: Path for the output PDF.

    Returns:
        output_path on success.
    """
    if not image_paths:
        raise ValueError("No image files provided.")

    for p in image_paths:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Image not found: {p}")

    images = []
    for p in image_paths:
        img = Image.open(p)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        images.append(img)

    images[0].save(
        output_path,
        format="PDF",
        save_all=True,
        append_images=images[1:],
        resolution=72,
    )
    return output_path
