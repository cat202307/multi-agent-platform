"""演示用 MCP 服务器（stdio）：提供 时间查询 与 安全数学计算 两个工具。

被打包进后端镜像 / 包内，MCP 客户端通过当前解释器（sys.executable）
启动本文件，端到端验证 MCP 工具发现与调用。
"""

import ast
import datetime
import operator

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("demo-tools")

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.FloorDiv: operator.floordiv,
}


def _safe_eval(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("只允许数字常量")
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("不支持的表达式")


@mcp.tool()
def current_time() -> str:
    """获取当前的日期与时间（格式 YYYY-MM-DD HH:MM:SS）。"""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@mcp.tool()
def calculate(expression: str) -> str:
    """计算一个数学表达式，只支持四则运算与括号，例如 "(1+2)*3"。"""
    tree = ast.parse(expression, mode="eval")
    result = _safe_eval(tree.body)
    return f"{expression} = {result}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
