#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TF-IDF 搜索引擎 — 自实现简版。
"""

import math
import re
from pathlib import Path
from typing import Optional

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent

# 缓存
_cache: dict = {"wiki_dir": None, "corpus": None, "idf": None, "mtime_sum": 0}


def tokenize(text: str) -> list[str]:
    """混合分词：中文 bigram + 英文空格分词"""
    tokens = []
    # 英文单词
    english_words = re.findall(r'[a-zA-Z0-9]+', text)
    tokens.extend(w.lower() for w in english_words)
    # 中文 bigram
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    for i in range(len(chinese_chars) - 1):
        tokens.append(chinese_chars[i] + chinese_chars[i + 1])
    tokens.extend(chinese_chars)
    return tokens


def compute_tf(tokens: list[str]) -> dict[str, float]:
    if not tokens:
        return {}
    freq: dict[str, int] = {}
    for t in tokens:
        freq[t] = freq.get(t, 0) + 1
    n = len(tokens)
    return {t: c / n for t, c in freq.items()}


def build_corpus(wiki_dir: Path) -> list[dict]:
    """扫描 wiki/ 下所有 .md 文件"""
    docs = []
    pattern = re.compile(r'^---\n(.*?)\n---\n', re.DOTALL)

    for md_file in sorted(wiki_dir.rglob("*.md")):
        if md_file.name == "INDEX.md":
            continue
        rel = md_file.relative_to(wiki_dir)
        raw = md_file.read_text(encoding="utf-8", errors="ignore")

        fm_text = ""
        body_text = raw
        m = pattern.match(raw)
        if m:
            fm_text = m.group(1)
            body_text = raw[m.end():]

        title_match = re.search(r'^#\s+(.+)', body_text, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else md_file.stem

        docs.append({
            "filename": str(rel),
            "filepath": md_file,
            "title": title,
            "frontmatter_text": fm_text,
            "body_text": body_text,
            "full_text": raw,
        })
    return docs


def build_idf(corpus: list[dict]) -> dict[str, float]:
    N = len(corpus)
    df: dict[str, int] = {}
    for doc in corpus:
        tokens = set(tokenize(doc["full_text"]))
        for t in tokens:
            df[t] = df.get(t, 0) + 1
    return {t: math.log((N + 1) / (cnt + 1)) + 1 for t, cnt in df.items()}


def score_document(query_tokens: list[str], doc: dict, idf: dict[str, float]) -> float:
    """加权 TF-IDF：标题 x3, frontmatter x2, 正文 x1"""
    title_tf = compute_tf(tokenize(doc["title"]))
    fm_tf = compute_tf(tokenize(doc["frontmatter_text"]))
    body_tf = compute_tf(tokenize(doc["body_text"]))

    score = 0.0
    for qt in query_tokens:
        idf_val = idf.get(qt, 1.0)
        score += 3.0 * title_tf.get(qt, 0.0) * idf_val
        score += 2.0 * fm_tf.get(qt, 0.0) * idf_val
        score += 1.0 * body_tf.get(qt, 0.0) * idf_val
    return score


def extract_snippet(text: str, query_tokens: list[str], window: int = 120) -> str:
    """提取包含查询词的上下文片段"""
    lower = text.lower()
    best_pos = -1
    for qt in query_tokens:
        pos = lower.find(qt)
        if pos != -1:
            best_pos = pos
            break
    if best_pos == -1:
        clean = re.sub(r'^---.*?---\n', '', text, flags=re.DOTALL).strip()
        return clean[:window]

    start = max(0, best_pos - window // 2)
    end = min(len(text), best_pos + window // 2)
    snippet = text[start:end].replace('\n', ' ').strip()
    if start > 0:
        snippet = '…' + snippet
    if end < len(text):
        snippet = snippet + '…'
    return snippet


def _get_mtime_sum(wiki_dir: Path) -> float:
    return sum(f.stat().st_mtime for f in wiki_dir.rglob("*.md") if f.is_file())


def _get_cached_corpus_idf(wiki_dir: Path) -> tuple[list[dict], dict]:
    mtime_sum = _get_mtime_sum(wiki_dir)
    if (
        _cache["wiki_dir"] == wiki_dir
        and _cache["corpus"] is not None
        and _cache["mtime_sum"] == mtime_sum
    ):
        return _cache["corpus"], _cache["idf"]

    corpus = build_corpus(wiki_dir)
    idf = build_idf(corpus)
    _cache.update({"wiki_dir": wiki_dir, "corpus": corpus, "idf": idf, "mtime_sum": mtime_sum})
    return corpus, idf


def search_wiki(query: str, wiki_dir: str = None, top_k: int = 5) -> list[dict]:
    """搜索 wiki 条目"""
    wd = Path(wiki_dir) if wiki_dir else ROOT / "wiki"
    if not wd.exists():
        return []

    corpus, idf = _get_cached_corpus_idf(wd)
    if not corpus:
        return []

    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    scored = []
    for doc in corpus:
        s = score_document(query_tokens, doc, idf)
        if s > 0:
            snippet = extract_snippet(doc["body_text"], query_tokens)
            scored.append({
                "filename": doc["filename"],
                "title": doc["title"],
                "score": round(s, 4),
                "snippet": snippet,
                "filepath": str(doc["filepath"]),
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


if __name__ == "__main__":
    import sys
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    if not query:
        print("用法: python tools/search.py <查询词>")
        sys.exit(1)

    results = search_wiki(query, str(ROOT / "wiki"), top_k=10)
    for i, r in enumerate(results, 1):
        print(f"{i}. {r['title']} (score={r['score']})")
        print(f"   {r['snippet'][:100]}...\n")
