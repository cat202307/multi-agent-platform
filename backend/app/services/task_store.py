"""任务状态存储（Redis）与进度事件发布，供 API 与 Celery worker 共享。"""

import json
from datetime import datetime
from typing import Any

from app.core.redis_client import get_redis

_TASK_PREFIX = "map:task:"
_IDS_KEY = "map:task:ids"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _key(task_id: str) -> str:
    return f"{_TASK_PREFIX}{task_id}"


def channel(task_id: str) -> str:
    return f"{_key(task_id)}:events"


def insert(record: dict[str, Any]) -> None:
    r = get_redis()
    r.set(_key(record["task_id"]), json.dumps(record, ensure_ascii=False))
    r.lpush(_IDS_KEY, record["task_id"])


def update(task_id: str, **fields: Any) -> dict[str, Any]:
    r = get_redis()
    record = get(task_id)
    if record is None:
        raise KeyError(task_id)
    record.update(fields)
    record["updated_at"] = _now()
    r.set(_key(task_id), json.dumps(record, ensure_ascii=False))
    return record


def get(task_id: str) -> dict[str, Any] | None:
    raw = get_redis().get(_key(task_id))
    return json.loads(raw) if raw else None


def list_tasks(limit: int = 100) -> list[dict[str, Any]]:
    r = get_redis()
    ids = r.lrange(_IDS_KEY, 0, limit - 1)
    if not ids:
        return []
    raws = r.mget([_key(i) for i in ids])
    return [json.loads(x) for x in raws if x]


def publish(task_id: str, event: dict[str, Any]) -> None:
    get_redis().publish(channel(task_id), json.dumps(event, ensure_ascii=False))
