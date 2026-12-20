"""Mã hoá câu hỏi thành vector cho Retriever.

Hai backend cho cùng model multilingual-e5-small:
- "torch": sentence-transformers (giống lúc build index). Cần torch, tốn ~500 MB RAM.
- "onnx":  bản ONNX lượng tử hoá int8 + onnxruntime + sentencepiece, không cần torch, ~350 MB RAM.
           Dùng khi deploy trên máy nhỏ (vd Render free 512 MB).
"auto": dùng torch nếu đã cài sentence-transformers, ngược lại dùng onnx.
"""

import numpy as np

# Bản ONNX quantized của intfloat/multilingual-e5-small (cùng trọng số, đã lượng tử hoá).
ONNX_REPOS = {
    "intfloat/multilingual-e5-small": ("Xenova/multilingual-e5-small", "onnx/model_quantized.onnx"),
}
# Tokenizer XLM-R: dùng thẳng sentencepiece (~60 MB RAM) thay vì thư viện tokenizers (~260 MB RAM
# cho bộ từ vựng 250k). Id = id sentencepiece + 1 (offset fairseq), unk -> 3, bọc <s>=0 ... </s>=2.
# Đã kiểm tra: cho ra id giống hệt tokenizer HF trên toàn bộ chunk khi khoảng trắng đã chuẩn hoá.
SPM_REPO = "intfloat/multilingual-e5-small"


class TorchEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)

    def encode(self, text: str) -> np.ndarray:
        return self.model.encode([text], normalize_embeddings=True).astype(np.float32)


class OnnxEmbedder:
    def __init__(self, model_name: str, max_length: int = 512):
        import onnxruntime as ort
        import sentencepiece as spm
        from huggingface_hub import hf_hub_download

        if model_name not in ONNX_REPOS:
            raise ValueError(f"Chưa có bản ONNX cấu hình sẵn cho {model_name}; dùng EMBEDDING_BACKEND=torch")
        repo, onnx_file = ONNX_REPOS[model_name]
        self.sp = spm.SentencePieceProcessor(model_file=hf_hub_download(SPM_REPO, "sentencepiece.bpe.model"))
        self.max_length = max_length
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.enable_cpu_mem_arena = False  # tiết kiệm RAM, câu hỏi ngắn nên không ảnh hưởng tốc độ
        self.session = ort.InferenceSession(hf_hub_download(repo, onnx_file), opts, providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def encode(self, text: str) -> np.ndarray:
        pieces = [(i + 1 if i != 0 else 3) for i in self.sp.encode(text)][: self.max_length - 2]
        ids = np.array([[0, *pieces, 2]], dtype=np.int64)
        mask = np.ones_like(ids)
        feeds = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.input_names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        hidden = self.session.run(None, feeds)[0]  # (1, seq, dim)
        # Mean pooling theo attention mask + chuẩn hoá L2, giống sentence-transformers của e5.
        m = mask[..., None].astype(np.float32)
        vec = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
        vec /= np.linalg.norm(vec, axis=1, keepdims=True)
        return vec.astype(np.float32)


def create_embedder(model_name: str, backend: str = "auto"):
    if backend == "auto":
        try:
            import sentence_transformers  # noqa: F401

            backend = "torch"
        except ImportError:
            backend = "onnx"
    if backend == "torch":
        return TorchEmbedder(model_name)
    if backend == "onnx":
        return OnnxEmbedder(model_name)
    raise ValueError(f"EMBEDDING_BACKEND không hợp lệ: {backend}")
