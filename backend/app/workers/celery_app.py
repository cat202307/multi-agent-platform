"""Celery 应用配置。"""

from pathlib import Path

from celery import Celery
from celery.signals import worker_process_init

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("app.worker")

celery_app = Celery(
    "multi_agent_platform",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_track_started=True,
    result_expires=86400,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


# worker 是独立进程，不运行 FastAPI lifespan，需在子进程启动时注册全部工具
@worker_process_init.connect
def _register_worker_tools(**_kwargs) -> None:
    from app.mcp.builtin_tools import register_builtin_tools
    from app.mcp.mcp_connector import McpManager
    from app.mcp.registry import registry

    builtin = register_builtin_tools()
    logger.info("Worker 内置工具已注册：%s", builtin)

    servers_config = Path(__file__).resolve().parents[1] / "mcp" / "servers.json"
    try:
        manager = McpManager(servers_config)
        discovered = manager.start()
        for tool in discovered:
            registry.register(tool)
        logger.info("Worker MCP 工具已注册：%s", [t.name for t in discovered])
    except Exception:
        logger.exception("Worker MCP 初始化失败（不影响内置工具）")
