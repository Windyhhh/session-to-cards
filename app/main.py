from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
from pathlib import Path

from app.config import get_llm_config
from app import scanner, filter as flt, extractor, cards, review

app = FastAPI(title="session-to-cards")

# 静态文件
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 启动时初始化DB
@app.on_event("startup")
def startup():
    cards.init_db()


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


# ───────── 扫描 ─────────

@app.get("/api/projects")
def list_projects():
    return scanner.scan_projects()


@app.get("/api/sessions")
def list_sessions(path: str):
    return scanner.get_project_sessions(path)


# ───────── 提取 ─────────

class ExtractRequest(BaseModel):
    goal: str
    session_file: str
    project: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


@app.post("/api/extract")
def extract(req: ExtractRequest):
    # 1. 解析会话（全量消息，不粗筛——深度分析需要完整上下文）
    session = scanner.parse_session(Path(req.session_file))
    if not session["messages"]:
        return {"success": False, "error": "该会话没有可分析的对话内容", "cards": [], "analysis": []}

    # 2. 获取 LLM 配置（优先用请求体里的，否则用环境变量）
    llm_cfg = None
    if req.api_key and req.base_url:
        llm_cfg = {
            "base_url": req.base_url,
            "api_key": req.api_key,
            "model": req.model or "gpt-4"
        }
    else:
        llm_cfg = get_llm_config()

    # 3. 两阶段深度提取：分段分析 → 综合生成卡片
    result = extractor.analyze_and_extract(
        session["messages"], req.goal, llm_cfg
    )

    if not result["success"]:
        return {"success": False, "error": result["error"], "cards": [], "analysis": []}

    # 4. 写库（pending）
    if result["cards"]:
        cards.add_pending_cards(result["cards"], session["session_id"], req.project)

    return {
        "success": True,
        "cards": result["cards"],
        "analysis": result.get("analysis", []),
        "chunk_count": result.get("chunk_count", 0)
    }


# ───────── 卡片管理 ─────────

@app.get("/api/cards/pending")
def get_pending():
    return cards.list_pending_cards()


class ConfirmBody(BaseModel):
    front: str
    back: str


@app.post("/api/cards/{card_id}/confirm")
def confirm(card_id: str, body: ConfirmBody):
    cards.update_card(card_id, body.front, body.back)
    cards.confirm_card(card_id)
    review.init_card_review(card_id)
    return {"ok": True}


@app.delete("/api/cards/{card_id}")
def delete(card_id: str):
    cards.delete_card(card_id)
    return {"ok": True}


# ───────── 复习 ─────────

@app.get("/api/review/due")
def due_cards():
    return review.get_due_cards()


@app.get("/api/review/stats")
def stats():
    return review.get_review_stats()


class GradeBody(BaseModel):
    rating: str   # again | hard | good | easy


@app.post("/api/review/{card_id}/grade")
def grade(card_id: str, body: GradeBody):
    result = review.review_card(card_id, body.rating)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result
