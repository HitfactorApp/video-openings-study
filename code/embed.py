"""Study 009 frozen H1 embedding (embedding version e-2; e-2 added title_vectors for R-topic).

cos_title_h15 is the cosine of two BGE-large-en-v1.5 vectors:
- the title, whitespace-collapsed (the pilot input);
- the first 15 s, `h15_nop` (normNopunct of raw_hook_0_15s).

The model is pinned to one Hugging Face revision. The settings match the inference service: CLS pooling, L2 normalization, max 128 tokens.
An empty text gets no vector, and its cosine is NaN (the video leaves the H1 model only).

Libraries: torch 2.8.0, transformers 4.57.6.
"""
from __future__ import annotations

import re

import numpy as np

EMBED_VERSION = "e-2"  # e-2 adds title_vectors for R-topic; the H1 cosine is unchanged
MODEL_ID = "BAAI/bge-large-en-v1.5"
MODEL_REVISION = "d4aa6901d3a41ba39fb536a557fa166f842b0e09"
MAX_LENGTH = 128
BATCH_SIZE = 128
VRAM_FRACTION = 0.5  # of 24 GiB; leaves more than 5 GiB free


def clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


class Embedder:
    def __init__(self, device: str = "cuda") -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        if device == "cuda":
            torch.cuda.set_per_process_memory_fraction(VRAM_FRACTION)
        self.torch = torch
        self.device = device
        self.tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
        self.model = AutoModel.from_pretrained(MODEL_ID, revision=MODEL_REVISION, torch_dtype=torch.float16).to(device)
        self.model.eval()

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 1024), dtype=np.float32)
        with self.torch.inference_mode():
            for i in range(0, len(texts), BATCH_SIZE):
                batch = texts[i : i + BATCH_SIZE]
                enc = self.tok(batch, padding=True, truncation=True, max_length=MAX_LENGTH, return_tensors="pt").to(self.device)
                cls = self.model(**enc).last_hidden_state[:, 0].float()
                cls = self.torch.nn.functional.normalize(cls, p=2, dim=1)
                out[i : i + len(batch)] = cls.cpu().numpy()
        return out


def title_vectors(embedder: Embedder, titles: list[str]) -> np.ndarray:
    """R-topic input: the title vector of each video (the same vector the H1 cosine uses); NaN rows for empty titles."""
    t = [clean_ws(x) for x in titles]
    out = np.full((len(t), 1024), np.nan, dtype=np.float32)
    idx = [i for i, x in enumerate(t) if x]
    if idx:
        out[idx] = embedder.embed([t[i] for i in idx])
    return out


def cos_title_h15(embedder: Embedder, titles: list[str], h15_nop: list[str]) -> np.ndarray:
    t = [clean_ws(x) for x in titles]
    h = [clean_ws(x) for x in h15_nop]
    ok = np.array([bool(a) and bool(b) for a, b in zip(t, h)])
    cos = np.full(len(t), np.nan, dtype=np.float64)
    idx = np.where(ok)[0]
    if idx.size:
        vt = embedder.embed([t[i] for i in idx])
        vh = embedder.embed([h[i] for i in idx])
        cos[idx] = np.sum(vt * vh, axis=1)
    return cos
