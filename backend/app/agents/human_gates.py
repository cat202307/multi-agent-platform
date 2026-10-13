"""人机协同审批门节点（Human-in-the-Loop）。

- 计划审批门：Planner 之后，人工确认/驳回计划；
- 最终审批门：Reviewer 通过后，人工确认/驳回报告。

利用 LangGraph 的 interrupt() 暂停执行；resume 时由 Command(resume=decision)
把人工决定 {"approved": bool, "feedback": str} 传回。
"""

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from app.agents.state import AgentState
from app.core.logging import get_logger

logger = get_logger(__name__)


# ============================================================
# 计划审批门
# ============================================================
def plan_gate_node(state: AgentState, config: RunnableConfig) -> dict:
    payload = {
        "gate": "plan",
        "title": "计划审批",
        "goal": state.get("goal", ""),
        "plan": state.get("plan", []),
    }
    logger.info("计划审批门：等待人工确认")
    decision = interrupt(payload)

    approved = bool(decision.get("approved"))
    feedback = str(decision.get("feedback", "")).strip()
    on_step = (config.get("configurable") or {}).get("on_step")
    if on_step is not None:
        on_step(
            agent="planner",
            title="计划审批通过" if approved else "计划被驳回，重新规划",
            detail=feedback or ("确认通过" if approved else "请调整计划"),
        )
    return {
        "plan_approved": approved,
        "human_feedback": "" if approved else feedback,
    }


def route_after_plan_gate(state: AgentState) -> str:
    return "researcher" if state.get("plan_approved") else "planner"


# ============================================================
# 最终审批门
# ============================================================
def final_gate_node(state: AgentState, config: RunnableConfig) -> dict:
    payload = {
        "gate": "final",
        "title": "最终审批",
        "draft": state.get("draft", ""),
        "review_score": state.get("review_score"),
    }
    logger.info("最终审批门：等待人工确认")
    decision = interrupt(payload)

    approved = bool(decision.get("approved"))
    feedback = str(decision.get("feedback", "")).strip()
    on_step = (config.get("configurable") or {}).get("on_step")
    if on_step is not None:
        on_step(
            agent="reviewer",
            title="最终审批通过" if approved else "报告被驳回，重新撰写",
            detail=feedback or ("确认通过" if approved else "请修改报告"),
        )

    if approved:
        return {
            "final_approved": True,
            "final_report": state.get("draft", ""),
            "human_feedback": "",
        }
    # 驳回：清除已定稿标记，并把人工意见作为修改依据交给 Writer
    return {
        "final_approved": False,
        "final_report": "",
        "review_feedback": feedback or "请根据人工意见修改报告。",
        "human_feedback": feedback,
    }


def route_after_final_gate(state: AgentState) -> str:
    return "end" if state.get("final_approved") else "writer"
