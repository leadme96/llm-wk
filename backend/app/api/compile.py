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
}


async def check_and_start_compile():
    """检查待编译文件并启动编译（供 startup 调用）"""
    import asyncio

    logging.info("[Startup] check_and_start_compile() 被调用")

    raw_dir = ROOT / "raw"
    if not raw_dir.exists():
        logging.info("[Startup] raw 目录不存在")
        return

    try:
        from tools.state import StateManager

        state = StateManager(str(ROOT / ".state"))
        pending = state.get_unprocessed_files(str(raw_dir))

        logging.info(f"[Startup] 发现 {len(pending)} 个待编译文件")

        if pending:
            _compile_state["running"] = True
            _compile_state["log"] = [f"🚀 启动时发现 {len(pending)} 个待编译文件"]
            logging.info(f"[Startup] 启动后台编译任务")
            asyncio.create_task(_run_compile(full=False))
    except Exception as e:
        logging.error(f"[Startup] 检查待编译文件失败: {e}")


@router.get("/compile/status")
async def compile_status():
    """返回编译状态"""
    state_file = ROOT / ".state" / "processed_files.json"
    processed_count = 0
    if state_file.exists():
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
            processed_count = len(data)
        except Exception:
            pass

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

    # 读取累计花费
    cost_total = 0.0
    checkpoint_file = ROOT / ".state" / "checkpoints.json"
    if checkpoint_file.exists():
        try:
            ckpt = json.loads(checkpoint_file.read_text(encoding="utf-8"))
            if isinstance(ckpt, dict):
                last = ckpt.get("last_compile", {})
                cost_total = last.get("cost_usd", 0.0)
        except Exception:
            pass

    return {
        "running": _compile_state["running"],
        "last_run": _compile_state["last_run"],
        "files_pending": pending,
        "cost_total_usd": cost_total,
    }


@router.post("/compile")
async def start_compile(body: dict = {}):
    """启动编译"""
    if _compile_state["running"]:
        return {"ok": False, "reason": "already running"}

    _compile_state["running"] = True
    _compile_state["log"] = []
    mode = body.get("mode", "incremental")

    # 后台运行编译
    asyncio.create_task(_run_compile(full=(mode == "full")))

    return {"ok": True, "mode": mode}


async def _run_compile(full: bool = False):
    """执行编译"""
    try:
        from tools.compile_wiki import run_compile

        def progress_callback(msg: str, data: dict):
            _compile_state["log"].append(msg)
            if len(_compile_state["log"]) > 200:
                _compile_state["log"] = _compile_state["log"][-200:]

        result = await asyncio.to_thread(
            run_compile,
            full=full,
            progress_callback=progress_callback,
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
    """SSE 流：推送日志行"""
    last_idx = 0
    sent_done = False

    while True:
        log = _compile_state["log"]
        if len(log) > last_idx:
            for line in log[last_idx:]:
                data = json.dumps({"type": "log", "line": line})
                yield f"data: {data}\n\n"
            last_idx = len(log)

        if not _compile_state["running"] and not sent_done:
            data = json.dumps({
                "type": "done",
                "last_run": _compile_state["last_run"],
            })
            yield f"data: {data}\n\n"
            sent_done = True
            break

        await asyncio.sleep(0.5)


@router.get("/compile/stream")
async def compile_stream():
    """SSE 流式输出编译进度"""
    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
