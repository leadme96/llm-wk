"""条目模型"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class EntryMeta(BaseModel):
    """条目元数据"""
    title: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    related_concepts: List[str] = Field(default_factory=list)
    last_updated: Optional[str] = None
    source_type: Optional[str] = None


class SearchResult(BaseModel):
    """搜索结果"""
    filename: str
    title: str
    score: float
    snippet: str
    filepath: Optional[str] = None


class EntryModel(BaseModel):
    """条目模型"""
    name: str
    label: Optional[str] = None
    frontmatter: Dict[str, Any] = Field(default_factory=dict)
    body_md: str = ""
    body_html: Optional[str] = None
    links: List[str] = Field(default_factory=list)
    backlinks: List[str] = Field(default_factory=list)
