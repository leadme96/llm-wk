#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
编译引擎 — 将 raw/ 目录中的 Markdown 文件编译为 wiki/ 条目。

用法：
  python tools/compile_wiki.py              # 增量编译
  python tools/compile_wiki.py --full       # 全量重编译
  python tools/compile_wiki.py --dry-run    # 只显示待处理文件
"""

import sys
from datetime import date
from pathlib import Path
from typing import Optional

import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.llm_client import LLMClient
from tools.state import StateManager
from tools.parser import parse_wiki_entries
from tools.confidence import ConfidenceEngine

try:
    from rich.console import Console
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
    from rich.panel import Panel
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

console = Console() if HAS_RICH else None


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_template(templates_dir: str, name: str) -> str:
    path = Path(templates_dir) / name
    return path.read_text(encoding="utf-8")


def read_index(wiki_dir: str) -> str:
    index_path = Path(wiki_dir) / "INDEX.md"
    if index_path.exists():
        return index_path.read_text(encoding="utf-8")
    return "（索引为空）"


def find_related_entries(raw_content: str, wiki_dir: str, top_k: int = 3) -> str:
    """基于关键词重叠，返回相关 wiki 条目"""
    from tools.search import search_wiki
    results = search_wiki(raw_content[:500], wiki_dir, top_k=top_k)
    if not results:
        return "（暂无相关条目）"

    parts = []
    for r in results:
        fp = Path(r["filepath"])
        if fp.exists():
            content = fp.read_text(encoding="utf-8", errors="ignore")[:500]
            parts.append(f"=== {r['title']} ===\n{content}")

    return "\n\n".join(parts) if parts else "（暂无相关条目）"


def write_wiki_entries(entries: list, wiki_dir: str, source_file: str = "") -> list:
    """将解析后的条目写入 wiki/ 目录，自动注入 confidence 字段"""
    import re
    wiki_path = Path(wiki_dir)
    written = []

    # 创建置信度引擎
    conf_engine = ConfidenceEngine()

    for entry in entries:
        filename = entry["filename"]
        content = entry["content"]

        if filename == "INDEX.md":
            target = wiki_path / "INDEX.md"
        else:
            target = wiki_path / filename

        target.parent.mkdir(parents=True, exist_ok=True)

        # 处理 frontmatter：检查并补充 confidence 字段
        fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if fm_match and filename != "INDEX.md":
            try:
                frontmatter = yaml.safe_load(fm_match.group(1))
                if frontmatter and "confidence" not in frontmatter:
                    # 解析 sources
                    sources = frontmatter.get("sources", [])
                    src = sources[0] if sources else source_file

                    # 计算 confidence
                    frontmatter["confidence"] = conf_engine.create_confidence_field(
                        src, content
                    )

                    # 重写 content
                    new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
                    content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
            except Exception:
                pass  # 解析失败时不处理

        target.write_text(content, encoding="utf-8")
        written.append(str(target))

    return written


def regenerate_index(wiki_dir: str) -> str:
    """重建 wiki 索引"""
    wiki_path = Path(wiki_dir)
    entries = []

    for md_file in sorted(wiki_path.glob("*.md")):
        if md_file.name == "INDEX.md":
            continue
        content = md_file.read_text(encoding="utf-8", errors="ignore")

        # 提取标题
        import re
        title_match = re.search(r'^#\s+(.+)', content, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else md_file.stem

        entries.append(f"- [[{md_file.stem}]] — {title}")

    index_content = f"# 知识库索引\n\n共 {len(entries)} 个条目\n\n" + "\n".join(entries)
    (wiki_path / "INDEX.md").write_text(index_content, encoding="utf-8")
    return index_content


def compile_single_file(
    filepath: str,
    config: dict,
    client: LLMClient,
    state: StateManager,
    template: str,
    wiki_dir: str,
) -> list:
    """编译单个 raw 文件，返回生成的 wiki 文件路径列表"""
    raw_content = Path(filepath).read_text(encoding="utf-8", errors="ignore")
    language = config.get("wiki", {}).get("language", "zh")
    today = date.today().isoformat()

    index_content = read_index(wiki_dir)
    related = find_related_entries(raw_content, wiki_dir)

    prompt = template.format(
        language=language,
        raw_content=raw_content[:8000],  # 限制长度
        index_content=index_content[:2000],
        related_entries=related,
        today=today,
    )

    response = client.call(prompt)
    entries = parse_wiki_entries(response)

    written = write_wiki_entries(entries, wiki_dir, source_file=filepath)

    # 标记已处理
    file_hash = state.file_hash(filepath)
    state.mark_file_processed(filepath, file_hash, written)

    # 记录费用
    summary = client.get_cost_summary()
    state.append_compile_log({
        "file": filepath,
        "outputs": written,
        "cost_usd": summary["cost_usd"],
    })

    return written


def run_compile(
    full: bool = False,
    dry_run: bool = False,
    single_file: Optional[str] = None,
    config_path: str = "config.yaml",
    progress_callback=None,
    files: Optional[list] = None,
) -> dict:
    """
    执行编译，返回结果字典。
    progress_callback: 可选的进度回调函数 (msg: str, data: dict) -> None
    files: 可选的待编译文件列表
    """
    config = load_config(config_path)
    paths = config.get("paths", {})
    # 以 config.yaml 所在目录为基准，将相对路径转为绝对路径
    config_root = Path(config_path).resolve().parent
    raw_dir = str(config_root / paths.get("raw", "raw"))
    wiki_dir = str(config_root / paths.get("wiki", "wiki"))
    state_dir = str(config_root / paths.get("state", ".state"))
    templates_dir = str(config_root / paths.get("templates", "templates"))

    state = StateManager(state_dir)
    template = load_template(templates_dir, "compile.txt")

    # 确定待处理文件
    if files:
        pending = [f for f in files if Path(f).exists()]
    elif single_file:
        pending = [single_file] if Path(single_file).exists() else []
    elif full:
        pending = [str(f) for f in Path(raw_dir).rglob("*.md")]
    else:
        pending = state.get_unprocessed_files(raw_dir)

    if not pending:
        return {"success": 0, "failed": 0, "pending": 0, "cost_usd": 0.0}

    if dry_run:
        return {"success": 0, "failed": 0, "pending": len(pending), "dry_run": True}

    client = LLMClient(config, tool="compile")
    success = 0
    failed = 0

    for i, filepath in enumerate(pending):
        if progress_callback:
            progress_callback(f"[{i+1}/{len(pending)}] {Path(filepath).name}", {"file": filepath})

        try:
            written = compile_single_file(filepath, config, client, state, template, wiki_dir)
            if written:
                success += 1
                if progress_callback:
                    entry_names = [Path(w).name for w in written if Path(w).name != "INDEX.md"]
                    progress_callback(f"✓ {Path(filepath).name} → {', '.join(entry_names)}", {"status": "ok"})
            else:
                failed += 1
        except Exception as e:
            failed += 1
            state.record_error(filepath, str(e))
            if progress_callback:
                progress_callback(f"✗ {Path(filepath).name}: {e}", {"status": "error"})

    # 重建索引
    if success > 0:
        try:
            regenerate_index(wiki_dir)
        except Exception:
            pass

    summary = client.get_cost_summary()

    state.set_checkpoint("last_compile", {
        "files_processed": success,
        "files_failed": failed,
        "cost_usd": summary["cost_usd"],
    })

    return {
        "success": success,
        "failed": failed,
        "pending": len(pending),
        "cost_usd": summary["cost_usd"],
        "tokens": {
            "input": summary["input_tokens"],
            "output": summary["output_tokens"],
        }
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="编译 raw/ → wiki/")
    parser.add_argument("--full", action="store_true", help="全量重编译")
    parser.add_argument("--dry-run", action="store_true", help="只显示待处理文件")
    parser.add_argument("--file", default=None, help="只编译指定文件")
    args = parser.parse_args()

    def print_progress(msg, data):
        print(msg)

    result = run_compile(
        full=args.full,
        dry_run=args.dry_run,
        single_file=args.file,
        progress_callback=print_progress,
    )

    print(f"\n完成: {result['success']} 成功, {result['failed']} 失败")
    print(f"费用: ${result['cost_usd']:.4f}")
