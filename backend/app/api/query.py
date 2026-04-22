"""查询 API — TF-IDF 搜索 + LLM 问答"""
import asyncio
import re
import sys
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

router = APIRouter()

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WIKI_DIR = ROOT / "wiki"
sys.path.insert(0, str(ROOT))


def _load_config() -> dict:
    cfg_file = ROOT / "config.yaml"
    if cfg_file.exists():
        return yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    return {}


@router.get("/search")
async def search(q: str = "", mode: str = "auto", top: int = 8):
    """TF-IDF 搜索"""
    if not q.strip():
        return {"results": [], "mode": mode}

    from tools.search import search_wiki
    results = search_wiki(q, str(WIKI_DIR), top_k=top)

    return {
        "mode": mode,
        "query": q,
        "results": [
            {
                "title": r["title"],
                "filename": r["filename"],
                "score": r["score"],
                "snippet": r["snippet"],
            }
            for r in results
        ],
    }


@router.post("/ask")
async def ask(body: dict):
    """LLM 问答"""
    question = (body.get("question") or "").strip()
    if not question:
        raise HTTPException(400, "question is required")

    save = bool(body.get("save", True))

    from tools.ask import run_ask
    result = await asyncio.to_thread(run_ask, question, save, False, str(WIKI_DIR))

    return result
