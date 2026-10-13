"""工具注册中心测试。"""

from dataclasses import dataclass

from app.mcp.base_tool import BaseTool
from app.mcp.registry import ToolRegistry


@dataclass
class EchoTool(BaseTool):
    def run(self, text: str = "") -> str:
        return f"echo:{text}"


def _tool():
    return EchoTool(
        name="echo",
        description="回显输入",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string"}},
        },
    )


def test_register_and_get():
    reg = ToolRegistry()
    reg.register(_tool())
    assert reg.get("echo") is not None
    assert reg.names() == ["echo"]


def test_specs_shape():
    reg = ToolRegistry()
    reg.register(_tool())
    spec = reg.specs()[0]
    assert spec["type"] == "function"
    assert spec["function"]["name"] == "echo"


def test_execute():
    reg = ToolRegistry()
    reg.register(_tool())
    assert reg.execute("echo", {"text": "hi"}) == "echo:hi"
