"""任务服务：创建任务并投递 Celery，状态从 Redis 读取。"""

import uuid
from datetime import datetime

from app.core.logging import get_logger
from app.services import task_store

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def create_task(goal: str) -> dict:
    task_id = uuid.uuid4().hex[:12]
    record = {
        "task_id": task_id,
        "goal": goal,
        "status": "pending",
        "steps": [],
        "plan": [],
        "final_report": "",
        "review_score": None,
        "revision_count": 0,
        "error": "",
        "created_at": _now(),
        "updated_at": _now(),
    }
    task_store.insert(record)

    # 投递到 Celery worker（延迟导入，避免无 broker 时影响模块导入）
    from app.workers.tasks import run_workflow_task

    run_workflow_task.delay(task_id, goal)
    logger.info("任务已创建并投递 Celery：%s", task_id)
    return record


def get_task(task_id: str) -> dict | None:
    return task_store.get(task_id)


def list_tasks() -> list[dict]:
    return task_store.list_tasks()


def resume_task(task_id: str, approved: bool, feedback: str) -> None:
    """人工决定后投递恢复任务到 Celery。"""
    from app.workers.tasks import resume_workflow_task

    resume_workflow_task.delay(task_id, approved, feedback)
    logger.info(
        "任务 %s 人工决定已投递：approved=%s", task_id, approved
    )
