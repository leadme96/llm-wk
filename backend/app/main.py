"""LLM-WK Web App — FastAPI 入口

Karpathy LLM Wiki V2 架构：
  raw/         → 原始资料（PDF、网页、视频字幕转 Markdown）
  wiki/        → LLM 编译后的结构化知识条目
  templates/   → LLM prompt 模板
  .state/      → 编译状态、断点续做
  tools/       → CLI 工具（编译、搜索、问答、摄入）
"""
import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from mimetypes import guess_type

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

# 静态文件目录
STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ===== Startup =====
    raw_dir = ROOT / "raw"

    if raw_dir.exists():
        try:
            from tools.state import StateManager
            from app.api.compile import _compile_state, _run_compile

            state = StateManager(str(ROOT / ".state"))
            pending = state.get_unprocessed_files(str(raw_dir))

            if pending:
                logging.info(f"[Startup] 发现 {len(pending)} 个待编译文件，启动后台编译")
                _compile_state["running"] = True
                _compile_state["total"] = len(pending)
                _compile_state["completed"] = 0
                _compile_state["log"] = [f"🚀 启动时发现 {len(pending)} 个待编译文件"]
                asyncio.create_task(_run_compile(full=False))
        except Exception as e:
            logging.error(f"[Startup] 检查待编译文件失败: {e}")

    yield  # 应用开始接收请求

    # ===== Shutdown: 应用关闭时执行 =====
    logging.info("[Lifespan] 应用关闭中...")


# 创建 FastAPI 应用
app = FastAPI(
    title="LLM Wiki",
    version="2.0.0",
    description="LLM-powered Knowledge Base (Karpathy Style)",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 安装日志处理器
from app.api.logs import install_ui_handler
install_ui_handler(level=logging.DEBUG)

# 注册 API 路由
from app.api import config_router, wiki_router, query_router, compile_router, logs_router, ingest_router, chat_router, confidence_router, graph_router, memory_router

app.include_router(config_router, prefix="/api")
app.include_router(wiki_router, prefix="/api")
app.include_router(query_router, prefix="/api")
app.include_router(compile_router, prefix="/api")
app.include_router(logs_router, prefix="/api")
app.include_router(ingest_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(confidence_router, prefix="/api")
app.include_router(graph_router, prefix="/api")
app.include_router(memory_router, prefix="/api")


@app.get("/")
async def index():
    """返回前端页面"""
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(
            str(index_file),
            media_type="text/html",
            headers={"Cache-Control": "no-cache"}
        )
    return {"message": "LLM Wiki API", "docs": "/docs"}


@app.get("/api")
async def api_root():
    """API 根路径"""
    return {
        "message": "LLM Wiki API",
        "version": "2.0.0",
        "docs": "/docs",
        "structure": {
            "raw": "原始资料目录",
            "wiki": "编译后的知识条目",
            "templates": "LLM prompt 模板",
            "tools": "CLI 工具集",
        },
        "endpoints": [
            "GET  /api/config",
            "POST /api/config",
            "POST /api/config/test",
            "GET  /api/wiki/graph",
            "GET  /api/wiki/entry/{name}",
            "GET  /api/wiki/index",
            "GET  /api/search?q=...",
            "POST /api/ask",
            "GET  /api/compile/status",
            "POST /api/compile",
            "GET  /api/compile/stream",
            "GET  /api/logs",
            "GET  /api/logs/stream",
        ],
    }


@app.get("/assets/{file_path:path}")
async def serve_assets(file_path: str):
    """静态资源服务"""
    full_path = STATIC_DIR / "assets" / file_path
    if full_path.exists() and full_path.is_file():
        mime_type, _ = guess_type(str(full_path))
        if mime_type is None:
            mime_type = "application/octet-stream"
        with open(full_path, "rb") as f:
            content = f.read()
        return Response(
            content=content,
            media_type=mime_type,
            headers={"Cache-Control": "public, max-age=31536000"}
        )
    return Response(content=b"Not found", status_code=404)


@app.get("/{path:path}")
async def spa_fallback(path: str):
    """SPA fallback"""
    if path.startswith("api/"):
        from fastapi import HTTPException
        raise HTTPException(404)

    # SPA fallback - 返回 index.html
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(
            str(index_file),
            media_type="text/html",
            headers={"Cache-Control": "no-cache"}
        )
    return {"error": "Not found"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
