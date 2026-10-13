"""通用工具型 Agent 执行器：多轮工具调用循环（可被各专职 Agent 复用）。"""

import json
from typing import Callable

from app.core.logging import get_logger
from app.mcp.registry import registry
from app.services.llm_service import call_llm, call_llm_with_tools

logger = get_logger(__name__)


def run_tool_agent(
    system_prompt: str,
    user_content: str,
    tool_names: list[str] | None = None,
    max_steps: int = 8,
    temperature: float = 0.2,
    on_tool: Callable[[str, str], None] | None = None,
) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]
    specs = registry.specs(tool_names)

    for _ in range(max_steps):
        result = call_llm_with_tools(
            messages,
            specs,
            temperature=temperature,
            tool_choice="auto",
        )
        assistant = result.message
        tool_calls = getattr(assistant, "tool_calls", None)

        if not tool_calls:
            return assistant.content or ""

        messages.append(
            {
                "role": "assistant",
                "content": assistant.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        for tc in tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            output = registry.execute(tc.function.name, args)
            if on_tool is not None:
                on_tool(tc.function.name, output)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": output,
                }
            )

    # 达到步数上限：基于已收集资料直接总结
    logger.warning("工具 Agent 达到最大步数 %d，直接汇总", max_steps)
    messages.append(
        {
            "role": "user",
            "content": "已达到工具调用上限，请基于以上资料直接给出结论。",
        }
    )
    return call_llm(messages, temperature=0.3)
