"""查询 API — TF-IDF 搜索 + 向量搜索 + LLM 问答"""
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
async def search(q: str = "", mode: str = "bm25", top: int = 8):
    """
    搜索 wiki 条目。

    Args:
        q: 查询文本
        mode: 搜索模式 (bm25/vector/hybrid)
        top: 返回数量

    Returns:
        搜索结果
    """
    if not q.strip():
        return {"results": [], "mode": mode}

    if mode == "bm25":
        from tools.search import search_wiki
        results = search_wiki(q, str(WIKI_DIR), top_k=top)
        return {
            "mode": mode,
            "query": q,
            "results": [
                {
                    "id": r["filename"].replace(".md", ""),
                    "title": r["title"],
                    "filename": r["filename"],
                    "score": r["score"],
                    "snippet": r["snippet"],
                }
                for r in results
            ],
        }

    elif mode in ("vector", "hybrid"):
        try:
            from tools.vector_search import VectorSearchEngine
            engine = VectorSearchEngine()

            if mode == "vector":
                raw_results = await asyncio.to_thread(engine.search, q, top)
            else:  # hybrid
                raw_results = await asyncio.to_thread(engine.hybrid_search, q, top, str(WIKI_DIR))

            # 补充标题和片段
            results = []
            for r in raw_results:
                entry_path = WIKI_DIR / f"{r['id']}.md"
                title = r["id"]
                snippet = ""
                if entry_path.exists():
                    content = entry_path.read_text(encoding="utf-8", errors="ignore")
                    # 提取标题
                    title_match = re.search(r'^#\s+(.+)', content, re.MULTILINE)
                    if title_match:
                        title = title_match.group(1).strip()
                    # 提取片段
                    body = re.sub(r'^---.*?---\n', '', content, flags=re.DOTALL).strip()
                    snippet = body[:150] + "..." if len(body) > 150 else body

                results.append({
                    "id": r["id"],
                    "title": title,
                    "filename": f"{r['id']}.md",
                    "score": r["score"],
                    "snippet": snippet,
                })

            return {"mode": mode, "query": q, "results": results}

        except ImportError as e:
            # 依赖未安装，回退到 BM25
            from tools.search import search_wiki
            results = search_wiki(q, str(WIKI_DIR), top_k=top)
            return {
                "mode": "bm25",
                "query": q,
                "fallback_reason": str(e),
                "results": [
                    {
                        "id": r["filename"].replace(".md", ""),
                        "title": r["title"],
                        "filename": r["filename"],
                        "score": r["score"],
                        "snippet": r["snippet"],
                    }
                    for r in results
                ],
            }

    else:
        raise HTTPException(400, f"Invalid mode: {mode}. Expected bm25/vector/hybrid")


@router.post("/search/index/rebuild")
async def rebuild_search_index():
    """
    重建搜索索引。

    Returns:
        重建结果
    """
    results = {}

    # 重建向量索引
    try:
        from tools.vector_search import VectorSearchEngine
        engine = VectorSearchEngine()
        vector_result = await asyncio.to_thread(engine.build_index, str(WIKI_DIR))
        results["vector"] = vector_result
    except ImportError as e:
        results["vector"] = {"error": str(e)}

    # 重建图索引
    try:
        from tools.graph_store import GraphStore
        store = GraphStore()
        graph_result = await asyncio.to_thread(store.rebuild_from_wiki, str(WIKI_DIR))
        results["graph"] = graph_result
    except Exception as e:
        results["graph"] = {"error": str(e)}

    return {"status": "completed", "results": results}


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
