"""安全防护测试：SSRF 拦截、MCP 环境变量白名单、异常状态码、鉴权中间件。"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import SecurityMiddleware
from app.mcp.mcp_connector import _safe_env
from app.mcp.utility_mcp_server import _blocked_ip, http_fetch


def _make_client():
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/ping")
    def ping():
        return {"pong": True}

    app.add_middleware(SecurityMiddleware)
    return TestClient(app)


# ---------- SSRF ----------
@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1",
        "10.0.0.5",
        "192.168.1.10",
        "172.16.4.4",
        "169.254.169.254",
        "0.0.0.0",
    ],
)
def test_blocked_ip_ranges(host):
    assert _blocked_ip(host) is not None


def test_localhost_blocked():
    assert _blocked_ip("localhost") is not None


def test_http_fetch_rejects_internal():
    assert "禁止" in http_fetch("http://127.0.0.1:8000/health")
    assert "仅支持" in http_fetch("file:///etc/passwd")


# ---------- MCP 子进程环境变量 ----------
def test_safe_env_no_secrets(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-secret-123")
    monkeypatch.setenv("SOME_HOST_TOKEN", "topsecret")
    env = _safe_env(None)
    assert "DEEPSEEK_API_KEY" not in env
    assert "SOME_HOST_TOKEN" not in env


def test_safe_env_allows_explicit_overrides():
    env = _safe_env({"MY_TOOL_VAR": "ok"})
    assert env["MY_TOOL_VAR"] == "ok"


# ---------- 异常状态码 ----------
@pytest.mark.parametrize(
    "exc_cls,args,expected",
    [
        ("LLMRateLimitError", {}, 429),
        ("LLMTimeoutError", {}, 504),
        ("ToolNotFoundError", {"tool_name": "x"}, 404),
        ("ToolArgumentsError", {"message": "bad"}, 422),
    ],
)
def test_exception_status_codes(exc_cls, args, expected):
    import app.core.exceptions as exc

    exc_obj = getattr(exc, exc_cls)(**args)
    assert exc_obj.status_code == expected


# ---------- API Key 鉴权中间件 ----------
def test_auth_blocks_missing_key(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "api_key", "secret123")
    client = _make_client()
    assert client.get("/api/ping").status_code == 401
    assert client.get("/api/ping", headers={"X-API-Key": "wrong"}).status_code == 401


def test_auth_accepts_correct_key(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "api_key", "secret123")
    client = _make_client()
    # 通过请求头
    resp = client.get("/api/ping", headers={"X-API-Key": "secret123"})
    assert resp.status_code == 200
    # 通过查询参数（模拟 EventSource）
    resp = client.get("/api/ping?api_key=secret123")
    assert resp.status_code == 200


def test_public_path_bypasses_auth(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "api_key", "secret123")
    client = _make_client()
    assert client.get("/health").status_code == 200


def test_no_auth_when_key_empty(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "api_key", "")
    client = _make_client()
    assert client.get("/api/ping").status_code == 200
