"""知识库文档接口：上传文本 / 文件并建立索引、查看文档列表。"""

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(prefix="/documents", tags=["documents"])

_ALLOWED = {".txt", ".md", ".docx"}


@router.post("")
def add_document(payload: dict) -> dict:
    name = (payload.get("name") or "").strip()
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="文档内容不能为空。")
    from app.rag.knowledge_base import get_kb

    result = get_kb().add_document(name or "未命名文档", text)
    return {"code": 200, "data": result}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)) -> dict:
    ext = ("." + file.filename.rsplit(".", 1)[-1]).lower() if "." in file.filename else ""
    if ext not in _ALLOWED:
        raise HTTPException(
            status_code=400, detail=f"仅支持 {', '.join(sorted(_ALLOWED))} 格式。"
        )

    raw = await file.read()
    if ext == ".docx":
        import io

        from docx import Document

        doc = Document(io.BytesIO(raw))
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    else:
        text = raw.decode("utf-8", errors="ignore")

    if not text.strip():
        raise HTTPException(status_code=400, detail="文件内容为空。")

    from app.rag.knowledge_base import get_kb

    result = get_kb().add_document(file.filename, text)
    return {"code": 200, "data": result}


@router.get("")
def list_documents() -> dict:
    from app.rag.knowledge_base import get_kb

    return {"code": 200, "data": get_kb().list_documents()}
