"""Tạo LLM client OpenAI-compatible cho Gemini / OpenAI / model local (Ollama, vLLM...)."""

from collections.abc import Iterator

from openai import OpenAI

from configs import settings


def create_client() -> tuple[OpenAI, str]:
    provider = settings.LLM_PROVIDER
    if provider == "gemini":
        return OpenAI(api_key=settings.GEMINI_API_KEY, base_url=settings.GEMINI_BASE_URL), settings.GEMINI_MODEL
    if provider == "openai":
        return OpenAI(api_key=settings.OPENAI_API_KEY), settings.OPENAI_MODEL
    if provider == "local":
        return OpenAI(api_key="local", base_url=settings.LOCAL_BASE_URL), settings.LOCAL_MODEL
    raise ValueError(f"LLM_PROVIDER không hợp lệ: {provider}")


def stream_chat(client: OpenAI, model: str, messages: list[dict]) -> Iterator[str]:
    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        stream=True,
        temperature=settings.LLM_TEMPERATURE,
        max_tokens=settings.LLM_MAX_TOKENS,
    )
    for event in stream:
        if event.choices and event.choices[0].delta.content:
            yield event.choices[0].delta.content
