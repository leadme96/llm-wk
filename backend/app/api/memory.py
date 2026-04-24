"""记忆管理 API"""
import asyncio
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/memory", tags=["memory"])

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))


class MigrateResponse(BaseModel):
    """迁移响应"""
    migrated: int
    details: list


class LayerResponse(BaseModel):
    """层级响应"""
    layer: str
    entry: str


class StatsResponse(BaseModel):
    """统计响应"""
    working: dict
    episodic: dict
    core: dict
    tier1: dict
    tier2: dict
    tier3: dict


def _get_memory_manager():
    from tools.memory_manager import MemoryManager
    return MemoryManager()


def _get_forgetting_engine():
    from tools.forgetting import ForgettingEngine
    return ForgettingEngine()


# ========== Memory Layer ==========

@router.post("/migrate")
async def migrate_layers():
    """
    手动触发层迁移。

    Returns:
        迁移结果
    """
    def _run():
        manager = _get_memory_manager()
        return manager.run_migration()

    result = await asyncio.to_thread(_run)
    return result


@router.post("/lock/{name}", response_model=LayerResponse)
async def lock_entry(name: str):
    """
    锁定条目到 core 层。

    Args:
        name: 条目名称

    Returns:
        LayerResponse

    Raises:
        HTTPException: 条目不存在 (404)
    """
    import re
    import yaml

    entry_path = ROOT / "wiki" / f"{name}.md"
    if not entry_path.exists():
        raise HTTPException(status_code=404, detail="Entry not found")

    def _lock():
        content = entry_path.read_text(encoding="utf-8", errors="ignore")
        fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if fm_match:
            frontmatter = yaml.safe_load(fm_match.group(1))
            if "confidence" not in frontmatter:
                frontmatter["confidence"] = {}
            frontmatter["confidence"]["locked"] = True

            new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
            new_content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
            entry_path.write_text(new_content, encoding="utf-8")

        # 迁移到 core
        manager = _get_memory_manager()
        current_layer = manager.get_layer(name)
        manager.migrate(name, current_layer, "core")

    await asyncio.to_thread(_lock)

    return LayerResponse(layer="core", entry=name)


@router.post("/unlock/{name}", response_model=LayerResponse)
async def unlock_entry(name: str):
    """
    解锁条目。

    Args:
        name: 条目名称

    Returns:
        LayerResponse

    Raises:
        HTTPException: 条目不存在 (404)
    """
    import re
    import yaml

    entry_path = ROOT / "wiki" / f"{name}.md"
    if not entry_path.exists():
        raise HTTPException(status_code=404, detail="Entry not found")

    def _unlock():
        content = entry_path.read_text(encoding="utf-8", errors="ignore")
        fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        new_layer = "tier3"

        if fm_match:
            frontmatter = yaml.safe_load(fm_match.group(1))
            if frontmatter and "confidence" in frontmatter:
                frontmatter["confidence"]["locked"] = False

                # 根据置信度确定新层级
                base_score = frontmatter["confidence"].get("base_score", 0.6)
                if base_score > 0.8:
                    new_layer = "tier1"
                elif base_score >= 0.5:
                    new_layer = "tier2"

                new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
                new_content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
                entry_path.write_text(new_content, encoding="utf-8")

        # 迁移到对应层级
        manager = _get_memory_manager()
        manager.migrate(name, "core", new_layer)

        return new_layer

    new_layer = await asyncio.to_thread(_unlock)

    return LayerResponse(layer=new_layer, entry=name)


@router.get("/stats")
async def get_memory_stats():
    """
    获取各层统计。

    Returns:
        统计信息
    """
    def _stats():
        manager = _get_memory_manager()
        return manager.get_stats()

    return await asyncio.to_thread(_stats)


# ========== Forgetting Curve ==========

@router.post("/decay")
async def trigger_decay(dry_run: bool = False):
    """
    手动触发衰减。

    Args:
        dry_run: 预览模式

    Returns:
        衰减结果
    """
    def _run():
        engine = _get_forgetting_engine()
        return engine.run_daily_decay(dry_run=dry_run)

    return await asyncio.to_thread(_run)


@router.post("/archive")
async def trigger_archive(dry_run: bool = False):
    """
    手动触发归档。

    Args:
        dry_run: 预览模式

    Returns:
        归档结果
    """
    def _run():
        engine = _get_forgetting_engine()
        return engine.run_archive(dry_run=dry_run)

    return await asyncio.to_thread(_run)


@router.get("/candidates")
async def get_archive_candidates():
    """
    获取归档候选条目。

    Returns:
        候选列表
    """
    def _run():
        engine = _get_forgetting_engine()
        stats = engine.get_stats()
        return {"candidates_count": stats.get("archive_candidates", 0)}

    return await asyncio.to_thread(_run)


# ========== Session ==========

@router.post("/session/close")
async def close_session():
    """
    关闭当前会话。

    Returns:
        归档结果
    """
    def _run():
        manager = _get_memory_manager()
        return manager.close_session()

    return await asyncio.to_thread(_run)


@router.get("/session")
async def get_current_session():
    """
    获取当前会话信息。

    Returns:
        会话信息
    """
    def _run():
        manager = _get_memory_manager()
        session = manager.get_current_session()
        return session or {"session_id": None, "message": "No active session"}

    return await asyncio.to_thread(_run)
