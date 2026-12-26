from io import BytesIO
from pathlib import Path

from app.core.exceptions import ValidationAppError

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}


def normalize_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValidationAppError(
            f"Unsupported file type '{ext or 'unknown'}'. "
            "Supported formats: PDF, DOCX, TXT, and Markdown."
        )
    if ext == ".markdown":
        return "md"
    return ext.lstrip(".")


def extract_text_from_bytes(filename: str, data: bytes, max_bytes: int) -> tuple[str, str]:
    file_type = normalize_file_type(filename)
    if not data:
        raise ValidationAppError("Uploaded file is empty.")
    if len(data) > max_bytes:
        raise ValidationAppError(
            f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    if file_type in {"txt", "md"}:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1", errors="replace")
    elif file_type == "pdf":
        from pypdf import PdfReader

        try:
            reader = PdfReader(BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n\n".join(p.strip() for p in pages if p.strip())
        except Exception as exc:
            raise ValidationAppError(f"Failed to parse PDF document: {exc}") from exc
    elif file_type == "docx":
        from docx import Document

        try:
            doc = Document(BytesIO(data))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            text = "\n\n".join(paragraphs)
        except Exception as exc:
            raise ValidationAppError(f"Failed to parse DOCX document: {exc}") from exc
    else:
        raise ValidationAppError(f"Unsupported file type: {file_type}")

    cleaned = text.strip()
    if not cleaned:
        raise ValidationAppError("No readable text content could be extracted from the document.")
    return cleaned, file_type
