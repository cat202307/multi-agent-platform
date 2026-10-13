"""专职 Agent 节点：研究员、分析师、撰写员、审校员。"""

from langchain_core.runnables import RunnableConfig

from app.agents.state import AgentState
from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm_service import call_llm, call_llm_detail, parse_json_response

logger = get_logger(__name__)


def _record(config: RunnableConfig, agent: str, title: str, detail: str) -> None:
    on_step = (config.get("configurable") or {}).get("on_step")
    if on_step is not None:
        on_step(agent=agent, title=title, detail=detail)


def _plan_text(state: AgentState) -> str:
    plan = state.get("plan", [])
    lines = []
    for p in plan:
        lines.append(f"{p.get('id')}. [{p.get('agent')}] {p.get('title')} —— {p.get('description')}")
    return "\n".join(lines)


# ============================================================
# Researcher（工具型 Agent：调用知识库检索 / 长期记忆 / MCP 工具）
# ============================================================
_RESEARCHER_SYS = (
    "你是企业调研团队的研究员，擅长多源资料收集与证据整理。"
    "请先使用 knowledge_search 工具在企业知识库中检索相关资料，"
    "必要时用 recall_memory 召回历史经验，也可使用其他可用工具。"
    "基于检索到的真实资料，整理出结构化调研笔记：分主题列出关键事实、"
    "方案要点、优缺点与可对比维度，并注明资料来源。"
    "若知识库无相关内容，再基于你的知识补充并明确标注。"
)


def researcher_node(state: AgentState, config: RunnableConfig) -> dict:
    from app.agents.runner import run_tool_agent
    from app.mcp.registry import registry

    logger.info("Researcher 开始调研（工具：%s）", registry.names())
    used: list[str] = []

    def _on_tool(name: str, _output: str) -> None:
        used.append(name)

    notes = run_tool_agent(
        system_prompt=_RESEARCHER_SYS,
        user_content=(
            f"总目标：{state['goal']}\n\n任务计划：\n{_plan_text(state)}"
        ),
        tool_names=registry.names(),
        max_steps=settings.agent_max_steps,
        temperature=0.2,
        on_tool=_on_tool,
    )
    tools_used = "、".join(sorted(set(used))) or "未调用工具"
    _record(
        config,
        "researcher",
        "资料调研完成",
        f"调研笔记约 {len(notes)} 字；使用工具：{tools_used}",
    )
    return {"research_notes": notes}


# ============================================================
# Analyst
# ============================================================
_ANALYST_SYS = (
    "你是资深分析师。请基于研究员的调研笔记做归纳、对比与分析，"
    "提炼关键结论：不同方案 / 技术的对比、各自适用场景、优劣权衡、"
    "以及支撑结论的依据。用清晰的分点结构表达。"
)


def analyst_node(state: AgentState, config: RunnableConfig) -> dict:
    logger.info("Analyst 开始分析")
    messages = [
        {"role": "system", "content": _ANALYST_SYS},
        {
            "role": "user",
            "content": (
                f"总目标：{state['goal']}\n\n调研笔记：\n{state.get('research_notes', '')}"
            ),
        },
    ]
    analysis = call_llm(messages, temperature=0.3)
    _record(config, "analyst", "分析完成", "已形成对比与关键结论")
    return {"analysis": analysis}


# ============================================================
# Writer
# ============================================================
_WRITER_SYS = (
    "你是专业报告撰写员。请基于分析结论撰写一份结构完整的技术调研报告，"
    "包含：标题、摘要、背景、方案对比、分析与结论、建议。"
    "语言专业、逻辑清晰、使用 Markdown 标题与列表。"
)


def writer_node(state: AgentState, config: RunnableConfig) -> dict:
    revision = state.get("revision_count", 0)
    logger.info("Writer 开始撰写（第 %d 版）", revision + 1)

    feedback_block = ""
    if revision > 0 and state.get("review_feedback"):
        feedback_block = f"\n\n上一版审校意见（请针对性修改）：\n{state['review_feedback']}"

    messages = [
        {"role": "system", "content": _WRITER_SYS},
        {
            "role": "user",
            "content": (
                f"总目标：{state['goal']}\n\n分析结论：\n{state.get('analysis', '')}"
                f"{feedback_block}"
            ),
        },
    ]
    draft = call_llm(messages, temperature=0.4)
    _record(
        config,
        "writer",
        f"报告第 {revision + 1} 稿完成",
        f"报告约 {len(draft)} 字",
    )
    return {"draft": draft, "revision_count": revision + 1}


# ============================================================
# Reviewer
# ============================================================
_REVIEWER_SYS = (
    "你是严格的质量审校员。请从事实一致性、逻辑完整性、结构规范、"
    "表达质量四个维度评审报告，给出 0-100 的总分与具体修改意见。"
    "只输出 JSON，不要输出其他内容："
    '{"passed": true或false, "score": 数字, "feedback": "具体意见"}'
    "总分达到 80 且无明显硬伤时 passed 为 true。"
)


def reviewer_node(state: AgentState, config: RunnableConfig) -> dict:
    logger.info("Reviewer 开始审校")
    messages = [
        {"role": "system", "content": _REVIEWER_SYS},
        {"role": "user", "content": f"待审报告：\n{state.get('draft', '')}"},
    ]
    detail = call_llm_detail(
        messages,
        model=settings.decision_model,
        temperature=0.0,
        json_mode=True,
    )
    verdict = parse_json_response(detail.content)

    score = float(verdict.get("score", 0) or 0)
    feedback = str(verdict.get("feedback", "")).strip()
    passed = bool(verdict.get("passed", False)) and score >= 80

    _record(
        config,
        "reviewer",
        f"审校完成，得分 {score:.0f}",
        "通过" if passed else f"需修改：{feedback[:80]}",
    )

    result = {"review_score": score, "review_feedback": feedback}
    if passed:
        result["final_report"] = state.get("draft", "")
    return result


def route_after_review(state: AgentState) -> str:
    """审校后路由：通过则结束，否则在返工次数内回到 Writer。"""
    if state.get("final_report"):
        return "accept"
    if state.get("revision_count", 0) >= settings.review_max_revisions:
        logger.warning("已达最大返工次数，按当前稿交付")
        return "accept"
    return "revise"
