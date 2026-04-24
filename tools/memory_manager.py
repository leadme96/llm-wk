#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分层记忆管理器 — 仿生学四层记忆架构。

用法：
  python tools/memory_manager.py --init       # 初始化目录结构
  python tools/memory_manager.py --migrate    # 执行层迁移
  python tools/memory_manager.py --stats      # 输出统计
"""

import json
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class MemoryManager:
    """分层记忆管理器"""

    DEFAULT_CONFIG = {
        "working": {
            "max_items": 100,
            "session_timeout_minutes": 30,
        },
        "episodic": {
            "retention_days": 7,
        },
        "semantic": {
            "tier1_threshold": 0.8,
            "tier2_threshold": 0.5,
            "migration_access_threshold": 10,
            "migration_days": 30,
        },
    }

    def __init__(self, state_dir: str = None, config: dict = None):
        """
        初始化记忆管理器。

        Args:
            state_dir: 状态目录路径
            config: 可选配置
        """
        self.state_dir = Path(state_dir) if state_dir else ROOT / ".state"
        self.memory_dir = self.state_dir / "memory"
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self._ensure_structure()

    def _ensure_structure(self):
        """确保目录结构存在"""
        # 四层目录
        for layer in ["working", "episodic", "semantic", "procedural"]:
            (self.memory_dir / layer).mkdir(parents=True, exist_ok=True)

        # semantic 子层级
        for tier in ["core", "tier1", "tier2", "tier3"]:
            (self.memory_dir / "semantic" / tier).mkdir(exist_ok=True)

        # procedural 子目录
        for subdir in ["patterns", "workflows"]:
            (self.memory_dir / "procedural" / subdir).mkdir(exist_ok=True)

    # ========== Working Memory ==========

    def create_session(self) -> dict:
        """
        创建新会话。

        Returns:
            会话字典
        """
        session = {
            "session_id": str(uuid.uuid4())[:8],
            "created_at": datetime.now().isoformat(),
            "last_activity_at": datetime.now().isoformat(),
            "queries": [],
            "accessed_entries": [],
            "context_window": 4096,
        }
        self._save_working_session(session)
        return session

    def get_current_session(self) -> Optional[dict]:
        """获取当前会话"""
        session_file = self.memory_dir / "working" / "current.json"
        if not session_file.exists():
            return None

        try:
            with open(session_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def update_session(self, query: str = None, entry: str = None) -> dict:
        """
        更新当前会话。

        Args:
            query: 查询文本（可选）
            entry: 访问条目（可选）

        Returns:
            更新后的会话
        """
        session = self.get_current_session()
        if not session:
            session = self.create_session()

        session["last_activity_at"] = datetime.now().isoformat()

        if query:
            session["queries"].append(query)
            # LRU 驱逐
            max_items = self.config["working"]["max_items"]
            if len(session["queries"]) > max_items:
                session["queries"] = session["queries"][-max_items:]

        if entry:
            if entry not in session["accessed_entries"]:
                session["accessed_entries"].append(entry)
            max_items = self.config["working"]["max_items"]
            if len(session["accessed_entries"]) > max_items:
                session["accessed_entries"] = session["accessed_entries"][-max_items:]

        self._save_working_session(session)
        return session

    def _save_working_session(self, session: dict):
        """保存工作会话"""
        session_file = self.memory_dir / "working" / "current.json"
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)

    def close_session(self) -> dict:
        """
        关闭当前会话，压缩到 episodic。

        Returns:
            结果字典
        """
        session = self.get_current_session()
        if not session:
            return {"archived_to": None, "message": "No active session"}

        # 追加到 episodic
        today = datetime.now().strftime("%Y-%m-%d")
        episodic_file = self.memory_dir / "episodic" / f"daily_{today}.json"

        if episodic_file.exists():
            with open(episodic_file, "r", encoding="utf-8") as f:
                daily_data = json.load(f)
        else:
            daily_data = {
                "date": today,
                "sessions": [],
                "hot_entries": [],
                "queries_count": 0,
            }

        daily_data["sessions"].append(session)
        daily_data["queries_count"] += len(session.get("queries", []))

        # 更新热点条目
        for entry in session.get("accessed_entries", []):
            if entry not in daily_data["hot_entries"]:
                daily_data["hot_entries"].append(entry)

        with open(episodic_file, "w", encoding="utf-8") as f:
            json.dump(daily_data, f, ensure_ascii=False, indent=2)

        # 清空 working
        session_file = self.memory_dir / "working" / "current.json"
        session_file.unlink(missing_ok=True)

        return {"archived_to": f"episodic/daily_{today}.json", "session_id": session["session_id"]}

    # ========== Episodic Memory ==========

    def archive_episodic_to_semantic(self) -> dict:
        """
        将 7 天前的 episodic 归档到 semantic。

        Returns:
            归档统计
        """
        retention_days = self.config["episodic"]["retention_days"]
        cutoff_date = datetime.now() - timedelta(days=retention_days)

        archived = []
        episodic_dir = self.memory_dir / "episodic"

        for daily_file in episodic_dir.glob("daily_*.json"):
            try:
                date_str = daily_file.stem.replace("daily_", "")
                file_date = datetime.strptime(date_str, "%Y-%m-%d")

                if file_date < cutoff_date:
                    # 读取并归档
                    with open(daily_file, "r", encoding="utf-8") as f:
                        daily_data = json.load(f)

                    # 更新 semantic 层索引
                    self._update_semantic_index(daily_data)

                    # 删除文件
                    daily_file.unlink()
                    archived.append(str(daily_file.name))

            except Exception:
                pass

        return {"archived": len(archived), "files": archived}

    def _update_semantic_index(self, daily_data: dict):
        """更新 semantic 层索引"""
        # 在每个 tier 下创建索引文件，记录条目
        for entry in daily_data.get("hot_entries", []):
            # 根据 confidence 确定层级
            tier = self._get_entry_tier(entry)
            tier_dir = self.memory_dir / "semantic" / tier

            index_file = tier_dir / "index.json"
            if index_file.exists():
                with open(index_file, "r", encoding="utf-8") as f:
                    index_data = json.load(f)
            else:
                index_data = {"entries": [], "updated_at": None}

            if entry not in index_data["entries"]:
                index_data["entries"].append(entry)
                index_data["updated_at"] = datetime.now().isoformat()

                with open(index_file, "w", encoding="utf-8") as f:
                    json.dump(index_data, f, ensure_ascii=False, indent=2)

    # ========== Semantic Memory ==========

    def _get_entry_tier(self, entry_name: str) -> str:
        """
        确定条目所属层级。

        Args:
            entry_name: 条目名称

        Returns:
            层级名称 (core/tier1/tier2/tier3)
        """
        wiki_file = ROOT / "wiki" / f"{entry_name}.md"
        if not wiki_file.exists():
            return "tier3"

        try:
            content = wiki_file.read_text(encoding="utf-8", errors="ignore")
            import re
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if fm_match:
                frontmatter = yaml.safe_load(fm_match.group(1))
                conf = frontmatter.get("confidence", {})

                if conf.get("locked", False):
                    return "core"

                base_score = conf.get("base_score", 0.6)
                tier1_threshold = self.config["semantic"]["tier1_threshold"]
                tier2_threshold = self.config["semantic"]["tier2_threshold"]

                if base_score > tier1_threshold:
                    return "tier1"
                elif base_score >= tier2_threshold:
                    return "tier2"
                else:
                    return "tier3"

        except Exception:
            pass

        return "tier3"

    def get_layer(self, entry_name: str) -> str:
        """
        获取条目所在层级。

        Args:
            entry_name: 条目名称

        Returns:
            层级名称
        """
        # 先检查 semantic 各层
        for tier in ["core", "tier1", "tier2", "tier3"]:
            index_file = self.memory_dir / "semantic" / tier / "index.json"
            if index_file.exists():
                with open(index_file, "r", encoding="utf-8") as f:
                    index_data = json.load(f)
                if entry_name in index_data.get("entries", []):
                    return tier

        # 检查 episodic
        for daily_file in (self.memory_dir / "episodic").glob("daily_*.json"):
            with open(daily_file, "r", encoding="utf-8") as f:
                daily_data = json.load(f)
            if entry_name in daily_data.get("hot_entries", []):
                return "episodic"

        # 检查 working
        session = self.get_current_session()
        if session and entry_name in session.get("accessed_entries", []):
            return "working"

        # 根据置信度推断
        return self._get_entry_tier(entry_name)

    def migrate(self, entry_name: str, from_layer: str, to_layer: str) -> bool:
        """
        迁移条目。

        Args:
            entry_name: 条目名称
            from_layer: 源层级
            to_layer: 目标层级

        Returns:
            是否成功
        """
        try:
            # 从源层级移除
            if from_layer in ("core", "tier1", "tier2", "tier3"):
                from_index = self.memory_dir / "semantic" / from_layer / "index.json"
                if from_index.exists():
                    with open(from_index, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if entry_name in data.get("entries", []):
                        data["entries"].remove(entry_name)
                        data["updated_at"] = datetime.now().isoformat()
                        with open(from_index, "w", encoding="utf-8") as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)

            # 添加到目标层级
            if to_layer in ("core", "tier1", "tier2", "tier3"):
                to_index = self.memory_dir / "semantic" / to_layer / "index.json"
                if to_index.exists():
                    with open(to_index, "r", encoding="utf-8") as f:
                        data = json.load(f)
                else:
                    data = {"entries": [], "updated_at": None}

                if entry_name not in data["entries"]:
                    data["entries"].append(entry_name)
                    data["updated_at"] = datetime.now().isoformat()
                    with open(to_index, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)

            return True

        except Exception:
            return False

    def check_migration_rules(self, entry: dict, entry_name: str) -> Optional[str]:
        """
        检查条目是否需要迁移。

        Args:
            entry: 条目数据（包含 confidence）
            entry_name: 条目名称

        Returns:
            目标层级或 None
        """
        conf = entry.get("confidence", {})

        # 锁定 -> core
        if conf.get("locked", False):
            return "core"

        access_count = conf.get("access_count", 0)
        base_score = conf.get("base_score", 0.6)
        last_accessed = conf.get("last_accessed")

        tier1_threshold = self.config["semantic"]["tier1_threshold"]
        tier2_threshold = self.config["semantic"]["tier2_threshold"]
        migration_access_threshold = self.config["semantic"]["migration_access_threshold"]
        migration_days = self.config["semantic"].get("migration_days", 30)

        # 计算 last_accessed 天数
        days_since_access = 0
        if last_accessed:
            try:
                last_access_dt = datetime.fromisoformat(last_accessed)
                days_since_access = (datetime.now() - last_access_dt).days
            except Exception:
                pass

        current_layer = self.get_layer(entry_name)

        # 降级到 tier2：30 天未访问且 confidence > 0.5，当前在 tier1
        if current_layer == "tier1" and days_since_access >= migration_days and base_score > tier2_threshold:
            return "tier2"

        # 提升到 tier1
        if access_count > migration_access_threshold and base_score > tier1_threshold:
            return "tier1"

        # 降级到 tier3
        if base_score < tier2_threshold:
            return "tier3"

        # 中间 -> tier2
        if tier2_threshold <= base_score <= tier1_threshold:
            return "tier2"

        return None

    def run_migration(self) -> dict:
        """
        执行层迁移检查。

        Returns:
            迁移统计
        """
        migrated = []

        wiki_dir = ROOT / "wiki"
        if not wiki_dir.exists():
            return {"migrated": 0}

        for md_file in wiki_dir.glob("*.md"):
            if md_file.name == "INDEX.md":
                continue

            try:
                content = md_file.read_text(encoding="utf-8", errors="ignore")
                import re
                fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
                if not fm_match:
                    continue

                frontmatter = yaml.safe_load(fm_match.group(1))
                entry_name = md_file.stem

                current_layer = self.get_layer(entry_name)
                target_layer = self.check_migration_rules(frontmatter, entry_name)

                if target_layer and target_layer != current_layer:
                    if self.migrate(entry_name, current_layer, target_layer):
                        migrated.append({
                            "entry": entry_name,
                            "from": current_layer,
                            "to": target_layer,
                        })

            except Exception:
                pass

        return {"migrated": len(migrated), "details": migrated}

    # ========== Statistics ==========

    def get_stats(self) -> dict:
        """
        获取各层统计。

        Returns:
            统计字典
        """
        stats = {
            "working": {"count": 0},
            "episodic": {"count": 0},
            "core": {"count": 0},
            "tier1": {"count": 0},
            "tier2": {"count": 0},
            "tier3": {"count": 0},
        }

        # Working
        session = self.get_current_session()
        if session:
            stats["working"]["count"] = len(session.get("accessed_entries", []))

        # Episodic
        episodic_dir = self.memory_dir / "episodic"
        for daily_file in episodic_dir.glob("daily_*.json"):
            stats["episodic"]["count"] += 1

        # Semantic
        for tier in ["core", "tier1", "tier2", "tier3"]:
            index_file = self.memory_dir / "semantic" / tier / "index.json"
            if index_file.exists():
                with open(index_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                stats[tier]["count"] = len(data.get("entries", []))

        return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="分层记忆管理器")
    parser.add_argument("--init", action="store_true", help="初始化目录结构")
    parser.add_argument("--migrate", action="store_true", help="执行层迁移")
    parser.add_argument("--stats", action="store_true", help="输出统计")
    parser.add_argument("--close-session", action="store_true", help="关闭当前会话")
    args = parser.parse_args()

    manager = MemoryManager()

    if args.init:
        print("目录结构已创建")
        sys.exit(0)

    if args.migrate:
        result = manager.run_migration()
        print(f"迁移完成: {result['migrated']} 个条目")
        for m in result["details"]:
            print(f"  {m['entry']}: {m['from']} → {m['to']}")
        sys.exit(0)

    if args.stats:
        stats = manager.get_stats()
        print("各层统计:")
        for layer, data in stats.items():
            print(f"  {layer}: {data['count']}")
        sys.exit(0)

    if args.close_session:
        result = manager.close_session()
        print(f"会话已归档: {result['archived_to']}")
        sys.exit(0)

    parser.print_help()
