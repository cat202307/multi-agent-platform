"""内置工具：知识库检索、长期记忆存取。"""

from app.mcp.base_tool import BaseTool
from app.mcp.registry import registry


class KnowledgeSearchTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="knowledge_search",
            description=(
                "在企业知识库中检索与问题相关的资料片段，"
                "混合检索（向量+关键词）并经重排序。输入查询，返回带来源的资料。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索查询，建议包含关键术语",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回片段数量，默认 5",
                    },
                },
                "required": ["query"],
            },
        )

    def run(self, query: str, top_k: int = 5) -> str:
        from app.rag.knowledge_base import get_kb

        results = get_kb().search(query, top_k=int(top_k or 5))
        if not results:
            return "知识库为空或未检索到相关内容。"
        blocks = []
        for i, r in enumerate(results, 1):
            blocks.append(
                f"[{i}] 来源：{r['source']}（相关度 {r['score']}）\n{r['content']}"
            )
        return "\n\n".join(blocks)


class SaveMemoryTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="save_memory",
            description="把有价值的结论、经验或关键事实存入长期记忆，供后续任务复用。",
            parameters={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "要记住的内容"},
                    "kind": {
                        "type": "string",
                        "description": "类型：insight/conclusion/fact",
                    },
                },
                "required": ["content"],
            },
        )

    def run(self, content: str, kind: str = "insight") -> str:
        from app.memory.long_term import LongTermMemory

        mem_id = LongTermMemory().save(content, kind=kind or "insight")
        return f"已存入长期记忆（id={mem_id}）。"


class RecallMemoryTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="recall_memory",
            description="从长期记忆中按语义召回与当前任务相关的历史经验或结论。",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        )

    def run(self, query: str) -> str:
        from app.memory.long_term import LongTermMemory

        results = LongTermMemory().recall(query)
        if not results:
            return "长期记忆中暂无相关内容。"
        return "\n\n".join(
            f"- ({r['metadata'].get('kind', 'insight')}) {r['content']}"
            for r in results
        )


def register_builtin_tools() -> list[str]:
    existing = set(registry.names())
    for tool in (KnowledgeSearchTool(), SaveMemoryTool(), RecallMemoryTool()):
        if tool.name not in existing:
            registry.register(tool)
    return registry.names()
