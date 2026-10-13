"""MCP 客户端：发现外部 MCP 服务器的工具并注册进全局工具中心。

- 在后台线程中运行一个专用 asyncio 事件循环；
- 每个 MCP 服务器保持一条长连接（stdio / sse / streamable-http）；
- 发现到的工具被包装成 BaseTool，其 run() 通过事件循环远程调用。
"""

import asyncio
import json
import os
import threading
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.mcp.base_tool import BaseTool

logger = get_logger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]

# 允许传给 MCP 子进程的环境变量（默认不透传主机密钥 / API Key）
_SAFE_ENV_VARS = (
    "PATH",
    "HOME",
    "LANG",
    "LC_ALL",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "TEMP",
    "TMP",
    "TMPDIR",
    "PATHEXT",
    "PYTHONIOENCODING",
    "PYTHONUTF8",
)


def _safe_env(extra: dict | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in _SAFE_ENV_VARS}
    env.update(extra or {})
    return env


class McpTool(BaseTool):
    def __init__(self, client: "McpManager", server: str, tool: Any):
        schema = getattr(tool, "inputSchema", None) or {
            "type": "object",
            "properties": {},
        }
        super().__init__(
            name=tool.name,
            description=getattr(tool, "description", "") or tool.name,
            parameters=schema,
        )
        self._client = client
        self._server = server

    def run(self, **kwargs: Any) -> str:
        return self._client.call_tool(self._server, self.name, kwargs)


class _ServerState:
    def __init__(self):
        self.session: Any = None
        self.tools: list = []
        self.ready = threading.Event()
        self.stop = asyncio.Event()


class McpManager:
    def __init__(self, config_path: str | os.PathLike):
        self.config_path = Path(config_path)
        self._states: dict[str, _ServerState] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._started = False

    # ---- 事件循环 ----
    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is None:
            self._loop = asyncio.new_event_loop()

            def _run():
                asyncio.set_event_loop(self._loop)
                self._loop.run_forever()

            self._thread = threading.Thread(target=_run, daemon=True)
            self._thread.start()
        return self._loop

    def _submit(self, coro, timeout: float = 30):
        loop = self._ensure_loop()
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=timeout)

    # ---- 连接 ----
    def _load_config(self) -> list[dict]:
        if not self.config_path.exists():
            return []
        data = json.loads(self.config_path.read_text(encoding="utf-8"))
        return data.get("servers", [])

    def start(self) -> list[BaseTool]:
        """连接所有服务器并返回发现到的工具列表。"""
        if self._started:
            return self.discovered_tools()
        self._started = True
        self._ensure_loop()

        discovered: list[BaseTool] = []
        for cfg in self._load_config():
            name = cfg.get("name", "mcp")
            state = _ServerState()
            self._states[name] = state
            self._submit(self._serve(cfg, state), timeout=10)
            if state.ready.wait(timeout=20):
                for tool in state.tools:
                    discovered.append(McpTool(self, name, tool))
                logger.info(
                    "MCP 服务器 %s 已连接，发现 %d 个工具",
                    name,
                    len(state.tools),
                )
            else:
                logger.warning("MCP 服务器 %s 连接超时", name)
        return discovered

    async def _serve(self, cfg: dict, state: _ServerState) -> None:
        # 仅创建后台任务，立即返回，保持长连接
        asyncio.create_task(self._hold(cfg, state))

    async def _hold(self, cfg: dict, state: _ServerState) -> None:
        transport_cm = self._build_transport(cfg)
        try:
            async with transport_cm as (read, write):
                from mcp import ClientSession

                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    state.session = session
                    state.tools = result.tools
                    state.ready.set()
                    while not state.stop.is_set():
                        await asyncio.sleep(0.2)
        except Exception:
            logger.exception("MCP 服务器 %s 连接异常", cfg.get("name"))
            state.ready.set()

    def _build_transport(self, cfg: dict):
        stype = cfg.get("type", "stdio")
        if stype == "stdio":
            import sys
            from mcp import StdioServerParameters
            from mcp.client.stdio import stdio_client

            command = cfg["command"]
            # __PYTHON__ 用当前解释器，保证 Windows / Linux 均可启动
            if command == "__PYTHON__":
                command = sys.executable
            elif not os.path.isabs(command):
                command = str(_PROJECT_ROOT / command)

            args = []
            placeholders = {
                "__DEMO__": "demo_mcp_server.py",
                "__UTIL__": "utility_mcp_server.py",
            }
            for a in cfg.get("args", []):
                if a in placeholders:
                    args.append(
                        str(Path(__file__).with_name(placeholders[a]))
                    )
                else:
                    args.append(a)

            params = StdioServerParameters(
                command=command,
                args=args,
                env=_safe_env(cfg.get("env")),
            )
            # Celery prefork 会把 sys.stderr 替换为无 fileno() 的 LoggingProxy，
            # 导致子进程创建失败；优先用保留了真实 fd 的原始 stderr。
            errlog = sys.stderr
            for candidate in (getattr(sys, "__stderr__", None), sys.stderr):
                try:
                    if candidate is not None and candidate.fileno() is not None:
                        errlog = candidate
                        break
                except Exception:
                    continue
            return stdio_client(params, errlog=errlog)
        if stype == "sse":
            from mcp.client.sse import sse_client

            return sse_client(cfg["url"])
        if stype in ("http", "streamable-http"):
            from mcp.client.streamable_http import streamable_http_client

            return streamable_http_client(cfg["url"])
        raise ValueError(f"不支持的 MCP 传输类型：{stype}")

    # ---- 调用 ----
    def call_tool(self, server: str, name: str, arguments: dict) -> str:
        state = self._states.get(server)
        if state is None or state.session is None:
            return f"错误：MCP 服务器 {server} 未连接。"
        return self._submit(
            self._call(state, name, arguments), timeout=60
        )

    async def _call(self, state: _ServerState, name: str, arguments: dict) -> str:
        result = await state.session.call_tool(name, arguments)
        if getattr(result, "structuredContent", None):
            return json.dumps(result.structuredContent, ensure_ascii=False)
        texts = []
        for block in result.content:
            text = getattr(block, "text", None)
            if text:
                texts.append(text)
        return "\n".join(texts) or "（工具无文本返回）"

    def discovered_tools(self) -> list[BaseTool]:
        tools = []
        for name, state in self._states.items():
            tools.extend(
                McpTool(self, name, t) for t in state.tools
            )
        return tools
