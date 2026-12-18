"""Giao diện chat tư vấn tuyển sinh HCT.

Chạy: streamlit run streamlit_app.py
"""

import os
import uuid

import streamlit as st


def _load_streamlit_secrets_into_env() -> None:
    """Khi deploy (Streamlit Cloud / HF Spaces), secrets nằm trong st.secrets thay vì .env."""
    try:
        for key, value in st.secrets.items():
            if isinstance(value, str):
                os.environ.setdefault(key, value)
    except Exception:
        pass


_load_streamlit_secrets_into_env()

from src.feedback.chat_logger import log_feedback, log_turn  # noqa: E402
from src.rag.pipeline import RAGPipeline  # noqa: E402

st.set_page_config(page_title="Tư vấn tuyển sinh HCT", page_icon="🎓")


@st.cache_resource(show_spinner="Đang tải mô hình...")
def get_pipeline() -> RAGPipeline:
    return RAGPipeline()


def render_sources(contexts) -> None:
    if not contexts:
        return
    with st.expander("Nguồn tham khảo"):
        for c in contexts:
            md = c.metadata
            st.markdown(f"- **{md.get('program_name')}** – {md.get('section_title')} (độ liên quan {c.score:.2f})")


def render_feedback(turn_id: str) -> None:
    cols = st.columns([1, 1, 1, 5])
    for col, (label, rating) in zip(cols, [("👍", "helpful"), ("👎", "not_helpful"), ("⚠️ Sai", "incorrect")]):
        if col.button(label, key=f"{rating}-{turn_id}"):
            log_feedback(turn_id, rating)
            st.toast("Cảm ơn bạn đã góp ý!")


st.title("🎓 Tư vấn tuyển sinh HCT 2027")
st.caption("Trường Cao đẳng Công nghệ TP.HCM – dữ liệu từ hồ sơ 22 ngành cao đẳng chính quy.")

if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex
    st.session_state.messages = []  # [{"role", "content", "contexts", "turn_id"}]
    st.session_state.last_program_nos = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_sources(msg.get("contexts"))
            if msg.get("turn_id"):
                render_feedback(msg["turn_id"])

if query := st.chat_input("Bạn muốn hỏi gì về tuyển sinh?"):
    with st.chat_message("user"):
        st.markdown(query)

    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    result = get_pipeline().run(query, history, st.session_state.last_program_nos)

    with st.chat_message("assistant"):
        answer = st.write_stream(result.answer_stream)
        render_sources(result.contexts)

    if result.program_nos:
        st.session_state.last_program_nos = result.program_nos
    turn_id = log_turn(
        st.session_state.session_id, query, answer, result.response_type,
        result.contexts, result.program_nos, result.model,
    )
    st.session_state.messages.append({"role": "user", "content": query})
    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "contexts": result.contexts, "turn_id": turn_id}
    )
    st.rerun()
