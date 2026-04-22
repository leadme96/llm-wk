#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
问答工具 — 基于 wiki 知识库回答问题，支持答案回流保存。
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

from tools.llm_client import LLMClient
from tools.search import search_wiki

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

console = Console() if HAS_RICH else None

WIKI_DIR = ROOT / "wiki"
TEMPLATES_DIR = ROOT / "templates"
CONFIG_FILE = ROOT / "config.yaml"


def load_config() -> dict:
    if CONFIG_FILE.exists():
        return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    return {}


def slug(text: str, max_len: int = 50) -> str:
    """生成文件名友好的 slug"""
    s = re.sub(r'[^\w\u4e00-\u9fff]', '-', text)
    s = re.sub(r'-+', '-', s).strip('-')
    return s[:max_len]


def truncate_entry(content: str, max_chars: int) -> str:
    """截断条目内容"""
    if len(content) <= max_chars:
        return content
    # 尝试去掉"来源"节
    source_idx = content.find("\n## 来源")
    if source_idx != -1 and source_idx > max_chars // 2:
        content = content[:source_idx]
    if len(content) <= max_chars:
        return content
    cut = content.rfind("\n\n", 0, max_chars)
    return content[:cut] if cut > max_chars // 2 else content[:max_chars]


def build_context(question: str, wiki_dir: Path, top_k: int = 5) -> tuple[str, list[str]]:
    """构建问答上下文"""
    results = search_wiki(question, str(wiki_dir), top_k=top_k)
    if not results:
        return "", []

    MAX_CHARS = 2000
    loaded_files: dict[str, str] = {}

    for r in results:
        fp = Path(r["filepath"])
        if fp.exists():
            content = fp.read_text(encoding="utf-8", errors="ignore")
            loaded_files[r["filename"]] = truncate_entry(content, MAX_CHARS)

    context_text = "\n\n".join(
        f"=== {fname} ===\n{content}" for fname, content in loaded_files.items()
    )
    return context_text, list(loaded_files.keys())


def save_answer(question: str, answer: str, source_files: list[str], wiki_dir: Path) -> str:
    """保存答案到 wiki/answers/"""
    answers_dir = wiki_dir / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.now().strftime("%Y-%m-%d")
    s = slug(question)
    filename = f"{today}-{s}.md"
    filepath = answers_dir / filename

    frontmatter = {
        "question": question,
        "sources": source_files,
        "answered_at": today,
        "source_type": "answer",
    }
    fm_str = yaml.dump(frontmatter, allow_unicode=True, default_flow_style=False).strip()

    content = f"---\n{fm_str}\n---\n\n# Q: {question}\n\n{answer}\n"
    filepath.write_text(content, encoding="utf-8")

    return str(filepath.relative_to(wiki_dir.parent))


def run_ask(
    question: str,
    save: bool = True,
    deep: bool = False,
    wiki_dir: Optional[str] = None,
) -> dict:
    """
    执行问答，返回结果字典。
    """
    wd = Path(wiki_dir) if wiki_dir else WIKI_DIR
    config = load_config()
    language = config.get("wiki", {}).get("language", "zh")

    # 构建上下文
    context_text, source_files = build_context(question, wd)
    if not context_text:
        context_text = "（知识库为空，请先摄入并编译资料）"

    # 加载模板
    ask_template_path = TEMPLATES_DIR / "ask.txt"
    if ask_template_path.exists():
        template = ask_template_path.read_text(encoding="utf-8")
    else:
        template = (
            "你是一位知识库助手。语言：{language}\n\n"
            "<wiki_entries>\n{wiki_entries}\n</wiki_entries>\n\n"
            "问题：{question}\n\n请回答："
        )

    prompt = template.format(
        language=language,
        wiki_entries=context_text,
        question=question,
    )

    # 调用 LLM
    client = LLMClient(config, tool="ask")
    max_tokens = config.get("llm", {}).get("max_tokens_by_tool", {}).get("ask")
    answer = client.call(prompt, max_tokens=max_tokens)

    # 渲染 [[链接]] 为 HTML
    answer_html = re.sub(
        r'\[\[(.+?)\]\]',
        r'<span class="wiki-link" data-entry="\1">[[\1]]</span>',
        answer
    )

    summary = client.get_cost_summary()

    result = {
        "question": question,
        "answer_md": answer,
        "answer_html": answer_html,
        "sources": source_files,
        "cost_usd": round(summary["cost_usd"], 5),
        "tokens": {
            "input": summary["input_tokens"],
            "output": summary["output_tokens"],
        }
    }

    # 保存答案
    if save and answer:
        try:
            saved_path = save_answer(question, answer, source_files, wd)
            result["saved"] = True
            result["saved_path"] = saved_path
        except Exception:
            result["saved"] = False
    else:
        result["saved"] = False

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="基于知识库问答")
    parser.add_argument("question", help="问题")
    parser.add_argument("--save", action="store_true", help="保存答案到 wiki/answers/")
    args = parser.parse_args()

    result = run_ask(args.question, save=args.save)

    if HAS_RICH:
        console.print(Panel(
            Markdown(result["answer_md"]),
            title=f"Q: {result['question'][:60]}",
            border_style="cyan",
        ))
        console.print(f"[dim]费用: ${result['cost_usd']:.4f}[/dim]")
        if result.get("saved"):
            console.print(f"[green]答案已保存[/green]")
    else:
        print(f"\n{'='*60}")
        print(f"Q: {result['question']}")
        print(f"{'='*60}")
        print(result["answer_md"])
        print(f"{'='*60}")
        print(f"费用: ${result['cost_usd']:.4f}")
