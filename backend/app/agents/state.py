"""多 Agent 工作流共享状态。"""

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # 输入
    task_id: str
    goal: str

    # Planner 产出
    plan: list[dict[str, Any]]

    # 各专职 Agent 产出
    research_notes: str
    analysis: str
    draft: str
    final_report: str

    # Reviewer
    review_feedback: str
    review_score: float
    revision_count: int

    # 人机协同（Human-in-the-Loop）
    human_feedback: str
    plan_approved: bool
    final_approved: bool

    # 执行轨迹（供前端 / 进度 / 评测）
    steps: list[dict[str, Any]]

    # 消息历史（LangGraph 自动累加）
    messages: Annotated[list, add_messages]
