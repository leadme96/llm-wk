#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XML 响应解析器 — 从 LLM 输出中提取 <wiki_entry> 标签内容。
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def _clean_content(content: str) -> str:
    """清理 content：合并连续3个以上空行为2个。"""
    content = content.strip()
    content = re.sub(r'\n{3,}', '\n\n', content)
    return content


def _extract_tag(text: str, tag: str) -> Optional[str]:
    """从文本中提取单个标签的内容（非贪婪）。"""
    pattern = rf'<{tag}>(.*?)</{tag}>'
    m = re.search(pattern, text, re.DOTALL)
    return m.group(1).strip() if m else None


def parse_wiki_entries(response: str) -> list:
    """
    从 LLM 响应中解析 <wiki_entry> 标签。
    返回：[{"filename": "xxx.md", "action": "create|update", "content": "..."}]
    """
    entries = []

    pattern = r'<wiki_entry>(.*?)</wiki_entry>'
    blocks = re.findall(pattern, response, re.DOTALL)

    if not blocks:
        pattern_loose = r'<wiki_entry\b[^>]*>(.*?)</wiki_entry>'
        blocks = re.findall(pattern_loose, response, re.DOTALL)

    if not blocks:
        logger.warning("无法从响应中解析 <wiki_entry> 块")
        return []

    for block in blocks:
        filename = _extract_tag(block, 'filename')
        action = _extract_tag(block, 'action')
        content = _extract_tag(block, 'content')

        if not filename:
            logger.warning("wiki_entry 缺少 <filename>，跳过")
            continue

        if not action:
            action = 'create'
        action = action.strip().lower()
        if action not in ('create', 'update'):
            action = 'create'

        if content is None:
            content = ''

        entries.append({
            'filename': filename,
            'action': action,
            'content': _clean_content(content),
        })

    return entries
