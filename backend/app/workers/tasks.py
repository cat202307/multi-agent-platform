"""Celery 任务：在 worker 中执行多 Agent 工作流，并把进度写入 Redis / 发布事件。

支持人机协同：
- 工作流在审批门暂停时，任务置为 waiting_human 并结束当前 Celery 任务；
- 人工决定后由 resume_workflow_task 恢复执行。
"""

from datetime import datetime

from app.core.logging import get_logger
from app.services import task_store
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _make_on_step(task_id: str):
    def on_step(agent: str, title: str, detail: str) -> None:
        step = {
            "agent": agent,
            "title": title,
            "detail": detail,
            "time": _now(),
        }
        record = task_store.get(task_id)
        steps = record.get("steps", [])
        steps.append(step)
        task_store.update(task_id, steps=steps, status="running")
        task_store.publish(task_id, {"type": "step", "data": step})

    return on_step


def _apply_waiting(task_id: str, final: dict) -> dict:
    """工作流暂停等待人工：更新状态并返回。"""
    gate = final.get("gate")
    updates: dict = {
        "status": "waiting_human",
        "gate": gate,
        "gate_payload": final.get("gate_payload", {}),
    }
    if gate == "plan":
        updates["plan"] = final.get("plan", [])
    task_store.update(task_id, **updates)
    task_store.publish(task_id, {"type": "waiting_human", "gate": gate})
    return {"status": "waiting_human", "gate": gate}


def _apply_success(task_id: str, final: dict) -> dict:
    result = {
        "status": "succeeded",
        "plan": final.get("plan", []),
        "final_report": final.get("final_report", ""),
        "review_score": final.get("review_score"),
        "revision_count": final.get("revision_count", 0),
        "gate": "",
        "gate_payload": {},
    }
    task_store.update(task_id, **result)
    task_store.publish(
        task_id,
        {"type": "completed", "review_score": result["review_score"]},
    )
    return result


@celery_app.task(name="workflow.run", bind=True)
def run_workflow_task(self, task_id: str, goal: str) -> dict:
    task_store.update(task_id, status="running")
    task_store.publish(task_id, {"type": "status", "status": "running"})

    try:
        from app.agents.graph import run_workflow

        final = run_workflow(goal, task_id, on_step=_make_on_step(task_id))
        if final.get("awaiting_human"):
            logger.info("任务 %s 等待人工审批（gate=%s）", task_id, final.get("gate"))
            return _apply_waiting(task_id, final)
        return _apply_success(task_id, final)

    except Exception as exc:
        logger.exception("工作流任务失败：%s", task_id)
        task_store.update(task_id, status="failed", error=str(exc))
        task_store.publish(task_id, {"type": "failed", "error": str(exc)})
        raise


@celery_app.task(name="workflow.resume", bind=True)
def resume_workflow_task(self, task_id: str, approved: bool, feedback: str) -> dict:
    record = task_store.get(task_id)
    if record is None:
        raise KeyError(task_id)

    task_store.update(task_id, status="running", gate="", gate_payload={})
    task_store.publish(task_id, {"type": "status", "status": "running"})

    try:
        from app.agents.graph import resume_workflow, checkpoint_exists

        if not checkpoint_exists(task_id):
            err = "任务工作流状态已丢失（服务重启或检查点不可用），无法恢复，请重新创建任务。"
            logger.error("任务 %s 恢复失败：%s", task_id, err)
            task_store.update(
                task_id,
                status="failed",
                gate="",
                gate_payload={},
                error=err,
            )
            task_store.publish(task_id, {"type": "failed", "error": err})
            return {"status": "failed", "error": err}

        decision = {"approved": bool(approved), "feedback": feedback or ""}
        final = resume_workflow(
            task_id, decision, on_step=_make_on_step(task_id)
        )
        if final.get("awaiting_human"):
            logger.info(
                "任务 %s 恢复后再次等待人工（gate=%s）",
                task_id,
                final.get("gate"),
            )
            return _apply_waiting(task_id, final)
        return _apply_success(task_id, final)

    except Exception as exc:
        logger.exception("工作流恢复任务失败：%s", task_id)
        task_store.update(task_id, status="failed", error=str(exc))
        task_store.publish(task_id, {"type": "failed", "error": str(exc)})
        raise
