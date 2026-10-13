"""文本切块测试。"""

from app.rag.knowledge_base import CHUNK_SIZE, chunk_text


def test_short_text_single_chunk():
    text = "这是一段较短的文本。\n它只有两个段落。"
    chunks = chunk_text(text)
    assert len(chunks) == 1
    assert "这是一段较短的文本" in chunks[0]


def test_long_text_multiple_chunks_respect_size():
    # 构造超长文本（多个长段落）
    paragraph = "混合检索是RAG系统的标准做法，" * 40
    text = "\n".join([paragraph] * 6)
    chunks = chunk_text(text)
    assert len(chunks) > 1
    # 硬切的块不超过块大小
    for c in chunks:
        assert len(c) <= CHUNK_SIZE + len("混合检索是RAG系统的标准做法，")


def test_empty_text():
    assert chunk_text("") == []
    assert chunk_text("\n\n   \n") == []
