"""知识图谱 API"""
import asyncio
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/graph", tags=["graph"])

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))


class EntityResponse(BaseModel):
    """实体响应模型"""
    id: str
    entity_type: str
    confidence: float
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class RelationItem(BaseModel):
    """关系项模型"""
    entity: str
    relation_type: str
    direction: str


class TraverseItem(BaseModel):
    """遍历项模型"""
    entity: str
    depth: int
    entity_type: str


class RebuildResponse(BaseModel):
    """重建响应模型"""
    entities: int
    relations: int
    message: str


def _get_graph_store():
    """获取 GraphStore 实例"""
    from tools.graph_store import GraphStore
    return GraphStore(str(ROOT / ".state" / "graph.db"))


@router.get("/entity/{name}", response_model=EntityResponse)
async def get_entity(name: str):
    """
    获取实体详情。

    Args:
        name: 实体名称

    Returns:
        EntityResponse: 实体详情

    Raises:
        HTTPException: 实体不存在 (404)
    """
    def _get():
        store = _get_graph_store()
        entity = store.get_entity(name)
        store.close()
        return entity

    entity = await asyncio.to_thread(_get)
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    return EntityResponse(**entity)


@router.get("/relations/{name}")
async def get_relations(name: str, direction: str = "both"):
    """
    获取实体的关系。

    Args:
        name: 实体名称
        direction: 方向 (in/out/both)

    Returns:
        list[RelationItem]: 关系列表

    Raises:
        HTTPException: 实体不存在 (404)
    """
    def _get():
        store = _get_graph_store()
        entity = store.get_entity(name)
        if not entity:
            return None
        neighbors = store.get_neighbors(name, direction)
        store.close()
        return neighbors

    result = await asyncio.to_thread(_get)
    if result is None:
        raise HTTPException(status_code=404, detail="Entity not found")

    return [RelationItem(**r) for r in result]


@router.get("/traverse")
async def traverse_graph(
    start: str,
    depth: int = 2,
    mode: str = "bfs"
):
    """
    图遍历。

    Args:
        start: 起始实体
        depth: 遍历深度 (1-5)
        mode: 遍历模式 (bfs/dfs)

    Returns:
        list[TraverseItem]: 遍历结果

    Raises:
        HTTPException: 参数无效 (400)
        HTTPException: 起始实体不存在 (404)
    """
    if depth < 1 or depth > 5:
        raise HTTPException(status_code=400, detail="depth must be between 1 and 5")
    if mode not in ("bfs", "dfs"):
        raise HTTPException(status_code=400, detail="mode must be bfs or dfs")

    def _traverse():
        store = _get_graph_store()
        entity = store.get_entity(start)
        if not entity:
            return None
        result = store.traverse(start, depth, mode)
        store.close()
        return result

    result = await asyncio.to_thread(_traverse)
    if result is None:
        raise HTTPException(status_code=404, detail="Start entity not found")

    return [TraverseItem(**r) for r in result]


@router.post("/rebuild", response_model=RebuildResponse)
async def rebuild_graph():
    """
    重建图索引。

    Returns:
        RebuildResponse: 重建结果
    """
    def _rebuild():
        store = _get_graph_store()
        result = store.rebuild_from_wiki(str(ROOT / "wiki"))
        store.close()
        return result

    result = await asyncio.to_thread(_rebuild)

    return RebuildResponse(
        entities=result["entities"],
        relations=result["relations"],
        message=f"Graph rebuilt successfully: {result['entities']} entities, {result['relations']} relations"
    )


@router.get("/stats")
async def get_graph_stats():
    """
    获取图统计信息。

    Returns:
        dict: 统计信息
    """
    def _stats():
        store = _get_graph_store()
        stats = store.get_stats()
        store.close()
        return stats

    return await asyncio.to_thread(_stats)
