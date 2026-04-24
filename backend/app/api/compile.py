"""编译 API — 调用 compile_wiki.py，SSE 推送进度"""
import asyncio
import json
import logging
import sys
import time
from pathlib import Path
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter()

ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))

# 全局编译状态
_compile_state = {
    "running": False,
    "last_run": None,
    "log": [],
    "total": 0,
    "completed": 0,
}


@router.get("/compile/status")
async def compile_status():
    """返回编译状态"""
    # 统计待编译
    pending = 0
    raw_dir = ROOT / "raw"
    if raw_dir.exists():
        try:
            from tools.state import StateManager
            state = StateManager(str(ROOT / ".state"))
            pending = len(state.get_unprocessed_files(str(raw_dir)))
        except Exception:
            pass

    # 编译中时用实时进度，否则 total = pending
    if _compile_state["running"]:
        total = _compile_state["total"]
        completed = _compile_state["completed"]
    else:
        total = pending
        completed = 0

    return {
        "running": _compile_state["running"],
        "files_pending": pending,
        "total": total,
        "completed": completed,
    }


@router.get("/compile/pending")
async def get_pending_files():
    """获取待编译文件列表"""
    raw_dir = ROOT / "raw"
    if not raw_dir.exists():
        return {"files": []}

    try:
        from tools.state import StateManager
        state = StateManager(str(ROOT / ".state"))
        pending = state.get_unprocessed_files(str(raw_dir))

        files = []
        for f in pending:
            path = Path(f)
            files.append({
                "path": f,
                "name": path.name,
                "dir": path.parent.name,
            })

        return {"files": files}
    except Exception as e:
        return {"files": [], "error": str(e)}


@router.post("/compile")
async def start_compile(body: dict = {}):
    """启动编译"""
    if _compile_state["running"]:
        return {"ok": False, "reason": "already running"}

    _compile_state["running"] = True
    _compile_state["log"] = []

    # 支持指定文件列表
    files = body.get("files", [])
    mode = body.get("mode", "incremental")

    # 后台运行编译
    asyncio.create_task(_run_compile(full=(mode == "full"), files=files))

    return {"ok": True, "mode": mode, "files": len(files) if files else "all"}


async def _run_compile(full: bool = False, files: list = None):
    """执行编译"""
    try:
        from tools.compile_wiki import run_compile

        def progress_callback(msg: str, data: dict):
            _compile_state["log"].append(msg)
            if data.get("status") == "ok":
                _compile_state["completed"] += 1
            if len(_compile_state["log"]) > 200:
                _compile_state["log"] = _compile_state["log"][-200:]

        # 确定待编译文件
        raw_dir = ROOT / "raw"
        if files:
            # 指定文件列表
            pending = [f for f in files if Path(f).exists()]
            _compile_state["total"] = len(pending)
            _compile_state["completed"] = 0
        elif raw_dir.exists():
            from tools.state import StateManager
            state = StateManager(str(ROOT / ".state"))
            pending = state.get_unprocessed_files(str(raw_dir))
            _compile_state["total"] = len(pending)
            _compile_state["completed"] = 0
        else:
            pending = []

        result = await asyncio.to_thread(
            run_compile,
            full=full,
            config_path=str(ROOT / "config.yaml"),
            progress_callback=progress_callback,
            files=pending if files else None,
        )

        _compile_state["log"].append(
            f"✓ 编译完成: {result['success']} 成功, {result['failed']} 失败, 费用 ${result['cost_usd']:.4f}"
        )
        _compile_state["last_run"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    except Exception as e:
        _compile_state["log"].append(f"✗ 编译错误: {e}")
    finally:
        _compile_state["running"] = False


async def _sse_generator() -> AsyncGenerator[str, None]:
    """SSE 流：推送进度和日志"""
    last_idx = 0
    sent_done = False

    while True:
        # 推送进度
        progress_data = json.dumps({
            "type": "progress",
            "running": _compile_state["running"],
            "total": _compile_state["total"],
            "completed": _compile_state["completed"],
        })
        yield f"data: {progress_data}\n\n"

        # 推送日志
        log = _compile_state["log"]
        if len(log) > last_idx:
            for line in log[last_idx:]:
                data = json.dumps({"type": "log", "line": line})
                yield f"data: {data}\n\n"
            last_idx = len(log)

        if not _compile_state["running"] and not sent_done:
            data = json.dumps({"type": "done"})
            yield f"data: {data}\n\n"
            sent_done = True
            break

        await asyncio.sleep(0.3)


@router.get("/compile/stream")
async def compile_stream():
    """SSE 流式输出编译进度"""
    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
