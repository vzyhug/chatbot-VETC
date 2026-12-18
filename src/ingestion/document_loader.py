"""Đọc tài liệu thô trong data/raw thành văn bản."""

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass
class RawDocument:
    source_id: str  # tên file không đuôi, vd "01_cong_nghe_ky_thuat_o_to"
    file_path: Path
    content: str


def _read_pdf(path: Path) -> str:
    # Ưu tiên pdfplumber (giữ bố cục tốt hơn) nếu đã cài, fallback sang pypdf.
    try:
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        if text.strip():
            return text
    except ImportError:
        pass
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def load_documents(raw_dir: Path) -> list[RawDocument]:
    docs = []
    for path in sorted(raw_dir.rglob("*")):
        if path.suffix.lower() == ".pdf":
            content = _read_pdf(path)
        elif path.suffix.lower() in {".txt", ".md"}:
            content = path.read_text(encoding="utf-8")
        else:
            continue
        if content.strip():
            docs.append(RawDocument(source_id=path.stem, file_path=path, content=content))
    return docs
