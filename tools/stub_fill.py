#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stub 填充工具 — 自动填充空的 wiki 条目。

用法：
  python tools/stub_fill.py              # 预览所有 stub
  python tools/stub_fill.py --fill       # 填充所有 stub
  python tools/stub_fill.py --dry-run    # 预览填充结果（不写入）
"""

import re
import sys
from datetime import date
from pathlib import Path
from typing import Optional

import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.llm_client import LLMClient
from tools.search import search_wiki

try:
    from rich.console import Console
    from rich.panel import Panel
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

console = Console() if HAS_RICH else None

WIKI_DIR = ROOT / "wiki"
CONFIG_FILE = ROOT / "config.yaml"


def load_config() -> dict:
    if CONFIG_FILE.exists():
        return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    return {}


def find_stubs(wiki_dir: Path = None) -> list[tuple[str, Path]]:
    """
    找出所有 stub 条目。

    Stub 定义：内容为空或仅有标题的条目。

    Returns:
        [(条目名, 文件路径), ...]
    """
    wd = wiki_dir or WIKI_DIR
    stubs = []

    for md_file in sorted(wd.rglob("*.md")):
        if md_file.name == "INDEX.md":
            continue
        if md_file.parent.name == "answers":
            continue

        content = md_file.read_text(encoding="utf-8", errors="ignore")

        # 去掉 frontmatter
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                content = parts[2].strip()

        # 判断是否为 stub
        # 1. 内容为空
        # 2. 仅有标题（# xxx）
        # 3. 内容少于 50 字符
        lines = [l for l in content.strip().split('\n') if l.strip()]

        if not lines:
            stubs.append((md_file.stem, md_file))
        elif len(lines) == 1 and lines[0].startswith('#'):
            stubs.append((md_file.stem, md_file))
        elif len(content) < 50:
            stubs.append((md_file.stem, md_file))

    return stubs


def build_context_for_stub(stub_name: str, wiki_dir: Path, top_k: int = 5) -> str:
    """
    为 stub 构建上下文。

    搜索相关条目作为上下文。
    """
    results = search_wiki(stub_name, str(wiki_dir), top_k=top_k)

    if not results:
        return "（暂无相关条目）"

    context_parts = []
    for r in results:
        if r["filename"].replace(".md", "") == stub_name:
            continue  # 排除自己

        fp = Path(r["filepath"])
        if fp.exists():
            content = fp.read_text(encoding="utf-8", errors="ignore")[:1000]
            context_parts.append(f"=== {r['title']} ===\n{content}")

    return "\n\n".join(context_parts) if context_parts else "（暂无相关条目）"


def fill_stub(
    stub_name: str,
    stub_path: Path,
    context: str,
    client: LLMClient,
    dry_run: bool = False,
) -> tuple[bool, str]:
    """
    使用 LLM 填充 stub 条目。

    Args:
        stub_name: 条目名
        stub_path: 文件路径
        context: 相关上下文
        client: LLM 客户端
        dry_run: 是否仅预览

    Returns:
        (成功, 内容或错误信息)
    """
    prompt = f"""请为以下知识条目撰写内容。

条目名：{stub_name}

相关上下文：
{context}

要求：
1. 用中文撰写
2. 内容要有实质价值，不要泛泛而谈
3. 如果上下文中有相关内容，可以引用和扩展
4. 使用 Markdown 格式
5. 如果有相关概念，使用 [[概念名]] 语法建立链接
6. 内容长度 200-500 字

请直接输出条目内容（不要包含标题，标题会自动添加）："""

    try:
        content = client.call(prompt, max_tokens=1000)

        # 构建完整条目
        today = date.today().isoformat()
        frontmatter = {
            "stub_filled": True,
            "filled_at": today,
        }
        fm_str = yaml.dump(frontmatter, allow_unicode=True, default_flow_style=False).strip()

        full_content = f"---\n{fm_str}\n---\n\n# {stub_name}\n\n{content.strip()}\n"

        if not dry_run:
            stub_path.write_text(full_content, encoding="utf-8")

        return True, full_content

    except Exception as e:
        return False, str(e)


def run_stub_fill(
    wiki_dir: str = None,
    dry_run: bool = False,
    limit: int = 10,
    progress_callback=None,
) -> dict:
    """
    执行 stub 填充流程。

    Args:
        wiki_dir: wiki 目录路径
        dry_run: 仅预览，不写入
        limit: 最大填充数量
        progress_callback: 进度回调

    Returns:
        填充结果统计
    """
    wd = Path(wiki_dir) if wiki_dir else WIKI_DIR
    config = load_config()
    client = LLMClient(config, tool="stub_fill")

    stubs = find_stubs(wd)

    if not stubs:
        return {
            "found": 0,
            "filled": 0,
            "failed": 0,
            "cost_usd": 0.0,
        }

    filled = 0
    failed = 0

    for i, (name, path) in enumerate(stubs[:limit]):
        if progress_callback:
            progress_callback(f"[{i+1}/{min(len(stubs), limit)}] {name}", {"stub": name})

        context = build_context_for_stub(name, wd)
        success, result = fill_stub(name, path, context, client, dry_run)

        if success:
            filled += 1
            if progress_callback:
                progress_callback(f"✓ {name}", {"status": "ok"})
        else:
            failed += 1
            if progress_callback:
                progress_callback(f"✗ {name}: {result}", {"status": "error"})

    summary = client.get_cost_summary()

    return {
        "found": len(stubs),
        "filled": filled,
        "failed": failed,
        "cost_usd": summary["cost_usd"],
        "tokens": {
            "input": summary["input_tokens"],
            "output": summary["output_tokens"],
        },
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Stub 填充工具")
    parser.add_argument("--fill", action="store_true", help="填充所有 stub")
    parser.add_argument("--dry-run", action="store_true", help="预览填充结果（不写入）")
    parser.add_argument("--limit", type=int, default=10, help="最大填充数量")
    args = parser.parse_args()

    stubs = find_stubs()

    if not stubs:
        print("未找到 stub 条目")
        sys.exit(0)

    print(f"发现 {len(stubs)} 个 stub 条目：\n")
    for name, path in stubs:
        print(f"  - {name}")

    if not args.fill and not args.dry_run:
        print("\n使用 --fill 执行填充，--dry-run 预览")
        sys.exit(0)

    print(f"\n{'[预览模式]' if args.dry_run else ''}开始填充...\n")

    def print_progress(msg, data):
        print(msg)

    result = run_stub_fill(
        dry_run=args.dry_run,
        limit=args.limit,
        progress_callback=print_progress,
    )

    print(f"\n完成: {result['filled']} 填充, {result['failed']} 失败")
    print(f"费用: ${result['cost_usd']:.4f}")
