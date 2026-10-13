"""FastAPI 应用入口。"""

import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    agents,
    documents,
    health,
    metrics,
    tasks,
    tools,
)
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.logging import get_logger

logger = get_logger("app.startup")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1) 注册内置工具（知识库检索 / 长期记忆）
    from app.mcp.builtin_tools import register_builtin_tools

    builtin = register_builtin_tools()
    logger.info("内置工具已注册：%s", builtin)

    # 2) 连接 MCP 服务器，发现并注册外部工具
    from app.mcp.mcp_connector import McpManager
    from app.mcp.registry import registry

    servers_config = Path(__file__).resolve().parents[0] / "mcp" / "servers.json"
    mcp_manager = McpManager(servers_config)
    try:
        discovered = mcp_manager.start()
        for tool in discovered:
            registry.register(tool)
        logger.info("MCP 工具已注册：%s", [t.name for t in discovered])
    except Exception:
        logger.exception("MCP 初始化失败（不影响其他功能）")

    app.state.start_time = time.time()
    logger.info("应用启动完成 | model=%s", settings.deepseek_model)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        description="多Agent协作与工作流编排平台（MCP + 异步任务 + 评测可观测）",
    )

    # 安全中间件（限流 + API Key）；CORS 需在最外层，故先添加安全层
    from app.core.security import SecurityMiddleware

    app.add_middleware(SecurityMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        logger.warning("业务异常：%s（%s）", exc.message, exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.status_code, "message": exc.message},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception):
        logger.exception("未处理异常：%s", exc)
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": "服务器内部错误。"},
        )

    app.include_router(health.router, tags=["health"])
    app.include_router(tasks.router, prefix=settings.api_v1_prefix)
    app.include_router(agents.router, prefix=settings.api_v1_prefix)
    app.include_router(documents.router, prefix=settings.api_v1_prefix)
    app.include_router(tools.router, prefix=settings.api_v1_prefix)
    app.include_router(metrics.router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
