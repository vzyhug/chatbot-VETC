import pytest

from src.rag.query_analyzer import QueryAnalyzer, normalize

PROGRAMS = {
    "03": "Công nghệ kỹ thuật điện, điện tử",
    "04": "Điện công nghiệp",
    "07": "May thời trang",
    "08": "Công nghệ may",
    "11": "Công nghệ thông tin",
    "12": "Trí tuệ nhân tạo (AI)",
    "17": "Kế toán",
    "20": "Ngôn ngữ Anh",
}


@pytest.fixture(scope="module")
def analyzer():
    return QueryAnalyzer(PROGRAMS)


def test_normalize_strips_vietnamese_accents():
    assert normalize("Điện Công Nghiệp") == "dien cong nghiep"


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Ngành kế toán chỉ tiêu bao nhiêu?", ["17"]),
        ("nganh ke toan chi tieu bao nhieu", ["17"]),  # gõ không dấu
        ("điện công nghiệp học mấy năm", ["04"]),  # không nhận nhầm sang điện tử
        ("So sánh tiếng Anh và CNTT", ["20", "11"]),
        ("Ngành AI ra trường làm gì?", ["12"]),
        ("công nghệ may khác may thời trang thế nào", ["08", "07"]),
    ],
)
def test_detect_programs(analyzer, query, expected):
    assert sorted(analyzer.analyze(query).program_nos) == sorted(expected)


def test_lowercase_ai_is_not_the_ai_program(analyzer):
    # "ai" (= who) và "ít" không được hiểu là ngành AI / IT.
    assert analyzer.analyze("ai được xét tuyển, học phí có ít không?").program_nos == []


def test_topics_and_follow_up(analyzer):
    a = analyzer.analyze("ngành đó học phí bao nhiêu?")
    assert a.is_follow_up and "chinh_sach" in a.topics
    assert analyzer.analyze("xin chào").is_greeting
