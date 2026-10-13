"""本地嵌入与重排模型（懒加载，供知识库与长期记忆共用）。"""

from functools import lru_cache

from app.core.logging import get_logger

logger = get_logger(__name__)

EMBED_MODEL = "BAAI/bge-m3"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"


@lru_cache(maxsize=1)
def get_embedder():
    logger.info("加载嵌入模型 %s", EMBED_MODEL)
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=1)
def get_reranker():
    logger.info("加载重排模型 %s", RERANK_MODEL)
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANK_MODEL)


def embed_text(text: str) -> list[float]:
    return get_embedder().encode(text, normalize_embeddings=True).tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    return get_embedder().encode(
        texts, normalize_embeddings=True
    ).tolist()


def rerank(query: str, documents: list[str]) -> list[float]:
    if not documents:
        return []
    pairs = [[query, doc] for doc in documents]
    scores = get_reranker().predict(pairs)
    return [float(s) for s in scores]
