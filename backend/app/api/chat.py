"""Chat API — 多轮对话（SSE 流式 + 思考过程）"""
import json
import sys
from pathlib import Path
from typing import AsyncGenerator

import yaml
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

router = APIRouter()

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WIKI_DIR = ROOT / "wiki"
TEMPLATES_DIR = ROOT / "templates"
sys.path.insert(0, str(ROOT))

# 思考过程预算 token 数
THINKING_BUDGET = 4000


def _load_config() -> dict:
    cfg_file = ROOT / "config.yaml"
    if cfg_file.exists():
        return yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    return {}


async def _stream_chat(
    message: str,
    history: list[dict],
    wiki_dir: Path,
    config: dict,
) -> AsyncGenerator[str, None]:
    """SSE 流式生成回复（含思考过程）"""
    from tools.ask import build_context
    from tools.llm_client import LLMClient

    language = config.get("wiki", {}).get("language", "zh")

    # 搜索 wiki 获取相关上下文
    context_text, source_files = build_context(message, wiki_dir)
    if not context_text:
        context_text = "（知识库为空，请先摄入并编译资料）"

    system_prompt = (
        f"你是一位知识库助手。语言：{language}\n\n"
        f"以下是与用户问题相关的知识库条目，请基于这些内容回答：\n\n"
        f"<wiki_entries>\n{context_text}\n</wiki_entries>\n\n"
        "如果知识库中没有相关内容，请如实说明。回答时可以引用条目标题。"
    )

    # 构建消息历史
    messages = []
    for msg in history:
        role = msg.get("role")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    # 添加当前用户消息
    messages.append({"role": "user", "content": message})

    # 创建 LLM 客户端
    client = LLMClient(config, tool="ask")
    max_tokens = config.get("llm", {}).get("max_tokens_by_tool", {}).get("ask")

    # 发送来源信息
    yield f"data: {json.dumps({'type': 'sources', 'sources': source_files}, ensure_ascii=False)}\n\n"

    # 流式调用 API（启用 extended thinking）
    try:
        import anthropic
    except ImportError:
        raise ImportError("请安装 anthropic SDK")

    kwargs = {
        "model": client.model,
        "max_tokens": max_tokens or client.max_tokens,
        "messages": messages,
        "system": system_prompt,
        "thinking": {"type": "enabled", "budget_tokens": THINKING_BUDGET},
    }

    with client.client.messages.stream(**kwargs) as stream:
        for event in stream:
            if event.type == "content_block_delta":
                delta = event.delta
                if hasattr(delta, "type"):
                    if delta.type == "thinking_delta":
                        # 思考过程
                        thinking = getattr(delta, "thinking", "")
                        if thinking:
                            yield f"data: {json.dumps({'type': 'thinking', 'text': thinking}, ensure_ascii=False)}\n\n"
                    elif delta.type == "text_delta":
                        # 正文回复
                        text = getattr(delta, "text", "")
                        if text:
                            yield f"data: {json.dumps({'type': 'text', 'text': text}, ensure_ascii=False)}\n\n"
            elif event.type == "message_delta":
                pass  # token 统计在最终 message 中
            elif event.type == "message_start":
                pass  # 初始信息

    # 获取最终消息和统计
    final_message = stream.get_final_message()
    input_tokens = final_message.usage.input_tokens
    output_tokens = final_message.usage.output_tokens

    # 计算费用（包含 thinking tokens）
    cost = client._calc_cost(input_tokens, output_tokens)
    client._calls += 1
    client._input_tokens += input_tokens
    client._output_tokens += output_tokens
    client._cost_usd += cost

    summary = client.get_cost_summary()

    # 发送完成事件
    yield f"data: {json.dumps({'type': 'done', 'tokens': {'input': summary['input_tokens'], 'output': summary['output_tokens']}, 'cost_usd': round(summary['cost_usd'], 5)}, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(body: dict):
    """多轮对话（非流式，保持向后兼容）"""
    message = (body.get("message") or "").strip()
    if not message:
        raise HTTPException(400, "message is required")

    history = body.get("history") or []

    from tools.ask import build_context
    from tools.llm_client import LLMClient

    config = _load_config()
    language = config.get("wiki", {}).get("language", "zh")

    context_text, source_files = build_context(message, WIKI_DIR)
    if not context_text:
        context_text = "（知识库为空，请先摄入并编译资料）"

    system_prompt = (
        f"你是一位知识库助手。语言：{language}\n\n"
        f"以下是与用户问题相关的知识库条目，请基于这些内容回答：\n\n"
        f"<wiki_entries>\n{context_text}\n</wiki_entries>\n\n"
        "如果知识库中没有相关内容，请如实说明。回答时可以引用条目标题。"
    )

    messages = []
    for msg in history:
        role = msg.get("role")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": message})

    import asyncio
    client = LLMClient(config, tool="ask")
    max_tokens = config.get("llm", {}).get("max_tokens_by_tool", {}).get("ask")
    reply = await asyncio.to_thread(
        client.call_with_history, messages, system=system_prompt, max_tokens=max_tokens
    )

    summary = client.get_cost_summary()

    return {
        "reply": reply,
        "sources": source_files,
        "cost_usd": round(summary["cost_usd"], 5),
        "tokens": {
            "input": summary["input_tokens"],
            "output": summary["output_tokens"],
        },
    }


@router.post("/chat/stream")
async def chat_stream(body: dict):
    """多轮对话（SSE 流式，含思考过程）"""
    message = (body.get("message") or "").strip()
    if not message:
        raise HTTPException(400, "message is required")

    history = body.get("history") or []
    config = _load_config()

    return StreamingResponse(
        _stream_chat(message, history, WIKI_DIR, config),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
