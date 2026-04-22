"""配置 API — 读写 config.yaml，验证 API Key"""
import asyncio
import time
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

router = APIRouter()

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent.parent
CONFIG_FILE = ROOT / "config.yaml"


def _load() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")) or {}


def _save(cfg: dict):
    CONFIG_FILE.write_text(yaml.dump(cfg, allow_unicode=True, default_flow_style=False), encoding="utf-8")


@router.get("/config")
async def get_config():
    cfg = _load()
    return {
        "api_key_set": bool((cfg.get("api_key") or "").strip()),
        "model": cfg.get("llm", {}).get("model", ""),
        "language": cfg.get("wiki", {}).get("language", "zh"),
        "git_auto_commit": cfg.get("compile", {}).get("git_auto_commit", False),
        "base_url": cfg.get("base_url", ""),
        "auth_mode": cfg.get("auth_mode", "auto"),
    }


@router.post("/config")
async def set_config(body: dict):
    cfg = _load()
    if "api_key" in body:
        cfg["api_key"] = body["api_key"].strip()
    if "model" in body:
        cfg.setdefault("llm", {})["model"] = body["model"]
    if "git_auto_commit" in body:
        cfg.setdefault("compile", {})["git_auto_commit"] = bool(body["git_auto_commit"])
    if "base_url" in body:
        cfg["base_url"] = body["base_url"].strip()
    if "auth_mode" in body:
        valid_modes = ("local", "cc", "auto")
        mode = body["auth_mode"].strip().lower()
        if mode not in valid_modes:
            raise HTTPException(400, f"auth_mode must be one of: {', '.join(valid_modes)}")
        cfg["auth_mode"] = mode
    _save(cfg)
    return {"ok": True}


@router.post("/config/test")
async def test_config():
    """用一个极小的请求验证 API Key 是否可用"""
    import sys
    sys.path.insert(0, str(ROOT))
    from app.infrastructure.llm_client import LLMClient
    cfg = _load()
    if cfg.get("auth_mode", "auto") != "cc":
        if not (cfg.get("api_key") or "").strip():
            import os
            if not os.environ.get("ANTHROPIC_API_KEY"):
                return {"ok": False, "error": "API Key 未设置"}
    try:
        client = LLMClient(cfg)
        t0 = time.time()
        await asyncio.to_thread(client.call, "Reply with just the word: OK", max_tokens=5)
        latency_ms = int((time.time() - t0) * 1000)
        return {
            "ok": True,
            "model": cfg.get("llm", {}).get("model", ""),
            "latency_ms": latency_ms,
            "auth_mode": getattr(client, "_auth_mode_used", "unknown"),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
