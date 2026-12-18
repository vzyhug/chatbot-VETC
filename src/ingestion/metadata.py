"""Trích metadata theo TỪNG chunk (không gán chung cho cả file)."""

import re

from src.ingestion.section_chunker import Chunk

URL_RE = re.compile(r"https?://[^\s,;)]+")
PROGRAM_CODE_RE = re.compile(r"Mã ngành/nghề[^:]*:\s*(\d{7})")
QUOTA_2027_RE = re.compile(r"cao đẳng chính quy 2027:\s*([\d.]+)\s*chỉ tiêu", re.IGNORECASE)

# Chủ đề của mục -> nhãn ngắn, dùng để lọc/boost khi retrieve.
SECTION_TOPICS = {
    1: "tuyen_sinh",
    2: "kien_thuc",
    3: "thuc_hanh",
    4: "nghe_nghiep",
    5: "tu_van",
    6: "chuan_dau_ra",
    7: "chinh_sach",
    8: "nguon",
}

# Câu thể hiện dữ liệu chưa xác minh/còn thiếu: cần giữ nguyên khi trả lời.
CAVEAT_RE = re.compile(r"chưa xác minh|chưa có|không công bố|không khẳng định|không liệt kê", re.IGNORECASE)


def build_catalog_chunk(chunks: list[Chunk]) -> Chunk:
    """Chunk tổng hợp danh sách ngành, để trả lời câu hỏi kiểu "trường có những ngành nào"."""
    rows = []
    for c in chunks:
        md = c.metadata
        if md.get("section_no") != 1:
            continue
        code = md.get("program_code", "chưa xác minh")
        quota = md.get("quota_2027", "chưa rõ")
        rows.append(f"- {md['program_no']}. {md['program_name']} (mã ngành: {code}; chỉ tiêu 2027: {quota})")
    text = (
        "Danh sách ngành tuyển sinh cao đẳng chính quy 2027 của Trường Cao đẳng Công nghệ TP.HCM (HCT) – "
        f"tổng cộng {len(rows)} ngành\n" + "\n".join(rows)
    )
    return Chunk(
        chunk_id="catalog#all",
        text=text,
        metadata={
            "source_id": "catalog",
            "filename": None,
            "program_no": None,
            "program_name": "Tất cả ngành",
            "section_no": 0,
            "section_title": "Danh sách ngành",
            "topic": "tong_quan",
            "urls": [],
            "has_caveat": False,
        },
    )


def enrich_metadata(chunk: Chunk) -> Chunk:
    md = chunk.metadata
    md["topic"] = SECTION_TOPICS.get(md.get("section_no"), "khac")
    md["urls"] = URL_RE.findall(chunk.text)
    md["has_caveat"] = bool(CAVEAT_RE.search(chunk.text))
    if md.get("section_no") == 1:
        if m := PROGRAM_CODE_RE.search(chunk.text):
            md["program_code"] = m.group(1)
        if m := QUOTA_2027_RE.search(chunk.text):
            md["quota_2027"] = int(m.group(1).replace(".", ""))
    return chunk
