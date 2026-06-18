from pypdf import PdfReader, PdfWriter
import os


def encrypt_pdf(input_path: str, output_path: str, user_password: str, owner_password: str | None = None) -> str:
    """
    Encrypt a PDF with a password.

    Args:
        input_path: Path to the source PDF.
        output_path: Path for the encrypted output PDF.
        user_password: Password required to open the PDF.
        owner_password: Password for full permissions (defaults to user_password).

    Returns:
        output_path on success.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    reader = PdfReader(input_path)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)

    writer.encrypt(user_password, owner_password or user_password)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path


def decrypt_pdf(input_path: str, output_path: str, password: str) -> str:
    """
    Remove password protection from a PDF.

    Args:
        input_path: Path to the encrypted PDF.
        output_path: Path for the decrypted output PDF.
        password: Password to unlock the PDF.

    Returns:
        output_path on success.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    reader = PdfReader(input_path)
    if reader.is_encrypted:
        result = reader.decrypt(password)
        if result == 0:
            raise ValueError("Wrong password — could not decrypt the PDF.")

    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
