"""Chia hồ sơ ngành thành chunk theo mục đánh số (1. … 8.).

Mỗi hồ sơ ngành có cấu trúc cố định:
    HCT | HỒ SƠ NGÀNH NN / 22
    <Tên ngành>
    Dữ liệu tư vấn tuyển sinh ...
    1. Thông tin tuyển sinh
    ...
    8. Nguồn dữ liệu chính thức
Mỗi mục là một chunk, nên một chunk luôn nói về đúng một ngành và một chủ đề.
"""

import re
from dataclasses import dataclass, field

from src.ingestion.document_loader import RawDocument

SECTION_RE = re.compile(r"^([1-9])\. (\S.*)$")
HEADER_RE = re.compile(r"HỒ SƠ NGÀNH\s+(\d+)\s*/\s*(\d+)", re.IGNORECASE)
# Chân trang pypdf chèn vào đầu mỗi trang: "HCT • Hồ sơ ngành 01 • Nguồn chính thức ..." + số trang
FOOTER_RE = re.compile(r"^HCT\s*[•·]\s*Hồ sơ ngành\s+\d+\s*[•·].*$", re.IGNORECASE)
PAGE_NUMBER_RE = re.compile(r"^\d{1,2}$")


@dataclass
class Chunk:
    chunk_id: str
    text: str
    metadata: dict = field(default_factory=dict)


def _clean_lines(content: str) -> list[str]:
    lines = []
    for line in content.splitlines():
        line = line.strip()
        if not line or FOOTER_RE.match(line) or PAGE_NUMBER_RE.match(line):
            continue
        lines.append(line)
    return lines


def _join_wrapped(lines: list[str]) -> str:
    """Nối các dòng bị ngắt do layout PDF thành đoạn liền."""
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def chunk_document(doc: RawDocument) -> list[Chunk]:
    lines = _clean_lines(doc.content)

    program_no, program_name, intro = None, None, ""
    for i, line in enumerate(lines):
        m = HEADER_RE.search(line)
        if m:
            program_no = m.group(1).zfill(2)
            program_name = lines[i + 1] if i + 1 < len(lines) else None
            intro = lines[i + 2] if i + 2 < len(lines) else ""
            break

    sections: list[tuple[str, str, list[str]]] = []
    for line in lines:
        m = SECTION_RE.match(line)
        if m:
            sections.append((m.group(1), m.group(2).strip(), []))
        elif sections:
            sections[-1][2].append(line)

    chunks = []
    for number, title, body_lines in sections:
        body = _join_wrapped(body_lines)
        if not body:
            continue
        # Gắn tên ngành vào đầu chunk để embedding biết chunk thuộc ngành nào.
        text = f"Ngành {program_name} – {title}\n{body}"
        chunks.append(
            Chunk(
                chunk_id=f"{doc.source_id}#s{number}",
                text=text,
                metadata={
                    "source_id": doc.source_id,
                    "filename": doc.file_path.name,
                    "program_no": program_no,
                    "program_name": program_name,
                    "section_no": int(number),
                    "section_title": title,
                    "dataset": intro,
                },
            )
        )
    return chunks
