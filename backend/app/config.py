"""配置管理"""
from pathlib import Path
from typing import Optional

import yaml


class Config:
    """应用配置"""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or Path("config.yaml")
        self._data = self._load()

    def _load(self) -> dict:
        if self.config_path.exists():
            return yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        return {}

    def save(self):
        self.config_path.write_text(
            yaml.dump(self._data, allow_unicode=True, default_flow_style=False),
            encoding="utf-8"
        )

    @property
    def wiki_dir(self) -> Path:
        return Path(self._data.get("paths", {}).get("wiki", "wiki"))

    @property
    def raw_dir(self) -> Path:
        return Path(self._data.get("paths", {}).get("raw", "raw"))

    @property
    def state_dir(self) -> Path:
        return Path(self._data.get("paths", {}).get("state", ".state"))

    @property
    def templates_dir(self) -> Path:
        return Path(self._data.get("paths", {}).get("templates", "templates"))

    @property
    def language(self) -> str:
        return self._data.get("wiki", {}).get("language", "zh")

    def get(self, key: str, default=None):
        return self._data.get(key, default)


# 全局配置实例
config = Config()
