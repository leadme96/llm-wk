#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
向量搜索引擎 — 基于 sentence-transformers + Faiss。

用法：
  python tools/vector_search.py "心脏病" --top-k 10     # 向量搜索
  python tools/vector_search.py "心脏病" --mode hybrid   # 混合搜索
  python tools/vector_search.py --build                  # 构建索引
  python tools/vector_search.py --stats                  # 索引统计
"""

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Optional
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class VectorSearchEngine:
    """向量搜索引擎"""

    DEFAULT_CONFIG = {
        "model": "paraphrase-multilingual-MiniLM-L12-v2",
        "dimension": 384,
        "cache_dir": ".state/vectors/model",
        "rrf_k": 60,
        "weights": {
            "bm25": 0.4,
            "vector": 0.6,
        },
    }

    def __init__(self, config: dict = None):
        """
        初始化向量搜索引擎。

        Args:
            config: 可选配置字典
        """
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self.vectors_dir = ROOT / ".state" / "vectors"
        self.vectors_dir.mkdir(parents=True, exist_ok=True)

        self._model = None
        self._index = None
        self._metadata = {}  # {id: int_index, ...}

    @property
    def model(self):
        """懒加载模型"""
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            cache_dir = self.vectors_dir / "model"
            self._model = SentenceTransformer(
                self.config["model"],
                cache_folder=str(cache_dir),
            )
        return self._model

    def embed(self, text: str):
        """
        生成向量嵌入。

        Args:
            text: 输入文本

        Returns:
            numpy 数组
        """
        return self.model.encode(text, normalize_embeddings=True)

    def build_index(self, wiki_dir: str = None) -> dict:
        """
        构建 Faiss 索引。

        Args:
            wiki_dir: wiki 目录路径

        Returns:
            统计信息
        """
        import faiss
        import numpy as np
        import re

        wiki_path = Path(wiki_dir) if wiki_dir else ROOT / "wiki"
        if not wiki_path.exists():
            return {"indexed": 0, "error": "wiki 目录不存在"}

        # 收集所有条目文本
        entries = []
        for md_file in wiki_path.glob("*.md"):
            if md_file.name == "INDEX.md":
                continue
            content = md_file.read_text(encoding="utf-8", errors="ignore")

            # 去掉 frontmatter
            body = content
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if fm_match:
                body = content[fm_match.end():]

            entries.append({
                "id": md_file.stem,
                "text": body[:2000],  # 限制长度
            })

        if not entries:
            return {"indexed": 0}

        # 生成向量
        texts = [e["text"] for e in entries]
        embeddings = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

        # 创建 Faiss 索引
        dimension = embeddings.shape[1]
        index = faiss.IndexFlatIP(dimension)
        index.add(embeddings.astype('float32'))

        # 保存索引
        faiss.write_index(index, str(self.vectors_dir / "index.faiss"))

        # 保存 metadata
        metadata = {e["id"]: i for i, e in enumerate(entries)}
        with open(self.vectors_dir / "index.metadata", "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False)

        # 保存配置
        with open(self.vectors_dir / "config.json", "w", encoding="utf-8") as f:
            json.dump({"dimension": dimension, "count": len(entries)}, f)

        self._index = index
        self._metadata = metadata

        return {"indexed": len(entries), "dimension": dimension}

    def _load_index(self):
        """加载已有的 Faiss 索引"""
        if self._index is not None:
            return True

        index_path = self.vectors_dir / "index.faiss"
        metadata_path = self.vectors_dir / "index.metadata"

        if not index_path.exists() or not metadata_path.exists():
            return False

        import faiss

        self._index = faiss.read_index(str(index_path))
        with open(metadata_path, "r", encoding="utf-8") as f:
            self._metadata = json.load(f)

        return True

    def search(self, query: str, top_k: int = 10) -> list:
        """
        向量搜索。

        Args:
            query: 查询文本
            top_k: 返回数量

        Returns:
            结果列表 [{id, score}]
        """
        if not self._load_index():
            return []

        import numpy as np

        query_vec = self.embed(query).reshape(1, -1).astype('float32')
        scores, ids = self._index.search(query_vec, min(top_k, self._index.ntotal))

        # 反向映射: int_index -> id
        id_map = {v: k for k, v in self._metadata.items()}

        results = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:
                continue
            entry_id = id_map.get(idx)
            if entry_id is not None:
                results.append({
                    "id": entry_id,
                    "score": float(score),
                })

        return results

    def hybrid_search(self, query: str, top_k: int = 10, wiki_dir: str = None) -> list:
        """
        混合检索：BM25 + Vector，RRF 融合。

        Args:
            query: 查询文本
            top_k: 返回数量
            wiki_dir: wiki 目录

        Returns:
            结果列表 [{id, score}]
        """
        from tools.search import search_wiki

        wd = wiki_dir or str(ROOT / "wiki")

        # BM25 搜索
        bm25_results = search_wiki(query, wd, top_k=15)
        bm25_formatted = [{"id": r["filename"].replace(".md", ""), "score": r["score"]} for r in bm25_results]

        # 向量搜索
        vector_results = self.search(query, top_k=15)

        # RRF 融合
        weights = self.config.get("weights", {"bm25": 0.4, "vector": 0.6})
        results_list = [bm25_formatted, vector_results]
        fused = self.rrf_fusion(results_list, weights, apply_confidence_weight=True)

        return fused[:top_k]

    def rrf_fusion(
        self,
        results_list: list,
        weights: dict = None,
        k: int = None,
        apply_confidence_weight: bool = False,
    ) -> list:
        """
        Reciprocal Rank Fusion (加权版)。

        Args:
            results_list: 各路搜索结果列表
            weights: 各路权重 {"bm25": 0.4, "vector": 0.6}
            k: RRF 参数
            apply_confidence_weight: 是否应用置信度加权

        Returns:
            融合结果 [{id, score}]
        """
        import re

        if weights is None:
            weights = {"bm25": 0.4, "vector": 0.6}
        if k is None:
            k = self.config.get("rrf_k", 60)

        weight_values = list(weights.values())
        scores = defaultdict(float)

        for results, w in zip(results_list, weight_values):
            for rank, doc in enumerate(results, 1):
                doc_id = doc.get("id", doc.get("filename", ""))
                scores[doc_id] += w * (1 / (k + rank))

        # 应用置信度加权
        if apply_confidence_weight:
            for doc_id in scores:
                confidence = self._get_entry_confidence(doc_id)
                scores[doc_id] *= confidence

        sorted_results = sorted(scores.items(), key=lambda x: -x[1])
        return [{"id": doc_id, "score": round(score, 4)} for doc_id, score in sorted_results]

    def _get_entry_confidence(self, entry_name: str) -> float:
        """获取条目的置信度"""
        import re

        entry_path = ROOT / "wiki" / f"{entry_name}.md"
        if not entry_path.exists():
            return 0.5

        try:
            content = entry_path.read_text(encoding="utf-8", errors="ignore")
            fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if fm_match:
                frontmatter = yaml.safe_load(fm_match.group(1))
                conf = frontmatter.get("confidence", {})
                return conf.get("base_score", 0.5)
        except Exception:
            pass
        return 0.5

    def get_stats(self) -> dict:
        """
        获取索引统计信息。

        Returns:
            统计字典
        """
        index_path = self.vectors_dir / "index.faiss"
        metadata_path = self.vectors_dir / "index.metadata"
        config_path = self.vectors_dir / "config.json"

        if not index_path.exists():
            return {"indexed": 0, "status": "not_built"}

        stats = {"status": "ready"}

        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                stats["dimension"] = cfg.get("dimension")
                stats["indexed"] = cfg.get("count", 0)

        if metadata_path.exists():
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
                stats["entries"] = len(metadata)

        stats["index_size_bytes"] = index_path.stat().st_size

        return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="向量搜索引擎")
    parser.add_argument("query", nargs="?", default=None, help="搜索查询")
    parser.add_argument("--top-k", type=int, default=10, help="返回数量")
    parser.add_argument("--mode", choices=["vector", "hybrid"], default="vector", help="搜索模式")
    parser.add_argument("--build", action="store_true", help="构建索引")
    parser.add_argument("--stats", action="store_true", help="索引统计")
    args = parser.parse_args()

    engine = VectorSearchEngine()

    if args.build:
        result = engine.build_index()
        print(f"索引构建完成: {result['indexed']} 条目")
        sys.exit(0)

    if args.stats:
        stats = engine.get_stats()
        print(f"状态: {stats['status']}")
        print(f"索引条目: {stats.get('indexed', 0)}")
        print(f"向量维度: {stats.get('dimension', 'N/A')}")
        sys.exit(0)

    if args.query:
        if args.mode == "hybrid":
            results = engine.hybrid_search(args.query, args.top_k)
        else:
            results = engine.search(args.query, args.top_k)

        for i, r in enumerate(results, 1):
            print(f"{i}. {r['id']} (score={r['score']})")
        sys.exit(0)

    parser.print_help()
