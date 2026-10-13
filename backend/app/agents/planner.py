"""Planner：把总目标拆解为可执行的子任务计划。"""

from typing import Any

from langchain_core.runnables import RunnableConfig

from app.agents.state import AgentState
from app.core.exceptions import WorkflowError
from app.core.logging import get_logger
from app.services.llm_service import call_planner, parse_json_response

logger = get_logger(__name__)

_PLAN_PROMPT = """你是多 Agent 团队的规划专家。请把下面的总目标拆解为一份清晰的调研与撰写计划。

团队包含 4 个专职角色：
- researcher（研究员）：多源检索、收集资料与证据
- analyst（分析师）：归纳、对比与分析
- writer（撰写员）：撰写结构化报告
- reviewer（审校员）：检查事实一致性、引用完整性与表达质量

只输出 JSON，不要输出任何其他内容，格式如下：
{{
  "title": "任务标题",
  "subtasks": [
    {{"id": 1, "agent": "researcher", "title": "子任务标题", "description": "具体要做什么、要产出什么"}}
  ]
}}
子任务按执行顺序排列，数量 3-6 个，覆盖检索、分析、撰写。

{feedback_block}
总目标：
{goal}
"""


def _record(config: RunnableConfig, agent: str, title: str, detail: str) -> None:
    on_step = (config.get("configurable") or {}).get("on_step")
    if on_step is not None:
        on_step(agent=agent, title=title, detail=detail)


def planner_node(state: AgentState, config: RunnableConfig) -> dict:
    goal = state.get("goal")
    if not goal:
        # 通常是恢复时检查点丢失导致图从起点重跑，这里给出明确错误而非 KeyError
        raise WorkflowError("工作流状态缺少目标（goal），可能是检查点丢失，请重新创建任务。")
    logger.info("Planner 开始拆解目标")

    feedback_block = ""
    if state.get("human_feedback"):
        feedback_block = (
            f"上一版计划被人工驳回，请根据以下意见调整：\n{state['human_feedback']}\n"
        )

    raw = call_planner(
        [
            {
                "role": "user",
                "content": _PLAN_PROMPT.format(
                    goal=goal, feedback_block=feedback_block
                ),
            }
        ],
        json_mode=True,
    )
    data = parse_json_response(raw)

    subtasks = data.get("subtasks")
    if not isinstance(subtasks, list) or not subtasks:
        raise WorkflowError("Planner 未返回有效的子任务计划。")

    plan: list[dict[str, Any]] = []
    for item in subtasks:
        if not isinstance(item, dict):
            continue
        plan.append(
            {
                "id": item.get("id", len(plan) + 1),
                "agent": item.get("agent", "researcher"),
                "title": str(item.get("title", "")).strip(),
                "description": str(item.get("description", "")).strip(),
            }
        )
    if not plan:
        raise WorkflowError("Planner 计划解析后为空。")

    titles = "；".join(p["title"] for p in plan)
    _record(config, "planner", "任务规划完成", f"共 {len(plan)} 个子任务：{titles}")
    logger.info("Planner 完成：%d 个子任务", len(plan))

    return {"plan": plan, "steps": state.get("steps", [])}
