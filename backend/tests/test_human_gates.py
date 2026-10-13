"""人机协同审批门路由测试（纯逻辑，不依赖 LLM）。"""

from app.agents.human_gates import (
    route_after_final_gate,
    route_after_plan_gate,
)


def test_plan_gate_approve_routes_to_researcher():
    assert route_after_plan_gate({"plan_approved": True}) == "researcher"


def test_plan_gate_reject_routes_to_planner():
    assert route_after_plan_gate({"plan_approved": False}) == "planner"
    assert route_after_plan_gate({}) == "planner"


def test_final_gate_approve_routes_to_end():
    assert route_after_final_gate({"final_approved": True}) == "end"


def test_final_gate_reject_routes_to_writer():
    assert route_after_final_gate({"final_approved": False}) == "writer"
    assert route_after_final_gate({}) == "writer"
