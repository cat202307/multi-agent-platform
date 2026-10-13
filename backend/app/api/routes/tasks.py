"""任务接口：提交目标、查询进度、SSE 实时进度流。"""

import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.task import TaskCreateRequest, TaskResumeRequest
from app.services import task_service, task_store

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("")
def create_task(request: TaskCreateRequest) -> dict:
    goal = request.goal.strip()
    if not goal:
        raise HTTPException(status_code=400, detail="任务目标不能为空。")
    task = task_service.create_task(goal)
    return {"code": 200, "message": "任务已创建", "data": task}


@router.get("")
def list_tasks() -> dict:
    return {"code": 200, "data": task_service.list_tasks()}


@router.post("/{task_id}/resume")
def resume_task(task_id: str, request: TaskResumeRequest) -> dict:
    task = task_service.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在。")
    if task.get("status") != "waiting_human":
        raise HTTPException(
            status_code=400, detail="当前任务不在等待人工审批状态。"
        )
    if not request.approved and not request.feedback.strip():
        raise HTTPException(status_code=400, detail="驳回时请填写修改意见。")
    task_service.resume_task(
        task_id, request.approved, request.feedback.strip()
    )
    return {"code": 200, "message": "已提交人工决定"}


@router.get("/{task_id}/stream")
def stream_task(task_id: str):
    if task_service.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="任务不存在。")

    def event_stream():
        from app.core.redis_client import get_redis

        r = get_redis()
        record = task_service.get_task(task_id)
        yield f"event: snapshot\ndata: {json.dumps(record, ensure_ascii=False)}\n\n"

        pubsub = r.pubsub()
        pubsub.subscribe(task_store.channel(task_id))
        last_heartbeat = time.time()
        try:
            while True:
                msg = pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if msg and msg.get("type") == "message":
                    raw = msg["data"]
                    yield f"event: progress\ndata: {raw}\n\n"
                    evt = json.loads(raw)
                    if evt.get("type") == "waiting_human":
                        waiting = task_service.get_task(task_id)
                        yield (
                            "event: snapshot\n"
                            f"data: {json.dumps(waiting, ensure_ascii=False)}\n\n"
                        )
                    elif evt.get("type") in ("completed", "failed"):
                        final = task_service.get_task(task_id)
                        yield (
                            "event: snapshot\n"
                            f"data: {json.dumps(final, ensure_ascii=False)}\n\n"
                        )
                        break
                if time.time() - last_heartbeat > 15:
                    yield ": heartbeat\n\n"
                    last_heartbeat = time.time()
        finally:
            pubsub.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{task_id}")
def get_task(task_id: str) -> dict:
    task = task_service.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在。")
    return {"code": 200, "data": task}
