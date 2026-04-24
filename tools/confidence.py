#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
置信度评分引擎 — 为知识条目建立置信度机制。

用法：
  python tools/confidence.py --update-all     # 更新所有条目置信度
  python tools/confidence.py --stats          # 输出置信度统计
"""

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class ConfidenceEngine:
    """置信度评分引擎"""

    SOURCE_WEIGHTS = {
        "official": 0.95,
        "paper": 0.85,
        "blog": 0.70,
        "forum": 0.50,
        "unknown": 0.60,
    }

    # 来源类型推断规则
    INFERENCE_RULES = [
        # 官方文档
        (r"(官方|official|documentation|docs)", "official"),
        (r"service_.*_官方", "official"),
        (r"README", "official"),
        (r"\.github", "official"),
        # 论文
        (r"(论文|paper|arxiv|research|study)", "paper"),
        (r"arxiv\.org", "paper"),
        (r"doi\.org", "paper"),
        # 博客
        (r"(博客|blog|medium|wordpress|post)", "blog"),
        (r"service_.*", "blog"),  # 默认服务文档为博客
        # 论坛
        (r"(论坛|forum|discourse|reddit|stack.overflow|community)", "forum"),
    ]

    def __init__(self, config: Optional[dict] = None):
        """
        初始化置信度引擎。

        Args:
            config: 可选配置字典，覆盖默认值
        """
        self.config = config or {}
        self.half_life_hours = self.config.get("half_life_hours", 720)
        self.access_boost = self.config.get("access_boost", 0.02)
        self.max_boost = self.config.get("max_boost", 0.2)

    def infer_source_type(self, filepath: str, content: str = "") -> str:
        """
        从文件路径和内容推断来源类型。

        Args:
            filepath: 文件路径
            content: 文件内容（可选）

        Returns:
            来源类型字符串
        """
        filepath_lower = filepath.lower()
        content_lower = content.lower()[:2000]  # 只取前 2000 字符

        for pattern, source_type in self.INFERENCE_RULES:
            if re.search(pattern, filepath_lower, re.IGNORECASE):
                return source_type
            if content and re.search(pattern, content_lower, re.IGNORECASE):
                return source_type

        return "unknown"

    def compute_base_score(self, source_type: str) -> float:
        """
        计算基线置信度分数。

        Args:
            source_type: 来源类型

        Returns:
            基线分数 [0, 1]
        """
        return self.SOURCE_WEIGHTS.get(source_type, 0.60)

    def apply_decay(self, entry: dict, hours_since_access: int) -> float:
        """
        应用时间衰减（委托给 forgetting.py 统一公式）。

        注意：此方法为接口定义，实际衰减由 P2b 实现。
        当前返回 base_score（无衰减）。

        Args:
            entry: 条目字典，包含 confidence 字段
            hours_since_access: 距上次访问的小时数

        Returns:
            衰减后的分数
        """
        # P2b 遗忘曲线公式：S(t) = 1 / (1 + t/T)
        # 当前仅返回 base_score，等待 P2b 实现
        return entry.get("confidence", {}).get("base_score", 0.6)

    def boost_on_access(self, entry: dict) -> float:
        """
        访问时提升置信度。

        Args:
            entry: 条目字典，包含 confidence 字段

        Returns:
            提升后的分数
        """
        conf = entry.get("confidence", {})
        access_count = conf.get("access_count", 0)
        base_score = conf.get("base_score", 0.6)

        boost = min(self.max_boost, access_count * self.access_boost)
        return min(1.0, base_score + boost)

    def create_confidence_field(
        self,
        filepath: str,
        content: str = "",
        access_count: int = 0,
        verified_count: int = 0,
        locked: bool = False,
    ) -> dict:
        """
        创建完整的 confidence 字段。

        Args:
            filepath: 源文件路径
            content: 源文件内容
            access_count: 访问次数
            verified_count: 验证次数
            locked: 是否锁定

        Returns:
            confidence 字段字典
        """
        source_type = self.infer_source_type(filepath, content)
        base_score = self.compute_base_score(source_type)

        return {
            "base_score": round(base_score, 2),
            "source_type": source_type,
            "verified_count": verified_count,
            "access_count": access_count,
            "last_accessed": None,
            "decay_factor": 1.0,
            "locked": locked,
        }


def update_all_confidence(wiki_dir: str = None) -> dict:
    """
    更新所有 wiki 条目的置信度字段。

    Args:
        wiki_dir: wiki 目录路径，默认为 ROOT/wiki

    Returns:
        统计信息字典
    """
    wiki_path = Path(wiki_dir) if wiki_dir else ROOT / "wiki"
    if not wiki_path.exists():
        return {"updated": 0, "skipped": 0, "error": "wiki 目录不存在"}

    engine = ConfidenceEngine()
    updated = 0
    skipped = 0
    errors = []

    for md_file in wiki_path.glob("*.md"):
        if md_file.name == "INDEX.md":
            continue

        try:
            content = md_file.read_text(encoding="utf-8", errors="ignore")

            # 解析 frontmatter
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if not fm_match:
                skipped += 1
                continue

            frontmatter = yaml.safe_load(fm_match.group(1))

            # 如果已有 confidence 且有 base_score，跳过
            if "confidence" in frontmatter and "base_score" in frontmatter["confidence"]:
                skipped += 1
                continue

            # 计算并添加 confidence
            sources = frontmatter.get("sources", [])
            source_file = sources[0] if sources else md_file.stem

            frontmatter["confidence"] = engine.create_confidence_field(source_file, content)

            # 重写文件
            new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
            new_content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
            md_file.write_text(new_content, encoding="utf-8")
            updated += 1

        except Exception as e:
            errors.append(f"{md_file.name}: {str(e)}")

    return {
        "updated": updated,
        "skipped": skipped,
        "errors": errors[:10],  # 只返回前 10 个错误
    }


def get_confidence_stats(wiki_dir: str = None) -> dict:
    """
    获取置信度统计信息。

    Args:
        wiki_dir: wiki 目录路径

    Returns:
        统计字典
    """
    wiki_path = Path(wiki_dir) if wiki_dir else ROOT / "wiki"
    if not wiki_path.exists():
        return {"total": 0, "error": "wiki 目录不存在"}

    total = 0
    scores = []
    source_types = {}

    for md_file in wiki_path.glob("*.md"):
        if md_file.name == "INDEX.md":
            continue

        try:
            content = md_file.read_text(encoding="utf-8", errors="ignore")
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if fm_match:
                frontmatter = yaml.safe_load(fm_match.group(1))
                conf = frontmatter.get("confidence", {})

                total += 1
                base_score = conf.get("base_score")
                if base_score is not None:
                    scores.append(base_score)

                source_type = conf.get("source_type", "unknown")
                source_types[source_type] = source_types.get(source_type, 0) + 1

        except Exception:
            pass

    avg_score = sum(scores) / len(scores) if scores else 0.0

    return {
        "total": total,
        "with_confidence": len(scores),
        "average_score": round(avg_score, 2),
        "source_distribution": source_types,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="置信度评分引擎")
    parser.add_argument("--update-all", action="store_true", help="更新所有条目置信度")
    parser.add_argument("--stats", action="store_true", help="输出置信度统计")
    parser.add_argument("--wiki-dir", default=None, help="wiki 目录路径")
    args = parser.parse_args()

    if args.update_all:
        result = update_all_confidence(args.wiki_dir)
        print(f"更新完成: {result['updated']} 个条目")
        if result.get("errors"):
            print(f"错误: {len(result['errors'])} 个")
        sys.exit(0)

    if args.stats:
        stats = get_confidence_stats(args.wiki_dir)
        print(f"总条目数: {stats['total']}")
        print(f"有置信度: {stats['with_confidence']}")
        print(f"平均置信度: {stats['average_score']}")
        print("来源分布:")
        for st, count in stats["source_distribution"].items():
            print(f"  {st}: {count}")
        sys.exit(0)

    parser.print_help()
