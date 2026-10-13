"""演示 MCP 服务器安全求值测试。"""

import ast

import pytest

from app.mcp.demo_mcp_server import _safe_eval


def _eval(expr):
    return _safe_eval(ast.parse(expr, mode="eval").body)


def test_arithmetic():
    assert _eval("1+2*3") == 7
    assert _eval("(1+2)*3") == 9
    assert _eval("10/4") == 2.5
    assert _eval("-5+2") == -3


def test_reject_string_constant():
    with pytest.raises(ValueError):
        _eval("'hello'")


def test_reject_names():
    with pytest.raises(ValueError):
        _eval("__import__('os')")
