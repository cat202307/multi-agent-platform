"""LangGraph 工作流：Planner →（计划审批）→ Researcher → Analyst → Writer →
Reviewer →（最终审批）→ END。审批门由 enable_human_in_loop 开关控制。"""

from typing import Any, Callable

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from app.agents.human_gates import (
    final_gate_node,
    plan_gate_node,
    route_after_final_gate,
    route_after_plan_gate,
)
from app.agents.planner import planner_node
from app.agents.specialists import (
    analyst_node,
    researcher_node,
    route_after_review,
    reviewer_node,
    writer_node,
)
from app.agents.state import AgentState
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _make_checkpointer():
    """优先 Redis 共享检查点（多进程/重启可恢复），不可用时降级内存。"""
    if settings.enable_redis_checkpoint:
        try:
            from langgraph.checkpoint.redis import RedisSaver

            saver = RedisSaver(redis_url=settings.redis_url)
            saver.setup()  # 幂等：创建索引
            logger.info("工作流使用 Redis 共享检查点：%s", settings.redis_url)
            return saver
        except Exception:
            logger.exception("Redis 检查点不可用，降级为内存检查点（暂停/恢复不跨进程）")
    return MemorySaver()


def build_workflow():
    builder = StateGraph(AgentState)

    builder.add_node("planner", planner_node)
    builder.add_node("plan_gate", plan_gate_node)
    builder.add_node("researcher", researcher_node)
    builder.add_node("analyst", analyst_node)
    builder.add_node("writer", writer_node)
    builder.add_node("reviewer", reviewer_node)
    builder.add_node("final_gate", final_gate_node)

    builder.add_edge(START, "planner")

    if settings.enable_human_in_loop:
        builder.add_edge("planner", "plan_gate")
        builder.add_conditional_edges(
            "plan_gate",
            route_after_plan_gate,
            {"researcher": "researcher", "planner": "planner"},
        )
    else:
        builder.add_edge("planner", "researcher")

    builder.add_edge("researcher", "analyst")
    builder.add_edge("analyst", "writer")
    builder.add_edge("writer", "reviewer")

    if settings.enable_human_in_loop:
        builder.add_conditional_edges(
            "reviewer",
            route_after_review,
            {"revise": "writer", "accept": "final_gate"},
        )
        builder.add_conditional_edges(
            "final_gate",
            route_after_final_gate,
            {"end": END, "writer": "writer"},
        )
    else:
        builder.add_conditional_edges(
            "reviewer",
            route_after_review,
            {"revise": "writer", "accept": END},
        )

    return builder.compile(checkpointer=_make_checkpointer())


workflow = build_workflow()


def _config(task_id: str, on_step: Callable[..., None] | None) -> dict:
    return {"configurable": {"thread_id": task_id, "on_step": on_step}}


def _pause_info(config: dict) -> dict | None:
    """若图当前停在审批门，返回该门的 payload。

    优先读取 interrupt 自带的载荷；但部分 RedisSaver 版本
    （如 langgraph-checkpoint-redis 0.5.x）不持久化 task.interrupts，
    此时回退为通过检查点的 next 节点判断停在哪道门，并从当前状态重建
    门数据（恢复本身不受影响）。
    """
    snapshot = workflow.get_state(config)
    for task in snapshot.tasks:
        for intr in task.interrupts:
            return intr.value

    values = snapshot.values or {}
    nxt = snapshot.next or ()
    if "plan_gate" in nxt:
        return {
            "gate": "plan",
            "title": "计划审批",
            "goal": values.get("goal", ""),
            "plan": values.get("plan", []),
        }
    if "final_gate" in nxt:
        return {
            "gate": "final",
            "title": "最终审批",
            "draft": values.get("draft", ""),
            "review_score": values.get("review_score"),
        }
    return None


def checkpoint_exists(task_id: str) -> bool:
    """判断该任务是否仍保有可恢复的检查点。

    人机协同的 resume 是另起 Celery 任务、可能落在不同 worker 进程；
    若检查点降级到内存（MemorySaver）或被清理，get_state 会返回空状态，
    此时若强行恢复会从规划节点重跑并因缺少 goal 而抛 KeyError。
    """
    config = _config(task_id, None)
    snapshot = workflow.get_state(config)
    if snapshot.values or snapshot.next:
        return True
    return False


def _build_result(state_values: dict, config: dict) -> dict[str, Any]:
    result = dict(state_values)
    pause = _pause_info(config)
    if pause is not None:
        result.update(
            awaiting_human=True,
            gate=pause.get("gate"),
            gate_payload=pause,
        )
        return result
    if not result.get("final_report"):
        result["final_report"] = result.get("draft", "")
    return result


def run_workflow(
    goal: str,
    task_id: str,
    on_step: Callable[..., None] | None = None,
) -> dict[str, Any]:
    """同步执行一次完整工作流；若中途需要人工审批则返回 awaiting_human。"""
    config = _config(task_id, on_step)
    initial: AgentState = {
        "task_id": task_id,
        "goal": goal,
        "steps": [],
        "revision_count": 0,
    }

    final_state = workflow.invoke(initial, config=config)
    result = _build_result(final_state, config)

    if result.get("awaiting_human"):
        logger.info(
            "工作流暂停等待人工 | task=%s | gate=%s",
            task_id,
            result.get("gate"),
        )
    else:
        logger.info(
            "工作流结束 | task=%s | revisions=%d | score=%s",
            task_id,
            result.get("revision_count", 0),
            result.get("review_score"),
        )
    return result


def resume_workflow(
    task_id: str,
    decision: dict,
    on_step: Callable[..., None] | None = None,
) -> dict[str, Any]:
    """人工决定后恢复工作流；decision={"approved": bool, "feedback": str}。"""
    config = _config(task_id, on_step)
    final_state = workflow.invoke(Command(resume=decision), config=config)
    result = _build_result(final_state, config)

    if result.get("awaiting_human"):
        logger.info(
            "工作流恢复后再次等待人工 | task=%s | gate=%s",
            task_id,
            result.get("gate"),
        )
    else:
        logger.info(
            "工作流恢复后结束 | task=%s | revisions=%d | score=%s",
            task_id,
            result.get("revision_count", 0),
            result.get("review_score"),
        )
    return result
