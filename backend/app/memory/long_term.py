"""长期记忆：跨任务持久化的向量记忆，按语义召回历史经验 / 结论。"""

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.rag.embeddings import embed_text

logger = get_logger(__name__)


class LongTermMemory:
    def __init__(self):
        import chromadb

        path = Path(settings.vector_db_dir)
        path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(path))
        self._collection = client.get_or_create_collection(
            name="long_term_memory", metadata={"hnsw:space": "cosine"}
        )

    def save(self, content: str, kind: str = "insight", **meta) -> str:
        mem_id = uuid.uuid4().hex[:12]
        metadata = {
            "kind": kind,
            "time": datetime.now().isoformat(timespec="seconds"),
            **{k: str(v) for k, v in meta.items()},
        }
        self._collection.add(
            ids=[mem_id],
            documents=[content],
            embeddings=[embed_text(content)],
            metadatas=[metadata],
        )
        return mem_id

    def recall(
        self, query: str, top_k: int | None = None
    ) -> list[dict[str, Any]]:
        if self._collection.count() == 0:
            return []
        k = top_k or settings.long_term_top_k
        res = self._collection.query(
            query_embeddings=[embed_text(query)],
            n_results=min(k, self._collection.count()),
        )
        results = []
        for cid, doc, meta, dist in zip(
            res["ids"][0],
            res["documents"][0],
            res["metadatas"][0],
            res["distances"][0],
        ):
            results.append(
                {
                    "id": cid,
                    "content": doc,
                    "metadata": meta,
                    "score": round(1.0 - float(dist), 4),
                }
            )
        return results

    def count(self) -> int:
        return self._collection.count()
