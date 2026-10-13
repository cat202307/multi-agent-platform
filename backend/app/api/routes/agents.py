"""Agent 目录接口：查看系统中注册的专职Agent。"""

from fastapi import APIRouter

router = APIRouter(prefix="/agents", tags=["agents"])

# 与 agents 模块实现保持一致（骨架阶段先返回目录）
AGENTS = [
    {
        "name": "planner",
        "role": "规划Agent",
        "description": "把总目标拆解为可执行的任务DAG，分派给专职Agent",
    },
    {
        "name": "researcher",
        "role": "研究员",
        "description": "通过MCP工具与RAG多源检索，收集资料与证据",
    },
    {
        "name": "analyst",
        "role": "分析师",
        "description": "对检索到的资料做归纳、对比与分析",
    },
    {
        "name": "writer",
        "role": "撰写员",
        "description": "基于分析结果撰写结构化报告",
    },
    {
        "name": "reviewer",
        "role": "审校员",
        "description": "检查事实一致性、引用完整性与表达质量，决定是否打回",
    },
]


@router.get("")
def list_agents() -> dict:
    return {"code": 200, "data": AGENTS}
