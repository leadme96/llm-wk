#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识图谱存储 — 基于 SQLite 的图结构管理。

用法：
  python tools/graph_store.py --init       # 初始化数据库
  python tools/graph_store.py --rebuild    # 重建图索引
  python tools/graph_store.py --stats      # 输出统计
"""

import re
import sys
import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class GraphStore:
    """知识图谱存储引擎"""

    # 15 种实体类型
    ENTITY_TYPES = [
        "concept", "technology", "pattern", "standard",
        "medical_device", "medical_standard", "diagnosis_term",
        "framework", "api", "workflow",
        "contract_type", "system", "methodology", "question",
    ]

    # 15 种关系类型
    RELATION_TYPES = [
        "relates_to", "depends_on", "extends", "implements",
        "causes", "prevents", "part_of", "specializes",
        "diagnoses", "treated_by", "compliant_with",
        "uses", "provides", "configures",
        "contradicts", "conflicts_with",
    ]

    # 有向关系
    DIRECTED_RELATIONS = {
        "depends_on", "extends", "implements", "causes",
        "prevents", "part_of", "specializes", "diagnoses",
        "treated_by", "compliant_with", "uses", "provides",
        "configures",
    }

    # 无向关系
    UNDIRECTED_RELATIONS = {
        "relates_to", "contradicts", "conflicts_with",
    }

    # 实体类型推断规则
    INFERENCE_RULES = [
        (r"^GB_\d+", "medical_standard"),
        (r"^YY_\d+", "medical_standard"),
        (r"(心电图|CT|MRI|X光|超声|监护仪)", "medical_device"),
        (r"(诊断|症状|体征|临床表现)", "diagnosis_term"),
        (r"(FastAPI|Django|Vue|React|Fast|Spring)", "framework"),
        (r"(规范|标准|指南|GB|YY)", "standard"),
        (r"(合同|协议|契约)", "contract_type"),
        (r"(系统|平台|服务)", "system"),
        (r"(API|接口|endpoint)", "api"),
        (r"(流程|工作流|workflow)", "workflow"),
        (r"(模式|pattern|方法论)", "pattern"),
    ]

    def __init__(self, db_path: str = None):
        """
        初始化图存储。

        Args:
            db_path: 数据库路径，默认为 ROOT/.state/graph.db
        """
        if db_path is None:
            db_path = str(ROOT / ".state" / "graph.db")

        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._ensure_schema()

    def _ensure_schema(self):
        """确保数据库 schema 存在"""
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS entities (
                id TEXT PRIMARY KEY,
                entity_type TEXT DEFAULT 'concept',
                confidence REAL DEFAULT 0.6,
                created_at TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS relations (
                source TEXT,
                target TEXT,
                relation_type TEXT,
                is_directed BOOLEAN,
                created_at TEXT,
                PRIMARY KEY (source, target, relation_type)
            );

            CREATE INDEX IF NOT EXISTS idx_relations_source ON relations(source);
            CREATE INDEX IF NOT EXISTS idx_relations_target ON relations(target);
            CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
        """)
        self.conn.commit()

    def infer_entity_type(self, name: str, content: str = "") -> str:
        """
        推断实体类型。

        Args:
            name: 实体名称
            content: 实体内容（可选）

        Returns:
            实体类型字符串
        """
        for pattern, entity_type in self.INFERENCE_RULES:
            if re.search(pattern, name, re.IGNORECASE):
                return entity_type
            if content and re.search(pattern, content[:500], re.IGNORECASE):
                return entity_type
        return "concept"

    def add_entity(self, name: str, entity_type: str = None, confidence: float = 0.6) -> None:
        """
        添加或更新实体。

        Args:
            name: 实体名称
            entity_type: 实体类型（可选，自动推断）
            confidence: 置信度
        """
        if entity_type is None:
            entity_type = self.infer_entity_type(name)

        now = datetime.now().isoformat()
        self.conn.execute("""
            INSERT INTO entities (id, entity_type, confidence, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                entity_type = excluded.entity_type,
                confidence = excluded.confidence,
                updated_at = excluded.updated_at
        """, (name, entity_type, confidence, now, now))
        self.conn.commit()

    def get_entity(self, name: str) -> Optional[dict]:
        """
        获取实体信息。

        Args:
            name: 实体名称

        Returns:
            实体字典或 None
        """
        cursor = self.conn.execute(
            "SELECT id, entity_type, confidence, created_at, updated_at FROM entities WHERE id = ?",
            (name,)
        )
        row = cursor.fetchone()
        if row:
            return {
                "id": row[0],
                "entity_type": row[1],
                "confidence": row[2],
                "created_at": row[3],
                "updated_at": row[4],
            }
        return None

    def add_relation(self, source: str, target: str, relation_type: str) -> None:
        """
        添加关系。

        Args:
            source: 源实体
            target: 目标实体
            relation_type: 关系类型
        """
        if relation_type not in self.RELATION_TYPES:
            relation_type = "relates_to"

        is_directed = relation_type in self.DIRECTED_RELATIONS

        # 无向关系按排序存储，避免重复
        if not is_directed:
            source, target = sorted([source, target])

        now = datetime.now().isoformat()
        self.conn.execute("""
            INSERT OR REPLACE INTO relations (source, target, relation_type, is_directed, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (source, target, relation_type, is_directed, now))
        self.conn.commit()

    def get_neighbors(self, entity: str, direction: str = "both") -> list:
        """
        获取实体的邻居节点。

        Args:
            entity: 实体名称
            direction: 方向 (in/out/both)

        Returns:
            关系列表
        """
        results = []

        if direction in ("out", "both"):
            cursor = self.conn.execute(
                "SELECT target, relation_type, is_directed FROM relations WHERE source = ?",
                (entity,)
            )
            for row in cursor:
                results.append({
                    "entity": row[0],
                    "relation_type": row[1],
                    "direction": "out" if row[2] else "undirected",
                })

        if direction in ("in", "both"):
            cursor = self.conn.execute(
                "SELECT source, relation_type, is_directed FROM relations WHERE target = ?",
                (entity,)
            )
            for row in cursor:
                results.append({
                    "entity": row[0],
                    "relation_type": row[1],
                    "direction": "in" if row[2] else "undirected",
                })

        return results

    def traverse(self, start: str, depth: int = 2, mode: str = "bfs") -> list:
        """
        图遍历。

        Args:
            start: 起始实体
            depth: 遍历深度
            mode: 遍历模式 (bfs/dfs)

        Returns:
            遍历结果列表
        """
        if depth < 1 or depth > 5:
            depth = min(5, max(1, depth))

        visited = set()
        result = []
        queue = [(start, 0)]

        while queue:
            current, current_depth = queue.pop(0 if mode == "bfs" else -1)

            if current in visited:
                continue
            visited.add(current)

            entity_info = self.get_entity(current)
            result.append({
                "entity": current,
                "depth": current_depth,
                "entity_type": entity_info["entity_type"] if entity_info else "concept",
            })

            if current_depth >= depth:
                continue

            neighbors = self.get_neighbors(current)
            for n in neighbors:
                if n["entity"] not in visited:
                    queue.append((n["entity"], current_depth + 1))

        return result

    def rebuild_from_wiki(self, wiki_dir: str = None) -> dict:
        """
        从 wiki 目录重建图索引。

        Args:
            wiki_dir: wiki 目录路径

        Returns:
            统计信息
        """
        wiki_path = Path(wiki_dir) if wiki_dir else ROOT / "wiki"
        if not wiki_path.exists():
            return {"entities": 0, "relations": 0, "error": "wiki 目录不存在"}

        # 清空现有数据
        self.conn.execute("DELETE FROM relations")
        self.conn.execute("DELETE FROM entities")
        self.conn.commit()

        entities_count = 0
        relations_count = 0

        # wiki link 正则
        link_pattern = re.compile(r'\[\[([^\]]+)\]\]')

        for md_file in wiki_path.glob("*.md"):
            if md_file.name == "INDEX.md":
                continue

            content = md_file.read_text(encoding="utf-8", errors="ignore")

            # 解析 frontmatter
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            frontmatter = {}
            if fm_match:
                try:
                    frontmatter = yaml.safe_load(fm_match.group(1))
                except Exception:
                    pass

            entity_name = md_file.stem
            entity_type = frontmatter.get("entity_type")
            confidence = frontmatter.get("confidence", {}).get("base_score", 0.6)

            # 推断实体类型
            if not entity_type:
                entity_type = self.infer_entity_type(entity_name, content)

            # 添加实体
            self.add_entity(entity_name, entity_type, confidence)
            entities_count += 1

            # 解析 frontmatter 中的 relations
            relations = frontmatter.get("relations", [])
            for rel in relations:
                if isinstance(rel, dict) and "target" in rel:
                    target = rel["target"]
                    rel_type = rel.get("type", "relates_to")
                    self.add_relation(entity_name, target, rel_type)
                    relations_count += 1

            # 解析 [[wiki links]]
            links = link_pattern.findall(content)
            for link in links:
                # 简单链接添加为 relates_to
                if "|" in link:
                    link = link.split("|")[0]  # [[name|display]] -> name
                if link and link != entity_name:
                    self.add_relation(entity_name, link, "relates_to")
                    relations_count += 1

        return {
            "entities": entities_count,
            "relations": relations_count,
        }

    def get_stats(self) -> dict:
        """
        获取图统计信息。

        Returns:
            统计字典
        """
        entity_count = self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        relation_count = self.conn.execute("SELECT COUNT(*) FROM relations").fetchone()[0]

        # 实体类型分布
        type_dist = {}
        cursor = self.conn.execute("SELECT entity_type, COUNT(*) FROM entities GROUP BY entity_type")
        for row in cursor:
            type_dist[row[0]] = row[1]

        # 关系类型分布
        rel_dist = {}
        cursor = self.conn.execute("SELECT relation_type, COUNT(*) FROM relations GROUP BY relation_type")
        for row in cursor:
            rel_dist[row[0]] = row[1]

        return {
            "entities": entity_count,
            "relations": relation_count,
            "entity_types": type_dist,
            "relation_types": rel_dist,
        }

    def close(self):
        """关闭数据库连接"""
        self.conn.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="知识图谱存储")
    parser.add_argument("--init", action="store_true", help="初始化数据库")
    parser.add_argument("--rebuild", action="store_true", help="重建图索引")
    parser.add_argument("--stats", action="store_true", help="输出统计")
    parser.add_argument("--traverse", default=None, help="遍历图（指定起始节点）")
    parser.add_argument("--depth", type=int, default=2, help="遍历深度")
    args = parser.parse_args()

    store = GraphStore()

    if args.init:
        print("数据库初始化完成")
        sys.exit(0)

    if args.rebuild:
        result = store.rebuild_from_wiki()
        print(f"重建完成: {result['entities']} 实体, {result['relations']} 关系")
        sys.exit(0)

    if args.stats:
        stats = store.get_stats()
        print(f"实体总数: {stats['entities']}")
        print(f"关系总数: {stats['relations']}")
        print("实体类型分布:")
        for t, c in stats["entity_types"].items():
            print(f"  {t}: {c}")
        print("关系类型分布:")
        for t, c in stats["relation_types"].items():
            print(f"  {t}: {c}")
        sys.exit(0)

    if args.traverse:
        result = store.traverse(args.traverse, args.depth)
        for item in result:
            indent = "  " * item["depth"]
            print(f"{indent}{item['entity']} ({item['entity_type']})")
        sys.exit(0)

    parser.print_help()
