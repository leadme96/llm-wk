#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
大文件分块工具 — 将大文件内容分块以便 LLM 处理。

用法：
  python tools/chunker.py <file.md>              # 显示分块预览
  python tools/chunker.py <file.md> --chunks     # 输出分块内容
"""

import re
import sys
from pathlib import Path
from typing import Optional

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def chunk_by_headers(content: str, max_size: int = 50000) -> list[str]:
    """
    按标题分块。

    优先按 # 标题分块，保持章节完整性。
    """
    chunks = []
    current_chunk = ""
    current_size = 0

    # 按标题分割
    header_pattern = re.compile(r'^(#{1,3})\s+(.+)$', re.MULTILINE)
    lines = content.split('\n')

    current_header_level = 0
    current_header = ""

    for line in lines:
        header_match = header_pattern.match(line)

        if header_match:
            level = len(header_match.group(1))
            header_text = header_match.group(2)

            # 如果是更高级别的标题（数字更小），考虑是否需要新块
            if level <= current_header_level or current_size + len(line) > max_size:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                current_chunk = line + '\n'
                current_size = len(line)
                current_header_level = level
                current_header = header_text
            else:
                current_chunk += line + '\n'
                current_size += len(line)
        else:
            current_chunk += line + '\n'
            current_size += len(line)

            # 如果当前块超过 max_size，需要切分
            if current_size > max_size:
                chunks.append(current_chunk.strip())
                current_chunk = f"# {current_header} (续)\n\n"
                current_size = len(current_chunk)

    # 添加最后一块
    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def chunk_by_paragraphs(content: str, max_size: int = 50000) -> list[str]:
    """
    按段落分块。

    无标题时，按双换行分割段落。
    """
    paragraphs = re.split(r'\n\n+', content)
    chunks = []
    current_chunk = ""
    current_size = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if current_size + len(para) + 2 > max_size:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = para + '\n\n'
            current_size = len(para)
        else:
            current_chunk += para + '\n\n'
            current_size += len(para) + 2

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def chunk_by_size(content: str, max_size: int = 50000) -> list[str]:
    """
    按字数强制分块。

    最后手段：直接按字数切分。
    """
    chunks = []
    for i in range(0, len(content), max_size):
        chunks.append(content[i:i + max_size])
    return chunks


def chunk_content(content: str, max_size: int = 50000) -> list[str]:
    """
    智能分块：优先按标题，其次段落，最后按字数。

    Args:
        content: 文件内容
        max_size: 每块最大字符数

    Returns:
        分块后的内容列表
    """
    if len(content) <= max_size:
        return [content]

    # 尝试按标题分块
    header_count = len(re.findall(r'^#{1,3}\s+', content, re.MULTILINE))
    if header_count >= 2:
        chunks = chunk_by_headers(content, max_size)
        # 检查分块效果
        if all(len(c) <= max_size for c in chunks):
            return chunks

    # 尝试按段落分块
    chunks = chunk_by_paragraphs(content, max_size)
    if all(len(c) <= max_size for c in chunks):
        return chunks

    # 最后按字数强制分块
    return chunk_by_size(content, max_size)


def get_chunk_stats(chunks: list[str]) -> dict:
    """获取分块统计信息"""
    sizes = [len(c) for c in chunks]
    return {
        "count": len(chunks),
        "total_size": sum(sizes),
        "min_size": min(sizes) if sizes else 0,
        "max_size": max(sizes) if sizes else 0,
        "avg_size": sum(sizes) // len(sizes) if sizes else 0,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="大文件分块工具")
    parser.add_argument("file", help="要分块的文件")
    parser.add_argument("--max-size", type=int, default=50000, help="每块最大字符数")
    parser.add_argument("--chunks", action="store_true", help="输出分块内容")
    args = parser.parse_args()

    filepath = Path(args.file)
    if not filepath.exists():
        print(f"文件不存在: {filepath}")
        sys.exit(1)

    content = filepath.read_text(encoding="utf-8", errors="ignore")
    chunks = chunk_content(content, args.max_size)
    stats = get_chunk_stats(chunks)

    print(f"文件: {filepath.name}")
    print(f"总大小: {stats['total_size']:,} 字符")
    print(f"分块数: {stats['count']}")
    print(f"块大小: {stats['min_size']:,} - {stats['max_size']:,} (平均 {stats['avg_size']:,})")

    if args.chunks:
        print("\n" + "=" * 60)
        for i, chunk in enumerate(chunks, 1):
            print(f"\n--- Chunk {i} ({len(chunk):,} chars) ---\n")
            print(chunk[:500] + "..." if len(chunk) > 500 else chunk)
