"""Pipeline RAG dùng chung cho mọi giao diện (web server FastAPI, test...).

Luồng: guardrail chào hỏi -> phân tích câu hỏi (ngành, chủ đề, câu hỏi nối tiếp)
       -> retrieval -> (không có ngữ cảnh: trả lời cố định) -> prompt -> LLM streaming.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from configs import settings
from src.llm.client import create_client, stream_chat
from src.llm.prompts import build_messages
from src.rag import guardrails
from src.rag.query_analyzer import QueryAnalyzer
from src.rag.retriever import RetrievedChunk, Retriever


@dataclass
class TurnResult:
    response_type: str  # greeting | no_data | normal | error
    answer_stream: Iterator[str]
    contexts: list[RetrievedChunk] = field(default_factory=list)
    program_nos: list[str] = field(default_factory=list)
    model: str | None = None


def _static(text: str) -> Iterator[str]:
    yield text


class RAGPipeline:
    def __init__(self):
        self.retriever = Retriever(settings.VECTOR_INDEX_DIR, settings.EMBEDDING_MODEL, settings.EMBEDDING_BACKEND)
        self.analyzer = QueryAnalyzer(self.retriever.program_names)
        self.client, self.model = create_client()

    def run(self, query: str, history: list[dict], previous_program_nos: list[str] | None = None) -> TurnResult:
        analysis = self.analyzer.analyze(query)
        if analysis.is_greeting:
            return TurnResult("greeting", _static(guardrails.GREETING_ANSWER))

        # Câu hỏi nối tiếp ("ngành đó học phí bao nhiêu?") -> dùng lại ngành của lượt trước.
        if analysis.is_follow_up and previous_program_nos:
            analysis.program_nos = list(previous_program_nos)

        contexts = self.retriever.retrieve(query, analysis, settings.TOP_K, settings.SIMILARITY_THRESHOLD)
        if not contexts:
            return TurnResult("no_data", _static(guardrails.NO_DATA_ANSWER), program_nos=analysis.program_nos)

        trimmed_history = history[-2 * settings.MAX_HISTORY_TURNS :]
        messages = build_messages(query, contexts, trimmed_history)
        return TurnResult(
            "normal",
            self._safe_stream(messages),
            contexts=contexts,
            program_nos=analysis.program_nos,
            model=self.model,
        )

    def _safe_stream(self, messages: list[dict]) -> Iterator[str]:
        produced = False
        try:
            for token in stream_chat(self.client, self.model, messages):
                produced = True
                yield token
        except Exception as exc:  # lỗi mạng / API key / quota
            print(f"[LLM ERROR] {exc!r}")
            if not produced:
                yield guardrails.ERROR_ANSWER
            return
        if not produced:
            yield guardrails.ERROR_ANSWER
