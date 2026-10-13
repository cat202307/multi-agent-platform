"""RRF 倒数排名融合测试。"""

from app.rag.knowledge_base import RRF_K, KnowledgeBase


def test_rrf_single_ranking():
    fused = KnowledgeBase._rrf([{"a": 1.0, "b": 0.9, "c": 0.8}])
    # 排名越靠前分数越高
    assert fused["a"] > fused["b"] > fused["c"]
    assert fused["a"] == 1.0 / (RRF_K + 1)


def test_rrf_consensus_ranks_higher():
    # a 在两路都排第一；b 只在一路排第一
    m1 = {"a": 1.0, "b": 0.9}
    m2 = {"a": 1.0, "c": 0.8}
    fused = KnowledgeBase._rrf([m1, m2])
    assert fused["a"] > fused["b"]
    assert fused["a"] > fused["c"]


def test_rrf_empty():
    assert KnowledgeBase._rrf([]) == {}
