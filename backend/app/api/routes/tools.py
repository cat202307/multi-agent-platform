"""工具接口：查看工具列表、直接调用某个工具（便于调试与前端联调）。"""

from fastapi import APIRouter, HTTPException

from app.mcp.registry import registry

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("")
def list_tools() -> dict:
    tools = [
        {
            "name": spec["function"]["name"],
            "description": spec["function"]["description"],
        }
        for spec in registry.specs()
    ]
    return {"code": 200, "data": tools}


@router.post("/call")
def call_tool(payload: dict) -> dict:
    name = (payload.get("name") or "").strip()
    arguments = payload.get("arguments") or {}
    if registry.get(name) is None:
        raise HTTPException(status_code=404, detail=f"工具 {name} 不存在。")
    result = registry.execute(name, arguments)
    return {"code": 200, "data": {"name": name, "result": result}}
