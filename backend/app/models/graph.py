"""图谱模型"""
from pydantic import BaseModel, Field
from typing import List, Optional


class GraphNode(BaseModel):
    """图谱节点"""
    id: str
    label: str
    type: str = "entry"  # entry, stub, answer
    description: Optional[str] = None
    link_count: int = 0
    cited_count: int = 0


class GraphEdge(BaseModel):
    """图谱边"""
    source: str
    target: str


class GraphData(BaseModel):
    """完整图谱数据"""
    nodes: List[GraphNode] = Field(default_factory=list)
    edges: List[GraphEdge] = Field(default_factory=list)
