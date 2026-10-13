"""企业知识库：混合检索（向量 + BM25 关键词，RRF 融合）+ CrossEncoder 重排。

复用项目一已验证的方案，但做了精简（不再使用父子分块），
作为 Researcher 可调用的 knowledge_search 工具。
"""

import threading
import uuid
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.rag.embeddings import embed_batch, embed_text, rerank

logger = get_logger(__name__)

# 重依赖（chromadb/jieba/rank_bm25，会拉起 numpy）延迟到实例化时导入，
# 使纯 Web/Agent 层可在 Windows（SAC）下正常启动，RAG 层在 Docker 中运行。
chromadb = None
jieba = None
BM25Okapi = None

RRF_K = 60
CHUNK_SIZE = 400
CHUNK_OVERLAP = 60
CANDIDATE_K = 20


def tokenize(text: str) -> list[str]:
    global jieba
    if jieba is None:
        import jieba as _jieba
        jieba = _jieba
    return [t for t in jieba.lcut(text) if t.strip()]


def chunk_text(text: str) -> list[str]:
    """按段落聚合到约 CHUNK_SIZE 字，带重叠。"""
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paragraphs:
        if len(buf) + len(p) <= CHUNK_SIZE:
            buf = f"{buf}\n{p}" if buf else p
        else:
            if buf:
                chunks.append(buf)
            if len(p) <= CHUNK_SIZE:
                buf = p
            else:
                # 超长段落硬切
                for i in range(0, len(p), CHUNK_SIZE - CHUNK_OVERLAP):
                    chunks.append(p[i : i + CHUNK_SIZE])
                buf = ""
    if buf:
        chunks.append(buf)
    return chunks


class KnowledgeBase:
    def __init__(self):
        global chromadb, jieba, BM25Okapi
        import chromadb as _chromadb
        import jieba as _jieba
        from rank_bm25 import BM25Okapi as _BM25

        chromadb, jieba, BM25Okapi = _chromadb, _jieba, _BM25

        self._lock = threading.RLock()
        path = Path(settings.vector_db_dir)
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name="knowledge", metadata={"hnsw:space": "cosine"}
        )
        self._bm25: BM25Okapi | None = None
        self._rebuild_bm25()

    # ---- 索引 ----
    def add_document(self, name: str, text: str) -> dict:
        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("文档内容为空。")
        doc_id = uuid.uuid4().hex[:12]
        ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
        metadatas = [
            {"doc_id": doc_id, "name": name, "chunk_index": i}
            for i in range(len(chunks))
        ]
        embeddings = embed_batch(chunks)
        with self._lock:
            self._collection.add(
                ids=ids,
                documents=chunks,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            self._rebuild_bm25()
        logger.info("已索引文档 %s：%d 块", name, len(chunks))
        return {"doc_id": doc_id, "name": name, "chunks": len(chunks)}

    def list_documents(self) -> list[dict]:
        data = self._collection.get(include=["metadatas"])
        docs: dict[str, dict] = {}
        for meta in data.get("metadatas", []):
            docs[meta["doc_id"]] = {
                "doc_id": meta["doc_id"],
                "name": meta["name"],
                "chunks": docs.get(meta["doc_id"], {}).get("chunks", 0) + 1,
            }
        return list(docs.values())

    def _all_chunks(self) -> tuple[list[str], list[dict]]:
        data = self._collection.get(
            include=["documents", "metadatas"]
        )
        return list(data.get("documents", [])), list(
            data.get("metadatas", [])
        )

    def _rebuild_bm25(self) -> None:
        docs, _ = self._all_chunks()
        if docs:
            self._bm25 = BM25Okapi([tokenize(d) for d in docs])
        else:
            self._bm25 = None

    # ---- 检索 ----
    def _dense(self, query: str, k: int) -> dict[str, float]:
        res = self._collection.query(
            query_embeddings=[embed_text(query)],
            n_results=min(k, self._collection.count() or 1),
        )
        scores: dict[str, float] = {}
        ids = res.get("ids", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for cid, dist in zip(ids, dists):
            scores[cid] = 1.0 - float(dist)  # cosine 距离转相似度
        return scores

    def _keyword(self, query: str, k: int) -> dict[str, float]:
        if self._bm25 is None:
            return {}
        docs, metas = self._all_chunks()
        data = self._collection.get(include=[])
        ids = data["ids"]
        raw = self._bm25.get_scores(tokenize(query))
        ranked = sorted(
            range(len(raw)), key=lambda i: raw[i], reverse=True
        )[:k]
        max_score = raw[ranked[0]] if ranked and raw[ranked[0]] > 0 else 1
        return {
            ids[i]: float(raw[i]) / max_score for i in ranked if raw[i] > 0
        }

    @staticmethod
    def _rrf(rank_maps: list[dict[str, float]]) -> dict[str, float]:
        fused: dict[str, float] = {}
        for ranked in rank_maps:
            for rank, cid in enumerate(ranked):
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
        return fused

    def search(
        self, query: str, top_k: int = 5, source: str | None = None
    ) -> list[dict[str, Any]]:
        with self._lock:
            if self._collection.count() == 0:
                return []
            dense = self._dense(query, CANDIDATE_K)
            keyword = self._keyword(query, CANDIDATE_K)
            fused = self._rrf(
                [
                    dict(
                        sorted(
                            dense.items(),
                            key=lambda x: x[1],
                            reverse=True,
                        )
                    ),
                    dict(
                        sorted(
                            keyword.items(),
                            key=lambda x: x[1],
                            reverse=True,
                        )
                    ),
                ]
            )

            candidates = sorted(
                fused.items(), key=lambda x: x[1], reverse=True
            )[:CANDIDATE_K]
            cids = [c[0] for c in candidates]

            got = self._collection.get(ids=cids, include=["documents", "metadatas"])
            id_to_doc = dict(zip(got["ids"], got["documents"]))
            id_to_meta = dict(zip(got["ids"], got["metadatas"]))

            docs = [id_to_doc[c] for c in cids if c in id_to_doc]
            scores = rerank(query, docs)

            ranked = sorted(
                zip(
                    [c for c in cids if c in id_to_doc],
                    scores,
                ),
                key=lambda x: x[1],
                reverse=True,
            )[:top_k]

            return [
                {
                    "id": cid,
                    "score": round(score, 4),
                    "content": id_to_doc[cid],
                    "source": id_to_meta[cid].get("name", ""),
                }
                for cid, score in ranked
            ]


_kb: "KnowledgeBase | None" = None


def get_kb() -> "KnowledgeBase":
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
    return _kb
