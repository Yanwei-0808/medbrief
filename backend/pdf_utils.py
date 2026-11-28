"""PDF / 文本内容读取工具。"""
import io

from pypdf import PdfReader


def extract_pdf_bytes(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def read_upload_to_text(filename: str, content: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return extract_pdf_bytes(content)
    return content.decode("utf-8", errors="ignore")
