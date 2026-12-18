"""Phân tích câu hỏi bằng luật: nhận diện ngành và chủ đề (không cần LLM).

So khớp trên chuỗi đã bỏ dấu, vì người dùng hay gõ tiếng Việt không dấu.
"""

import re
import unicodedata
from dataclasses import dataclass, field


def normalize(text: str) -> str:
    text = text.lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


# program_no -> cách gọi thường gặp (viết không dấu). Tên chính thức được thêm tự động.
PROGRAM_ALIASES: dict[str, list[str]] = {
    "01": ["o to", "oto", "xe hoi"],
    "02": ["co khi"],
    "03": ["dien dien tu", "dien tu", "dien - dien tu"],
    "04": ["dien cong nghiep"],
    "05": ["may lanh", "dieu hoa", "dien lanh"],
    "06": ["che bien mon an", "nau an", "dau bep", "bep"],
    "07": ["may thoi trang"],
    "08": ["cong nghe may", "nganh may"],
    "09": ["thiet ke thoi trang"],
    "10": ["cham soc sac dep", "spa", "tham my", "lam dep"],
    "11": ["cong nghe thong tin", "cntt"],
    "12": ["tri tue nhan tao"],
    "13": ["thiet ke do hoa", "do hoa", "graphic design"],
    "14": ["truyen thong da phuong tien", "da phuong tien", "multimedia"],
    "15": ["quan tri kinh doanh", "qtkd", "kinh doanh"],
    "16": ["marketing", "digital marketing"],
    "17": ["ke toan"],
    "18": ["quan tri nha hang", "nha hang", "dich vu an uong"],
    "19": ["ngon ngu trung", "tieng trung", "trung quoc"],
    "20": ["ngon ngu anh", "tieng anh", "anh van"],
    "21": ["ngon ngu han", "tieng han", "han quoc"],
    "22": ["ngon ngu nhat", "tieng nhat", "nhat ban"],
}

# Chủ đề -> từ khoá (không dấu). Khớp với metadata["topic"] của chunk.
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "tuyen_sinh": ["chi tieu", "ma nganh", "ma truong", "dieu kien", "xet tuyen", "may nam", "bao lau",
                   "thoi gian hoc", "tin chi", "hoc o dau", "co so", "dia chi", "tuyen sinh"],
    "kien_thuc": ["hoc gi", "mon hoc", "kien thuc", "ky nang", "chuong trinh hoc"],
    "thuc_hanh": ["thuc hanh", "thuc tap", "phuong phap hoc", "hoc nhu the nao", "laptop", "may tinh"],
    "nghe_nghiep": ["viec lam", "ra truong", "nghe nghiep", "lam gi", "cong viec", "co hoi", "luong"],
    "tu_van": ["phu hop", "co nen", "hop voi", "chon nganh", "nen hoc"],
    "chuan_dau_ra": ["chuan dau ra", "muc tieu", "nang luc"],
    "chinh_sach": ["hoc phi", "mien", "ho tro", "hoc bong", "trung hoc nghe", "lien thong", "dang ky",
                   "hotline", "lien he", "nop ho so"],
    "nguon": ["nguon", "link", "website", "trang web"],
    "tong_quan": ["nhung nganh", "nganh nao", "bao nhieu nganh", "danh sach nganh", "cac nganh", "so sanh"],
}

# Viết tắt trùng với từ tiếng Việt khi bỏ dấu ("ai", "ít"): chỉ nhận khi viết hoa trong câu gốc.
CASE_SENSITIVE_ALIASES: dict[str, list[str]] = {"11": ["IT"], "12": ["AI"]}

FOLLOW_UP_HINTS = ["nganh do", "nganh nay", "nganh tren", "no ", "con hoc phi", "con chi tieu", "the con"]
GREETINGS = {"xin chao", "chao", "hello", "hi", "chao ban", "alo", "cam on", "thanks", "cam on ban"}


@dataclass
class QueryAnalysis:
    normalized: str
    program_nos: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    is_greeting: bool = False
    is_follow_up: bool = False


class QueryAnalyzer:
    def __init__(self, program_names: dict[str, str]):
        """program_names: program_no -> tên chính thức (lấy từ metadata index)."""
        aliases: list[tuple[str, str]] = []
        for no, name in program_names.items():
            for alias in [normalize(name), *PROGRAM_ALIASES.get(no, [])]:
                aliases.append((normalize(alias), no))
        # Khớp alias dài trước để "dien cong nghiep" không bị "dien" nuốt mất.
        self._aliases = sorted(set(aliases), key=lambda a: -len(a[0]))

    def analyze(self, query: str) -> QueryAnalysis:
        text = normalize(query)
        result = QueryAnalysis(normalized=text)
        result.is_greeting = text.strip(" !.?") in GREETINGS

        remaining = f" {text} "
        for alias, no in self._aliases:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            if re.search(pattern, remaining):
                if no not in result.program_nos:
                    result.program_nos.append(no)
                remaining = re.sub(pattern, " ", remaining)

        for no, abbrs in CASE_SENSITIVE_ALIASES.items():
            if no not in result.program_nos and any(re.search(rf"\b{a}\b", query) for a in abbrs):
                result.program_nos.append(no)

        for topic, keywords in TOPIC_KEYWORDS.items():
            if any(k in text for k in keywords):
                result.topics.append(topic)

        result.is_follow_up = not result.program_nos and any(h in f"{text} " for h in FOLLOW_UP_HINTS)
        return result
