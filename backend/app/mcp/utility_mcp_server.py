"""实用工具 MCP 服务器（stdio）：网页抓取、日期计算、单位换算、文本统计、
UUID / 随机数等工具。

仅依赖 Python 标准库 + mcp，由 MCP 客户端通过当前解释器启动。
"""

import datetime
import ipaddress
import random
import re
import socket
import uuid
import urllib.request
import urllib.error
from urllib.parse import urlparse

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("utility-tools")


# ============================================================
# SSRF 防护：禁止访问本机 / 内网 / 链路本地 / 保留地址
# ============================================================
def _blocked_ip(host: str) -> str | None:
    """返回命中的内网/保留地址；全部为公网则返回 None。"""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return "域名无法解析"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_loopback
            or ip.is_private
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return str(ip)
    return None


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """重定向时同样校验目标地址，防止从公网跳到内网。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        nxt = urlparse(newurl)
        if nxt.scheme not in ("http", "https") or not nxt.hostname:
            raise urllib.error.URLError("重定向仅允许 http/https 公网地址。")
        bad = _blocked_ip(nxt.hostname)
        if bad:
            raise urllib.error.URLError(f"禁止重定向到内网地址：{bad}")
        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


# ============================================================
# 网页抓取
# ============================================================
@mcp.tool()
def http_fetch(url: str, max_chars: int = 2000) -> str:
    """抓取一个 http/https 公网网页并返回其纯文本内容（自动截断，默认 2000 字）。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "仅支持 http/https 公网网址。"
    bad = _blocked_ip(parsed.hostname)
    if bad:
        return f"出于安全考虑，禁止访问内网/本机地址（{bad}）。"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; UtilityMCP/1.0)"},
        )
        opener = urllib.request.build_opener(_SafeRedirectHandler())
        with opener.open(req, timeout=15) as resp:
            raw = resp.read(2_000_000)
            charset = resp.headers.get_content_charset() or "utf-8"
        html = raw.decode(charset, errors="ignore")
        # 去掉脚本 / 样式 / 标签
        html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
        text = re.sub(r"(?s)<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        limit = int(max_chars or 2000)
        return text[:limit] + ("…（已截断）" if len(text) > limit else "")
    except Exception as exc:
        return f"抓取失败：{exc}"


# ============================================================
# 日期计算
# ============================================================
@mcp.tool()
def date_calc(mode: str, date: str, date2: str = "", days: int = 0) -> str:
    """日期计算。mode=between 时计算 date 与 date2 相差天数；mode=add 时给 date 加 days 天。
    日期格式 YYYY-MM-DD。"""
    try:
        d1 = datetime.date.fromisoformat(date.strip())
        if mode == "between":
            d2 = datetime.date.fromisoformat(date2.strip())
            delta = (d2 - d1).days
            return f"{date} 与 {date2} 相差 {delta} 天。"
        if mode == "add":
            res = d1 + datetime.timedelta(days=int(days))
            return f"{date} 加 {days} 天为 {res.isoformat()}。"
        return "mode 仅支持 between 或 add。"
    except ValueError as exc:
        return f"日期格式错误：{exc}"


# ============================================================
# 单位换算
# ============================================================
_LENGTH = {
    "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
    "in": 0.0254, "ft": 0.3048, "mi": 1609.344,
}
_WEIGHT = {
    "mg": 1e-6, "g": 1e-3, "kg": 1.0, "t": 1000.0,
    "oz": 0.0283495, "lb": 0.453592,
}


@mcp.tool()
def unit_convert(value: float, from_unit: str, to_unit: str) -> str:
    """单位换算。支持长度（mm/cm/m/km/in/ft/mi）、重量（mg/g/kg/t/oz/lb）、
    温度（c/f/k）。"""
    f = from_unit.strip().lower()
    t = to_unit.strip().lower()
    try:
        if f in _LENGTH and t in _LENGTH:
            result = value * _LENGTH[f] / _LENGTH[t]
        elif f in _WEIGHT and t in _WEIGHT:
            result = value * _WEIGHT[f] / _WEIGHT[t]
        elif {f, t} <= {"c", "f", "k"}:
            # 先转摄氏
            c = value if f == "c" else (value - 32) * 5 / 9 if f == "f" else value - 273.15
            result = c if t == "c" else c * 9 / 5 + 32 if t == "f" else c + 273.15
        else:
            return f"不支持 {from_unit} → {to_unit} 的换算。"
        return f"{value} {from_unit} = {round(result, 6)} {to_unit}"
    except Exception as exc:
        return f"换算错误：{exc}"


# ============================================================
# 文本统计
# ============================================================
@mcp.tool()
def text_stats(text: str) -> str:
    """统计文本的字符数（含/不含空格）、单词数、行数与句子数。"""
    chars = len(text)
    no_space = len(re.sub(r"\s", "", text))
    words = len(re.findall(r"[A-Za-z0-9]+", text))
    lines = len(text.splitlines()) or 1
    # 中文按句号/问号/叹号；英文按 .?!
    sentences = len(re.findall(r"[。！？!?]", text))
    return (
        f"字符数 {chars}；不含空格 {no_space}；英文单词 {words}；"
        f"行数 {lines}；句子数 {sentences or 0}。"
    )


# ============================================================
# UUID / 随机数
# ============================================================
@mcp.tool()
def gen_uuid() -> str:
    """生成一个随机 UUID（v4）。"""
    return str(uuid.uuid4())


@mcp.tool()
def random_number(min_value: int = 0, max_value: int = 100) -> str:
    """生成 [min_value, max_value] 之间的随机整数。"""
    lo, hi = int(min_value), int(max_value)
    if lo > hi:
        lo, hi = hi, lo
    return str(random.randint(lo, hi))


if __name__ == "__main__":
    mcp.run(transport="stdio")
