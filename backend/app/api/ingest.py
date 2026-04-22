"""Ingest API — PDF 上传、网页抓取、Stub 填充"""
import asyncio
import logging
import sys
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form

logger = logging.getLogger(__name__)

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))

router = APIRouter(tags=["ingest"])

# 导入编译状态（与 compile.py 共享）
from app.api.compile import _compile_state, _run_compile


@router.post("/clip")
async def clip_url(url: str = Form(...), auto_compile: bool = Form(True)):
    """
    抓取网页 URL 并保存到 raw/articles/。

    使用 markitdown 将网页内容转换为 Markdown。
    auto_compile: 抓取成功后自动触发编译（默认 True）
    """
    # 校验 URL
    if not url or not url.startswith(('http://', 'https://')):
        raise HTTPException(400, "无效的 URL")

    try:
        from tools.clip import run_clip

        result = await asyncio.to_thread(run_clip, url)

        if not result.get("success"):
            raise HTTPException(500, result.get("error", "抓取失败"))

        # 自动触发编译
        if auto_compile and not _compile_state["running"]:
            _compile_state["running"] = True
            _compile_state["log"] = [f"📥 新内容已摄入: {result['filename']}"]
            asyncio.create_task(_run_compile(full=False))
            logger.info(f"Auto-compile triggered after clip: {result['filename']}")

        return {
            "ok": True,
            "filename": result["filename"],
            "title": result["title"],
            "chars": result["chars"],
            "filepath": result["filepath"],
            "compiling": auto_compile and not _compile_state.get("was_running", False),
        }

    except Exception as e:
        logger.error(f"Clip URL failed: {e}")
        raise HTTPException(500, str(e))


@router.post("/pdf/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    save_to_raw: bool = Form(True),
    auto_compile: bool = Form(True),
):
    """
    上传 PDF 文件并转换为 Markdown。

    使用 markitdown 将 PDF 内容转换为 Markdown。
    文件会被保存到 raw/articles/ 目录。
    auto_compile: 上传成功后自动触发编译（默认 True）
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "请上传 PDF 文件")

    # 检查文件大小
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:  # 50MB
        raise HTTPException(400, "文件过大，最大 50MB")

    # 保存临时文件
    temp_dir = ROOT / ".tmp"
    temp_dir.mkdir(exist_ok=True)
    temp_path = temp_dir / file.filename

    try:
        temp_path.write_bytes(content)

        # 使用 markitdown 转换
        from tools.clip import run_clip_file

        result = await asyncio.to_thread(run_clip_file, str(temp_path))

        if not result.get("success"):
            raise HTTPException(400, result.get("error", "转换失败"))

        # 自动触发编译
        if auto_compile and not _compile_state["running"]:
            _compile_state["running"] = True
            _compile_state["log"] = [f"📥 新内容已摄入: {result['filename']}"]
            asyncio.create_task(_run_compile(full=False))
            logger.info(f"Auto-compile triggered after PDF upload: {result['filename']}")

        return {
            "ok": True,
            "filename": result["filename"],
            "title": result["title"],
            "chars": result["chars"],
            "saved_path": result["filepath"],
            "compiling": auto_compile and not _compile_state.get("was_running", False),
        }

    except Exception as e:
        logger.error(f"PDF upload failed: {e}")
        raise HTTPException(500, str(e))
    finally:
        # 清理临时文件
        if temp_path.exists():
            temp_path.unlink()


@router.get("/stubs")
async def list_stubs():
    """
    获取所有 stub 条目列表。
    """
    try:
        from tools.stub_fill import find_stubs

        stubs = await asyncio.to_thread(find_stubs)

        return {
            "stubs": [name for name, path in stubs],
            "count": len(stubs),
        }

    except Exception as e:
        logger.error(f"List stubs failed: {e}")
        raise HTTPException(500, str(e))


@router.post("/stubs/fill")
async def fill_stubs(
    limit: int = 10,
    dry_run: bool = False,
):
    """
    填充 stub 条目。

    使用 LLM 自动生成 stub 条目的内容。
    """
    try:
        from tools.stub_fill import run_stub_fill

        result = await asyncio.to_thread(
            run_stub_fill,
            dry_run=dry_run,
            limit=limit,
        )

        return {
            "ok": True,
            "found": result["found"],
            "filled": result["filled"],
            "failed": result["failed"],
            "cost_usd": result["cost_usd"],
        }

    except Exception as e:
        logger.error(f"Fill stubs failed: {e}")
        raise HTTPException(500, str(e))


@router.post("/generate")
async def generate_content(
    topic: str = Form(...),
    type: str = Form("report"),
):
    """
    生成内容。

    根据主题关键词生成报告、幻灯片或摘要。
    """
    try:
        from tools.search import search_wiki

        # 搜索相关条目作为上下文
        results = await asyncio.to_thread(search_wiki, topic, str(ROOT / "wiki"), 5)

        context_parts = []
        for r in results:
            fp = Path(r["filepath"])
            if fp.exists():
                content = fp.read_text(encoding="utf-8", errors="ignore")[:1000]
                context_parts.append(f"=== {r['title']} ===\n{content}")

        context = "\n\n".join(context_parts) if context_parts else "（暂无相关条目）"

        # 构建 prompt
        type_prompts = {
            "report": "请撰写一篇完整的知识报告，包含背景、核心概念、关键要点、应用场景。",
            "slides": "请生成 Marp 格式的幻灯片内容，每页一个核心观点，使用 --- 分隔。",
            "brief": "请用一段话（100-200字）总结该主题的核心内容。",
        }

        prompt = f"""主题：{topic}

相关上下文：
{context}

要求：{type_prompts.get(type, type_prompts['report'])}

请直接输出内容："""

        # 调用 LLM
        from tools.llm_client import LLMClient
        import yaml

        config_path = ROOT / "config.yaml"
        config = yaml.safe_load(config_path.read_text()) if config_path.exists() else {}
        client = LLMClient(config, tool="brief" if type == "brief" else "report")

        content = client.call(prompt, max_tokens=4000 if type == "report" else 2000)
        summary = client.get_cost_summary()

        return {
            "ok": True,
            "topic": topic,
            "type": type,
            "content": content,
            "cost_usd": summary["cost_usd"],
        }

    except Exception as e:
        logger.error(f"Generate content failed: {e}")
        raise HTTPException(500, str(e))
