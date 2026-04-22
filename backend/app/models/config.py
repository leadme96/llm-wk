"""配置模型"""
from pydantic import BaseModel, Field
from typing import Optional, Dict


class LLMConfig(BaseModel):
    """LLM 配置"""
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 4096
    retry_count: int = 3
    retry_delay_base: int = 2
    model_by_tool: Dict[str, str] = Field(default_factory=dict)
    max_tokens_by_tool: Dict[str, int] = Field(default_factory=dict)
    pricing: Dict[str, Dict[str, float]] = Field(default_factory=dict)


class WikiConfig(BaseModel):
    """Wiki 配置"""
    language: str = "zh"
    min_entry_length: int = 100


class PathsConfig(BaseModel):
    """路径配置"""
    raw: str = "raw"
    state: str = ".state"
    templates: str = "templates"
    wiki: str = "wiki"


class ConfigModel(BaseModel):
    """完整配置模型"""
    api_key: Optional[str] = None
    auth_mode: str = "auto"
    base_url: Optional[str] = None
    llm: LLMConfig = Field(default_factory=LLMConfig)
    wiki: WikiConfig = Field(default_factory=WikiConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    compile: Dict = Field(default_factory=lambda: {"git_auto_commit": False, "max_file_size_kb": 50})
