"""大模型调用服务（OpenAI 兼容，指向 DeepSeek）。

三类模型分工：
- 主模型 deepseek-flash：常规生成；
- 决策模型 decision_model：只做路由 / 评分 / 判断（Jev 思路），temp=0；
- 规划模型 planner_model：复杂任务拆解（deepseek-v4-pro）。

所有非流式调用对超时 / 限流 / 连接错误 / 5xx 自动指数退避重试 3 次。
"""

import json
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable, cast

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.exceptions import (
    LLMConfigurationError,
    LLMServiceError,
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.core.logging import get_logger
from app.core.metrics import metrics

logger = get_logger(__name__)


# ============================================================
# 结果数据结构
# ============================================================
@dataclass
class LLMUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMResult:
    content: str
    model: str
    finish_reason: str | None
    usage: LLMUsage
    latency_ms: int


@dataclass
class ToolLLMResult:
    message: Any
    model: str
    finish_reason: str | None
    usage: LLMUsage
    latency_ms: int


# ============================================================
# 客户端
# ============================================================
def validate_llm_configuration() -> None:
    if not settings.deepseek_api_key:
        raise LLMConfigurationError(
            "未配置 DEEPSEEK_API_KEY，请先在项目根目录 .env 中配置。"
        )
    if not settings.deepseek_base_url:
        raise LLMConfigurationError("未配置 DEEPSEEK_BASE_URL。")
    if not settings.deepseek_model:
        raise LLMConfigurationError("未配置 DEEPSEEK_MODEL。")


@lru_cache(maxsize=1)
def get_llm_client() -> OpenAI:
    # 延迟创建：API Key 为空时 OpenAI() 会直接抛 Missing credentials
    validate_llm_configuration()
    return OpenAI(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
    )


def build_usage(response_usage: Any) -> LLMUsage:
    if response_usage is None:
        usage = LLMUsage()
    else:
        usage = LLMUsage(
            prompt_tokens=getattr(response_usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(response_usage, "completion_tokens", 0) or 0,
            total_tokens=getattr(response_usage, "total_tokens", 0) or 0,
        )
    try:
        metrics.record_llm_usage(
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
        )
    except Exception:
        pass
    return usage


def _thinking_body() -> dict:
    # 思考模式不支持 tool_choice=required；默认关闭
    if settings.enable_thinking:
        return {}
    return {"thinking": {"type": "disabled"}}


# ============================================================
# 重试
# ============================================================
def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (APITimeoutError, RateLimitError, APIConnectionError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    return False


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=10),
    retry=retry_if_exception(_is_retryable),
    reraise=True,
)
def _create(client: OpenAI, **kwargs):
    return client.chat.completions.create(**kwargs)


def _map_sdk_error(exc: Exception, where: str) -> LLMServiceError:
    if isinstance(exc, APITimeoutError):
        return LLMTimeoutError()
    if isinstance(exc, AuthenticationError):
        return LLMAuthenticationError()
    if isinstance(exc, RateLimitError):
        return LLMRateLimitError()
    if isinstance(exc, APIConnectionError):
        return LLMServiceError("无法连接大模型服务。")
    if isinstance(exc, APIStatusError):
        return LLMServiceError(f"{where}返回异常，HTTP {exc.status_code}。")
    return LLMServiceError(f"{where}发生未知异常：{type(exc).__name__}。")


# ============================================================
# 普通调用
# ============================================================
def call_llm_detail(
    messages: list[dict],
    model: str | None = None,
    temperature: float | None = None,
    json_mode: bool = False,
) -> LLMResult:
    validate_llm_configuration()
    if not messages:
        raise LLMServiceError("模型消息列表不能为空。")

    client = get_llm_client()
    kwargs: dict[str, Any] = dict(
        model=model or settings.deepseek_model,
        messages=cast(Any, messages),
        temperature=(
            temperature if temperature is not None else settings.llm_temperature
        ),
        stream=False,
        timeout=settings.llm_timeout,
        extra_body=_thinking_body(),
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    start = time.perf_counter()
    try:
        response = _create(client, **kwargs)
    except Exception as exc:
        raise _map_sdk_error(exc, "大模型调用") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    if not response.choices:
        raise LLMServiceError("大模型没有返回 choices。")

    choice = response.choices[0]
    return LLMResult(
        content=choice.message.content or "",
        model=response.model or kwargs["model"],
        finish_reason=choice.finish_reason,
        usage=build_usage(response.usage),
        latency_ms=latency_ms,
    )


def call_llm(
    messages: list[dict],
    model: str | None = None,
    temperature: float | None = None,
) -> str:
    return call_llm_detail(
        messages, model=model, temperature=temperature
    ).content


def call_decision(messages: list[dict], json_mode: bool = True) -> str:
    """决策模型：temp=0，只输出判断 / 结构化结果。"""
    return call_llm_detail(
        messages,
        model=settings.decision_model,
        temperature=settings.decision_temperature,
        json_mode=json_mode,
    ).content


def call_planner(messages: list[dict], json_mode: bool = True) -> str:
    """规划模型：复杂任务拆解。"""
    return call_llm_detail(
        messages,
        model=settings.planner_model,
        temperature=settings.decision_temperature,
        json_mode=json_mode,
    ).content


def parse_json_response(text: str) -> dict:
    """解析模型返回的 JSON（兼容被 markdown 代码块包裹的情况）。"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[-2] if "```" in cleaned[3:] else cleaned
        cleaned = cleaned.replace("json", "", 1)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # 兜底：截取第一个 { 到最后一个 }
        l, r = cleaned.find("{"), cleaned.rfind("}")
        if l >= 0 and r > l:
            data = json.loads(cleaned[l : r + 1])
        else:
            raise LLMServiceError("无法解析模型返回的 JSON。")
    if not isinstance(data, dict):
        raise LLMServiceError("模型返回的 JSON 不是对象。")
    return data


# ============================================================
# 工具调用（非流式）
# ============================================================
def call_llm_with_tools(
    messages: list[dict],
    tools: list[dict],
    model: str | None = None,
    temperature: float = 0.0,
    tool_choice: str = "auto",
) -> ToolLLMResult:
    validate_llm_configuration()
    if not messages:
        raise LLMServiceError("模型消息列表不能为空。")
    if not tools:
        raise LLMServiceError("工具列表不能为空。")

    client = get_llm_client()
    start = time.perf_counter()
    try:
        response = _create(
            client,
            model=model or settings.deepseek_model,
            messages=cast(Any, messages),
            tools=cast(Any, tools),
            tool_choice=cast(Any, tool_choice),
            temperature=temperature,
            stream=False,
            timeout=settings.llm_timeout,
            extra_body=_thinking_body(),
        )
    except Exception as exc:
        raise _map_sdk_error(exc, "大模型工具调用") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    if not response.choices:
        raise LLMServiceError("大模型没有返回 choices。")
    choice = response.choices[0]
    return ToolLLMResult(
        message=choice.message,
        model=response.model or settings.deepseek_model,
        finish_reason=choice.finish_reason,
        usage=build_usage(response.usage),
        latency_ms=latency_ms,
    )


# ============================================================
# 工具调用（流式，供 SSE）
# ============================================================
def stream_llm_with_tools(
    messages: list[dict],
    tools: list[dict],
    model: str | None = None,
    temperature: float = 0.0,
    tool_choice: str = "auto",
    on_content: Callable[[str], None] | None = None,
) -> ToolLLMResult:
    validate_llm_configuration()
    if not messages:
        raise LLMServiceError("模型消息列表不能为空。")
    if not tools:
        raise LLMServiceError("工具列表不能为空。")

    client = get_llm_client()
    start = time.perf_counter()

    try:
        stream = client.chat.completions.create(
            model=model or settings.deepseek_model,
            messages=cast(Any, messages),
            tools=cast(Any, tools),
            tool_choice=cast(Any, tool_choice),
            temperature=temperature,
            stream=True,
            stream_options={"include_usage": True},
            timeout=settings.llm_timeout,
            extra_body=_thinking_body(),
        )

        content_parts: list[str] = []
        tool_acc: dict[int, dict[str, str]] = {}
        finish_reason = None
        response_usage = None
        model_name = model or settings.deepseek_model

        for chunk in stream:
            if getattr(chunk, "usage", None) is not None:
                response_usage = chunk.usage
            if getattr(chunk, "model", None):
                model_name = chunk.model or model_name

            choices = getattr(chunk, "choices", None)
            if not choices:
                continue
            choice0 = choices[0]
            if choice0.finish_reason:
                finish_reason = choice0.finish_reason

            delta = choice0.delta
            if getattr(delta, "content", None):
                content_parts.append(delta.content)
                if on_content is not None:
                    on_content(delta.content)

            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls:
                    idx = tc.index if tc.index is not None else 0
                    slot = tool_acc.setdefault(
                        idx, {"id": "", "name": "", "arguments": ""}
                    )
                    if getattr(tc, "id", None):
                        slot["id"] = tc.id
                    fn = getattr(tc, "function", None)
                    if fn is not None:
                        if getattr(fn, "name", None):
                            slot["name"] += fn.name
                        if getattr(fn, "arguments", None):
                            slot["arguments"] += fn.arguments

    except Exception as exc:
        raise _map_sdk_error(exc, "大模型流式工具调用") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)

    from openai.types.chat import (
        ChatCompletionMessage,
        ChatCompletionMessageToolCall,
    )

    tool_calls = []
    for idx in sorted(tool_acc):
        slot = tool_acc[idx]
        tool_calls.append(
            ChatCompletionMessageToolCall(
                id=slot["id"] or f"call_{idx}",
                type="function",
                function={
                    "name": slot["name"],
                    "arguments": slot["arguments"],
                },
            )
        )

    message = ChatCompletionMessage(
        role="assistant",
        content="".join(content_parts) or None,
        tool_calls=tool_calls or None,
    )
    return ToolLLMResult(
        message=message,
        model=model_name,
        finish_reason=finish_reason,
        usage=build_usage(response_usage),
        latency_ms=latency_ms,
    )
