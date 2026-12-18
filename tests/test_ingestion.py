from configs import settings
from src.ingestion.document_loader import load_documents
from src.ingestion.metadata import build_catalog_chunk, enrich_metadata
from src.ingestion.section_chunker import chunk_document


def _all_chunks():
    chunks = []
    for doc in load_documents(settings.DATA_RAW_DIR):
        chunks.extend(enrich_metadata(c) for c in chunk_document(doc))
    return chunks


def test_every_program_has_8_sections():
    chunks = _all_chunks()
    by_program = {}
    for c in chunks:
        by_program.setdefault(c.metadata["program_no"], []).append(c.metadata["section_no"])
    assert len(by_program) == 22
    assert all(sorted(v) == list(range(1, 9)) for v in by_program.values())


def test_page_footer_removed_and_program_name_prefixed():
    for c in _all_chunks():
        assert "Hồ sơ ngành" not in c.text
        assert c.text.startswith(f"Ngành {c.metadata['program_name']} – ")


def test_metadata_extracted_from_section_1():
    chunks = {c.chunk_id: c for c in _all_chunks()}
    oto = chunks["01_cong_nghe_ky_thuat_o_to#s1"].metadata
    assert oto["program_code"] == "6510202"
    assert oto["quota_2027"] == 200
    # Nguồn ghi mã ngành AI "chưa xác minh" -> không được tự điền.
    assert "program_code" not in chunks["12_tri_tue_nhan_tao_ai#s1"].metadata


def test_catalog_lists_all_programs():
    catalog = build_catalog_chunk(_all_chunks())
    assert "tổng cộng 22 ngành" in catalog.text
    assert "Ngôn ngữ Nhật" in catalog.text
