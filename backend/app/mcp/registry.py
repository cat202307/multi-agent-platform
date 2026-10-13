"""工具注册中心：注册、查找、生成工具规格、统一执行与异常兜底。"""

from typing import Any

from app.core.logging import get_logger
from app.mcp.base_tool import BaseTool

logger = get_logger(__name__)


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            logger.warning("工具 %s 已存在，将被覆盖", tool.name)
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def specs(self, names: list[str] | None = None) -> list[dict]:
        selected = names or self.names()
        return [
            self._tools[n].openai_spec()
            for n in selected
            if n in self._tools
        ]

    def execute(self, name: str, arguments: dict[str, Any] | None) -> str:
        tool = self.get(name)
        if tool is None:
            return f"错误：工具 {name} 不存在。"
        try:
            result = tool.run(**(arguments or {}))
            return result if isinstance(result, str) else str(result)
        except TypeError as exc:
            logger.warning("工具 %s 参数错误：%s", name, exc)
            return f"工具 {name} 参数错误：{exc}"
        except Exception as exc:
            logger.exception("工具 %s 执行失败", name)
            return f"工具 {name} 执行失败：{exc}"


# 全局注册中心
registry = ToolRegistry()
