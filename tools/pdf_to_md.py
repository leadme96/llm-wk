#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF 转 Markdown 工具 — 从 PDF 提取文本并转换为 Markdown。

用法：
  python tools/pdf_to_md.py <file.pdf>              # 转换并输出
  python tools/pdf_to_md.py <file.pdf> --save       # 转换并保存到 raw/
"""

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

RAW_DIR = ROOT / "raw" / "articles"


def extract_text(pdf_path: Path) -> list[tuple[int, str]]:
    """
    从 PDF 提取文本。

    Args:
        pdf_path: PDF 文件路径

    Returns:
        [(页码, 文本内容), ...]
    """
    if not HAS_PYMUPDF:
        raise ImportError("请安装 PyMuPDF: pip install PyMuPDF")

    doc = fitz.open(pdf_path)
    pages = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        if text.strip():
            pages.append((page_num + 1, text.strip()))

    doc.close()
    return pages


def clean_text(text: str) -> str:
    """
    清理提取的文本。

    - 移除多余的空白
    - 合并被断开的句子
    """
    # 移除多余的空行
    text = re.sub(r'\n{3,}', '\n\n', text)

    # 合并被断开的句子（行末无标点）
    # text = re.sub(r'([^\.\。\!\!\?\？])\n([^\n])', r'\1\2', text)

    return text.strip()


def convert_to_markdown(
    pages: list[tuple[int, str]],
    title: str = None,
    source_filename: str = None,
) -> str:
    """
    将提取的文本转换为 Markdown 格式。

    Args:
        pages: [(页码, 文本内容), ...]
        title: 可选标题
        source_filename: 源文件名

    Returns:
        Markdown 格式文本
    """
    if not title:
        title = source_filename or "PDF 文档"

    lines = [f"# {title}", ""]

    # 添加元信息
    lines.append(f"> 来源: {source_filename or '未知'}")
    lines.append(f"> 提取时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"> 总页数: {len(pages)}")
    lines.append("")

    # 添加目录
    if len(pages) > 3:
        lines.append("## 目录")
        lines.append("")
        for page_num, _ in pages:
            lines.append(f"- [第 {page_num} 页](#第-{page_num}-页)")
        lines.append("")

    # 添加各页内容
    for page_num, text in pages:
        lines.append(f"## 第 {page_num} 页")
        lines.append("")
        lines.append(clean_text(text))
        lines.append("")

    return "\n".join(lines)


def run_pdf_to_md(
    pdf_path: str,
    output_dir: str = None,
    save: bool = False,
) -> dict:
    """
    执行 PDF 转 Markdown 流程。

    Args:
        pdf_path: PDF 文件路径
        output_dir: 输出目录（默认 raw/articles）
        save: 是否保存到文件

    Returns:
        结果字典
    """
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        return {"success": False, "error": f"文件不存在: {pdf_path}"}

    if not HAS_PYMUPDF:
        return {"success": False, "error": "PyMuPDF 未安装，请运行: pip install PyMuPDF"}

    try:
        # 提取文本
        pages = extract_text(pdf_file)
        if not pages:
            return {"success": False, "error": "PDF 无文本内容（可能是扫描版）"}

        # 转换为 Markdown
        title = pdf_file.stem.replace("_", " ").replace("-", " ")
        md_content = convert_to_markdown(
            pages,
            title=title,
            source_filename=pdf_file.name,
        )

        result = {
            "success": True,
            "title": title,
            "pages": len(pages),
            "chars": len(md_content),
            "markdown": md_content,
        }

        # 保存到 raw/
        if save:
            out_dir = Path(output_dir) if output_dir else RAW_DIR
            out_dir.mkdir(parents=True, exist_ok=True)

            out_file = out_dir / f"{pdf_file.stem}.md"
            out_file.write_text(md_content, encoding="utf-8")
            result["saved_path"] = str(out_file)

        return result

    except Exception as e:
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="PDF 转 Markdown")
    parser.add_argument("file", help="PDF 文件路径")
    parser.add_argument("--save", action="store_true", help="保存到 raw/articles/")
    parser.add_argument("--output", help="输出目录")
    args = parser.parse_args()

    result = run_pdf_to_md(
        pdf_path=args.file,
        output_dir=args.output,
        save=args.save,
    )

    if result["success"]:
        print(f"标题: {result['title']}")
        print(f"页数: {result['pages']}")
        print(f"字符: {result['chars']:,}")

        if result.get("saved_path"):
            print(f"保存: {result['saved_path']}")
        else:
            print("\n--- Markdown 内容 ---\n")
            print(result["markdown"][:2000])
            if len(result["markdown"]) > 2000:
                print("\n... (内容过长，已截断)")
    else:
        print(f"错误: {result['error']}")
        sys.exit(1)
