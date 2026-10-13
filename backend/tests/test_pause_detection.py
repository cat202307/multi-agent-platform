"""审批门暂停检测回归测试。

兼容 langgraph-checkpoint-redis 0.5.x：该版本不持久化 task.interrupts，
_pause_info 需回退为通过检查点 next 节点判断停在哪道审批门。
"""

from types import SimpleNamespace

from app.agents import graph


def _snap(next_nodes, values, interrupt_payload=None):
    task = SimpleNamespace(
        name=next_nodes[0] if next_nodes else "__end__",
        interrupts=(
            [SimpleNamespace(value=interrupt_payload)] if interrupt_payload else []
        ),
    )
    return SimpleNamespace(next=tuple(next_nodes), values=values, tasks=[task])


def _cfg():
    return {"configurable": {"thread_id": "x"}}


def test_pause_reads_interrupt_payload_when_present(monkeypatch):
    payload = {"gate": "plan", "plan": [1, 2]}
    monkeypatch.setattr(
        graph.workflow,
        "get_state",
        lambda cfg: _snap(["plan_gate"], {"plan": [1]}, interrupt_payload=payload),
    )
    assert graph._pause_info(_cfg()) == payload


def test_plan_gate_fallback_when_interrupts_empty(monkeypatch):
    values = {"goal": "中文目标", "plan": [{"id": 1}]}
    monkeypatch.setattr(
        graph.workflow, "get_state", lambda cfg: _snap(["plan_gate"], values)
    )
    info = graph._pause_info(_cfg())
    assert info is not None
    assert info["gate"] == "plan"
    assert info["goal"] == "中文目标"
    assert info["plan"] == [{"id": 1}]


def test_final_gate_fallback_when_interrupts_empty(monkeypatch):
    values = {"draft": "最终报告", "review_score": 90}
    monkeypatch.setattr(
        graph.workflow, "get_state", lambda cfg: _snap(["final_gate"], values)
    )
    info = graph._pause_info(_cfg())
    assert info is not None
    assert info["gate"] == "final"
    assert info["draft"] == "最终报告"
    assert info["review_score"] == 90


def test_no_pause_when_finished(monkeypatch):
    monkeypatch.setattr(
        graph.workflow,
        "get_state",
        lambda cfg: _snap([], {"final_report": "done"}),
    )
    assert graph._pause_info(_cfg()) is None
