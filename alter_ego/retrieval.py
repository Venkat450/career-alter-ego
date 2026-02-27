import json
import os
from typing import Any, Dict, List, Tuple

import faiss
import numpy as np
from openai import OpenAI

from .config import Settings
from .schemas import DocumentChunk


class VectorRetriever:
    def __init__(self, settings: Settings, client: OpenAI):
        self.settings = settings
        self.client = client
        self.index: faiss.Index | None = None
        self.meta: List[Dict[str, Any]] = []

    def embed_texts(self, texts: List[str], batch_size: int = 64) -> np.ndarray:
        vectors: List[List[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            resp = self.client.embeddings.create(model=self.settings.embedding_model, input=batch)
            vectors.extend([d.embedding for d in resp.data])

        arr = np.array(vectors, dtype="float32")
        faiss.normalize_L2(arr)
        return arr

    def embed_query(self, query: str) -> np.ndarray:
        resp = self.client.embeddings.create(model=self.settings.embedding_model, input=[query])
        q = np.array([resp.data[0].embedding], dtype="float32")
        faiss.normalize_L2(q)
        return q

    def build_and_save(self, chunks: List[DocumentChunk]) -> Tuple[faiss.Index, List[Dict[str, Any]]]:
        texts = [c.text for c in chunks]
        vecs = self.embed_texts(texts)

        dim = vecs.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(vecs)

        meta: List[Dict[str, Any]] = []
        for c in chunks:
            meta.append(
                {
                    "chunk_id": c.chunk_id,
                    "source_type": c.source_type,
                    "file_name": c.file_name,
                    "meta": c.meta,
                    "text": c.text,
                }
            )

        os.makedirs(self.settings.vector_store_dir, exist_ok=True)
        faiss.write_index(index, self.settings.index_path)
        with open(self.settings.metadata_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        self.index = index
        self.meta = meta
        return index, meta

    def load(self) -> None:
        self.index = faiss.read_index(self.settings.index_path)
        with open(self.settings.metadata_path, "r", encoding="utf-8") as f:
            self.meta = json.load(f)

    def search(self, query: str, k: int = 6) -> List[Dict[str, Any]]:
        if self.index is None:
            self.load()
        assert self.index is not None

        q = self.embed_query(query)
        scores, ids = self.index.search(q, k)

        results: List[Dict[str, Any]] = []
        for score, idx in zip(scores[0], ids[0]):
            if idx == -1:
                continue
            item = self.meta[idx]
            results.append(
                {
                    "score": float(score),
                    "chunk_id": item["chunk_id"],
                    "source_type": item["source_type"],
                    "file_name": item["file_name"],
                    "section": item.get("meta", {}).get("section"),
                    "text": item["text"],
                }
            )
        return results

    @staticmethod
    def build_context(results: List[Dict[str, Any]], max_chars: int = 12000) -> str:
        context_parts: List[str] = []
        total = 0
        for i, r in enumerate(results, start=1):
            header = (
                f"[{i}] source_type={r['source_type']} | file={r['file_name']} | "
                f"section={r.get('section')} | score={r['score']:.4f}"
            )
            block = header + "\n" + r["text"].strip()
            if total + len(block) > max_chars:
                break
            context_parts.append(block)
            total += len(block)
        return "\n\n---\n\n".join(context_parts)

    @staticmethod
    def mmr_select(q_vec: np.ndarray, doc_vecs: np.ndarray, k: int, lambda_mult: float = 0.7) -> List[int]:
        n = doc_vecs.shape[0]
        if n == 0:
            return []

        rel = doc_vecs @ q_vec
        selected: List[int] = []
        candidate_idxs = list(range(n))

        first = int(np.argmax(rel))
        selected.append(first)
        candidate_idxs.remove(first)

        while len(selected) < min(k, n) and candidate_idxs:
            best_idx = None
            best_score = -1e9

            for idx in candidate_idxs:
                div = max((doc_vecs[idx] @ doc_vecs[s]) for s in selected)
                mmr_score = lambda_mult * rel[idx] - (1 - lambda_mult) * div
                if mmr_score > best_score:
                    best_score = mmr_score
                    best_idx = idx

            assert best_idx is not None
            selected.append(best_idx)
            candidate_idxs.remove(best_idx)

        return selected

    def retrieve_mmr(
        self,
        query: str,
        k: int = 6,
        fetch_k: int = 25,
        threshold: float = 0.55,
        lambda_mult: float = 0.7,
    ) -> List[Dict[str, Any]]:
        if self.index is None:
            self.load()
        assert self.index is not None

        q = self.embed_query(query)
        q_vec = q[0]
        scores, ids = self.index.search(q, fetch_k)

        cand: List[Dict[str, Any]] = []
        cand_vecs: List[np.ndarray] = []
        for score, idx in zip(scores[0], ids[0]):
            if idx == -1:
                continue
            score = float(score)
            if score < threshold:
                continue
            item = self.meta[idx]
            cand.append(
                {
                    "score": score,
                    "idx": int(idx),
                    "chunk_id": item["chunk_id"],
                    "source_type": item["source_type"],
                    "file_name": item["file_name"],
                    "section": item.get("meta", {}).get("section"),
                    "text": item["text"],
                    "meta": item.get("meta", {}),
                }
            )
            v = np.array(self.index.reconstruct(int(idx)), dtype="float32")
            cand_vecs.append(v)

        if not cand:
            return []

        doc_vecs = np.vstack(cand_vecs)
        faiss.normalize_L2(doc_vecs)

        selected_local_idxs = self.mmr_select(q_vec, doc_vecs, k=k, lambda_mult=lambda_mult)
        results = [cand[i] for i in selected_local_idxs]
        results.sort(key=lambda x: x["score"], reverse=True)
        return results

