#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
遗忘曲线引擎 — 基于遗忘曲线的知识治理。

用法：
  python tools/forgetting.py --decay           # 执行衰减
  python tools/forgetting.py --archive         # 归档低置信度
  python tools/forgetting.py --detect-conflict # 检测矛盾
  python tools/forgetting.py --stats           # 输出统计
  python tools/forgetting.py --dry-run         # 预览不执行
"""

import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class ForgettingEngine:
    """遗忘曲线治理引擎"""

    DEFAULT_CONFIG = {
        "enabled": True,
        "base_half_life_hours": 720,  # 30 天
        "min_confidence": 0.2,
        "archive_threshold": 0.1,
        "cooldown_days": 7,
        "contradiction_sample_size": 100,
    }

    def __init__(self, config: dict = None):
        """
        初始化遗忘引擎。

        Args:
            config: 可选配置
        """
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self.state_dir = ROOT / ".state"

    def compute_decay(self, hours_since_access: int, access_count: int) -> float:
        """
        计算衰减因子。

        公式：S(t) = 1 / (1 + t/T)
        其中 T = base_half_life * (1 + log10(access_count + 1))

        Args:
            hours_since_access: 距上次访问时间（小时）
            access_count: 访问次数

        Returns:
            衰减因子 (0, 1]
        """
        base_half_life = self.config["base_half_life_hours"]
        stability = base_half_life * (1 + math.log10(access_count + 1))
        decay = 1 / (1 + hours_since_access / stability)
        return decay

    def should_decay(self, entry: dict, days_since_created: int) -> bool:
        """
        判断条目是否应参与衰减。

        Args:
            entry: 条目数据
            days_since_created: 创建后天数

        Returns:
            是否应衰减
        """
        conf = entry.get("confidence", {})

        # 锁定条目不衰减
        if conf.get("locked", False):
            return False

        # 冷静期内不衰减
        if days_since_created < self.config["cooldown_days"]:
            return False

        return True

    def apply_decay(self, entry: dict, hours_since_access: int) -> float:
        """
        应用衰减。

        Args:
            entry: 条目数据
            hours_since_access: 距上次访问时间（小时）

        Returns:
            衰减后的置信度
        """
        conf = entry.get("confidence", {})

        # 锁定条目不衰减
        if conf.get("locked", False):
            return conf.get("base_score", 0.6)

        access_count = conf.get("access_count", 0)
        base_score = conf.get("base_score", 0.6)

        decay = self.compute_decay(hours_since_access, access_count)
        new_score = base_score * decay

        # Clamp to [0, 1]
        return max(0.0, min(1.0, new_score))

    def should_archive(self, entry: dict) -> bool:
        """
        判断条目是否应归档。

        Args:
            entry: 条目数据

        Returns:
            是否应归档
        """
        conf = entry.get("confidence", {})
        base_score = conf.get("base_score", 0.6)
        return base_score < self.config["archive_threshold"]

    def run_daily_decay(self, dry_run: bool = False) -> dict:
        """
        执行每日衰减任务。

        Args:
            dry_run: 预览模式，不实际修改

        Returns:
            统计字典
        """
        wiki_dir = ROOT / "wiki"
        if not wiki_dir.exists():
            return {"decayed": 0, "archived": 0, "skipped": 0}

        decayed = 0
        archived = 0
        skipped = 0
        archive_candidates = []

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
                conf = frontmatter.get("confidence", {})

                # 计算创建天数
                last_updated = frontmatter.get("last_updated")
                if last_updated:
                    try:
                        created_date = datetime.fromisoformat(last_updated)
                        days_since_created = (datetime.now() - created_date).days
                    except Exception:
                        days_since_created = 100  # 假设很旧
                else:
                    days_since_created = 100

                # 检查是否应衰减
                if not self.should_decay(frontmatter, days_since_created):
                    skipped += 1
                    continue

                # 计算距上次访问时间
                last_accessed = conf.get("last_accessed")
                if last_accessed:
                    try:
                        last_access_dt = datetime.fromisoformat(last_accessed)
                        hours_since_access = (datetime.now() - last_access_dt).total_seconds() / 3600
                    except Exception:
                        hours_since_access = 720  # 默认 30 天
                else:
                    hours_since_access = 720

                # 应用衰减
                old_score = conf.get("base_score", 0.6)
                new_score = self.apply_decay(frontmatter, hours_since_access)

                if new_score != old_score:
                    frontmatter["confidence"]["base_score"] = round(new_score, 2)
                    frontmatter["confidence"]["decay_factor"] = round(new_score / old_score if old_score > 0 else 1, 2)
                    decayed += 1

                    # 检查是否应归档
                    if new_score < self.config["archive_threshold"]:
                        archive_candidates.append(md_file.stem)

                    if not dry_run:
                        # 重写文件
                        new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
                        new_content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
                        md_file.write_text(new_content, encoding="utf-8")

            except Exception:
                pass

        return {
            "decayed": decayed,
            "archived": len(archive_candidates),
            "skipped": skipped,
            "archive_candidates": archive_candidates,
        }

    def run_archive(self, dry_run: bool = False) -> dict:
        """
        执行归档任务。

        Args:
            dry_run: 预览模式

        Returns:
            统计字典
        """
        wiki_dir = ROOT / "wiki"
        archive_dir = wiki_dir / "archive"
        archive_dir.mkdir(exist_ok=True)

        archived = []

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
                conf = frontmatter.get("confidence", {})
                base_score = conf.get("base_score", 0.6)

                if base_score < self.config["archive_threshold"]:
                    target = archive_dir / md_file.name
                    if not dry_run:
                        md_file.rename(target)
                    archived.append(md_file.stem)

            except Exception:
                pass

        return {"archived": len(archived), "entries": archived}

    def detect_contradictions(self, sample_size: int = None, dry_run: bool = False) -> dict:
        """
        检测矛盾条目对（采样检测）。

        Args:
            sample_size: 采样数量
            dry_run: 预览模式

        Returns:
            检测结果
        """
        import random

        sample_size = sample_size or self.config["contradiction_sample_size"]
        wiki_dir = ROOT / "wiki"
        contradictions_file = self.state_dir / "contradictions.json"

        # 加载已有矛盾记录
        if contradictions_file.exists():
            with open(contradictions_file, "r", encoding="utf-8") as f:
                contradictions_data = json.load(f)
        else:
            contradictions_data = {"contradictions": []}

        # 收集所有条目
        entries = []
        for md_file in wiki_dir.glob("*.md"):
            if md_file.name == "INDEX.md":
                continue
            content = md_file.read_text(encoding="utf-8", errors="ignore")
            entries.append({"name": md_file.stem, "content": content[:500]})

        if len(entries) < 2:
            return {"checked": 0, "found": 0}

        # 随机采样配对
        random.shuffle(entries)
        pairs_to_check = []
        for i in range(min(sample_size, len(entries) // 2)):
            a = entries[i * 2]
            b = entries[i * 2 + 1]
            pairs_to_check.append((a, b))

        # 简单规则检测（不调用 LLM，实际项目可通过 LLM 检测）
        # 这里用占位符：检测同名但内容差异大的条目
        found = 0
        for a, b in pairs_to_check:
            # 占位符：实际应调用 LLM
            # 这里仅作示例，总是返回无矛盾
            pass

        # 保存矛盾记录
        with open(contradictions_file, "w", encoding="utf-8") as f:
            json.dump(contradictions_data, f, ensure_ascii=False, indent=2)

        return {
            "checked": len(pairs_to_check),
            "found": found,
            "message": "Contradiction detection requires LLM integration"
        }

    def get_stats(self) -> dict:
        """
        获取遗忘统计。

        Returns:
            统计字典
        """
        wiki_dir = ROOT / "wiki"
        if not wiki_dir.exists():
            return {"total": 0}

        total = 0
        locked = 0
        cooldown = 0
        archive_candidates = 0
        scores = []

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
                conf = frontmatter.get("confidence", {})

                total += 1
                if conf.get("locked", False):
                    locked += 1

                base_score = conf.get("base_score", 0.6)
                scores.append(base_score)

                if base_score < self.config["archive_threshold"]:
                    archive_candidates += 1

            except Exception:
                pass

        avg_score = sum(scores) / len(scores) if scores else 0.0

        return {
            "total": total,
            "locked": locked,
            "average_score": round(avg_score, 2),
            "archive_candidates": archive_candidates,
            "cooldown_days": self.config["cooldown_days"],
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="遗忘曲线引擎")
    parser.add_argument("--decay", action="store_true", help="执行衰减")
    parser.add_argument("--archive", action="store_true", help="归档低置信度")
    parser.add_argument("--detect-conflict", action="store_true", help="检测矛盾")
    parser.add_argument("--stats", action="store_true", help="输出统计")
    parser.add_argument("--dry-run", action="store_true", help="预览不执行")
    args = parser.parse_args()

    engine = ForgettingEngine()

    if args.decay:
        result = engine.run_daily_decay(dry_run=args.dry_run)
        print(f"衰减完成: {result['decayed']} 条")
        print(f"归档候选: {result['archived']} 条")
        if args.dry_run:
            print("(dry-run 模式，未实际修改)")
        sys.exit(0)

    if args.archive:
        result = engine.run_archive(dry_run=args.dry_run)
        print(f"归档完成: {result['archived']} 条")
        if args.dry_run:
            print("(dry-run 模式，未实际修改)")
        sys.exit(0)

    if args.detect_conflict:
        result = engine.detect_contradictions(dry_run=args.dry_run)
        print(f"检测完成: 检查 {result['checked']} 对，发现 {result['found']} 矛盾")
        sys.exit(0)

    if args.stats:
        stats = engine.get_stats()
        print(f"总条目数: {stats['total']}")
        print(f"锁定条目: {stats['locked']}")
        print(f"平均置信度: {stats['average_score']}")
        print(f"归档候选: {stats['archive_candidates']}")
        sys.exit(0)

    parser.print_help()
