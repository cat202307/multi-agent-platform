"""工具抽象层：统一内置工具与 MCP 外部工具的接口。"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BaseTool:
    name: str
    description: str
    # 入参 JSON Schema（function.parameters）
    parameters: dict[str, Any] = field(
        default_factory=lambda: {"type": "object", "properties": {}}
    )

    def run(self, **kwargs: Any) -> str:
        """执行工具，返回字符串结果（将作为 tool 结果喂回模型）。"""
        raise NotImplementedError

    def openai_spec(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
