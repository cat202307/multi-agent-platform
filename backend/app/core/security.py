"""安全中间件：API Key 鉴权 + 基于 Redis 的固定窗口限流（跨 worker 共享）。

- 仅对 /api 前缀生效；/health、/docs、/openapi.json 等公开路径放行。
- API_KEY 未配置时不启用鉴权（本地开发）。
- 限流按客户端 IP 计数，状态存 Redis，多进程 / 多 worker 一致。
"""

import json
import time

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_PUBLIC_PATHS = (
    "/health",
    "/docs",
    "/openapi.json",
    "/redoc",
)


def _client_ip(scope: dict) -> str:
    headers = dict(scope.get("headers", []))
    forwarded = headers.get(b"x-forwarded-for", b"").decode()
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


def _is_rate_limited(ip: str, limit: int) -> bool:
    """Redis 固定窗口限流；返回 True 表示已超限。"""
    from app.core.redis_client import get_redis

    window = 60
    bucket = f"map:ratelimit:{ip}:{int(time.time() // window)}"
    try:
        r = get_redis()
        count = r.incr(bucket)
        if count == 1:
            r.expire(bucket, window)
        return count > limit
    except Exception:
        # 限流组件异常时不应阻断正常服务
        logger.exception("限流器异常，放行本次请求")
        return False


async def _json_response(send, status_code: int, message: str) -> None:
    body = json.dumps(
        {"code": status_code, "message": message}, ensure_ascii=False
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [(b"content-type", b"application/json; charset=utf-8")],
        }
    )
    await send({"type": "http.response.body", "body": body})


class SecurityMiddleware:
    """ASGI 中间件：限流 → 鉴权。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        # 公开路径（非 /api）直接放行
        if not path.startswith(settings.api_v1_prefix) or any(
            path.startswith(p) for p in _PUBLIC_PATHS
        ):
            await self.app(scope, receive, send)
            return

        ip = _client_ip(scope)

        # 限流
        if _is_rate_limited(ip, settings.rate_limit_per_minute):
            logger.warning("触发限流：ip=%s path=%s", ip, path)
            await _json_response(
                send, 429, "请求过于频繁，请稍后再试。"
            )
            return

        # 鉴权（仅配置了 API_KEY 时）
        if settings.api_key:
            headers = dict(scope.get("headers", []))
            provided = headers.get(b"x-api-key", b"").decode()
            # EventSource 无法自定义头，允许通过 ?api_key= 传递
            if not provided:
                qs = scope.get("query_string", b"").decode()
                for pair in qs.split("&"):
                    if pair.startswith("api_key="):
                        from urllib.parse import unquote

                        provided = unquote(pair.split("=", 1)[1])
            if provided != settings.api_key:
                logger.warning("鉴权失败：ip=%s path=%s", ip, path)
                await _json_response(
                    send, 401, "缺少或无效的 API Key。"
                )
                return

        await self.app(scope, receive, send)
