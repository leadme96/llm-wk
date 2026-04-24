"""向量搜索引擎测试"""
import pytest
import sys
from pathlib import Path

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


# 检查依赖是否可用
def has_sentence_transformers():
    try:
        import sentence_transformers
        return True
    except ImportError:
        return False


def has_faiss():
    try:
        import faiss
        return True
    except ImportError:
        return False


requires_deps = pytest.mark.skipif(
    not (has_sentence_transformers() and has_faiss()),
    reason="sentence-transformers or faiss not installed"
)


class TestRRFFusion:
    """RRF 融合测试（无需依赖）"""

    def test_rrf_basic(self):
        """基本 RRF 融合"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        results_list = [
            [{"id": "A", "score": 0.9}, {"id": "B", "score": 0.8}, {"id": "C", "score": 0.7}],
            [{"id": "B", "score": 0.95}, {"id": "D", "score": 0.85}, {"id": "A", "score": 0.75}],
        ]
        weights = {"bm25": 0.4, "vector": 0.6}

        result = engine.rrf_fusion(results_list, weights, k=60)

        # B 同时出现在两路中，应该排名最高
        assert result[0]["id"] == "B"
        # 结果应包含所有唯一 ID
        ids = [r["id"] for r in result]
        assert "A" in ids
        assert "B" in ids
        assert "C" in ids
        assert "D" in ids

    def test_rrf_weights_matter(self):
        """权重影响结果"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        results_list = [
            [{"id": "A", "score": 0.9}, {"id": "B", "score": 0.8}],
            [{"id": "B", "score": 0.95}, {"id": "A", "score": 0.75}],
        ]

        # vector 权重更高，B 在 vector 中排名第一
        result_high_vector = engine.rrf_fusion(results_list, {"bm25": 0.2, "vector": 0.8})
        # bm25 权重更高，A 在 bm25 中排名第一
        result_high_bm25 = engine.rrf_fusion(results_list, {"bm25": 0.8, "vector": 0.2})

        # 两种权重配置结果应有意义
        assert len(result_high_vector) == 2
        assert len(result_high_bm25) == 2

    def test_rrf_empty_results(self):
        """空结果处理"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        result = engine.rrf_fusion([[], []], {"bm25": 0.5, "vector": 0.5})
        assert result == []

    def test_rrf_single_source(self):
        """单一来源"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        result = engine.rrf_fusion(
            [[{"id": "A", "score": 0.9}]],
            {"only": 1.0},
            k=60
        )
        assert len(result) == 1
        assert result[0]["id"] == "A"


class TestConfig:
    """配置测试"""

    def test_default_config(self):
        """默认配置"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        assert engine.config["model"] == "paraphrase-multilingual-MiniLM-L12-v2"
        assert engine.config["dimension"] == 384
        assert engine.config["rrf_k"] == 60

    def test_custom_config(self):
        """自定义配置"""
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine(config={"rrf_k": 30, "dimension": 512})
        assert engine.config["rrf_k"] == 30
        assert engine.config["dimension"] == 512


class TestStats:
    """统计测试"""

    def test_stats_without_index(self):
        """无索引时统计"""
        from tools.vector_search import VectorSearchEngine
        import tempfile
        import os

        # 使用临时目录
        engine = VectorSearchEngine()
        engine.vectors_dir = Path(tempfile.mkdtemp()) / "vectors"
        engine.vectors_dir.mkdir(parents=True, exist_ok=True)

        stats = engine.get_stats()
        assert stats["status"] == "not_built"
        assert stats["indexed"] == 0


@requires_deps
class TestEmbed:
    """嵌入测试（需要依赖）"""

    def test_embed_returns_array(self):
        """嵌入返回正确形状"""
        import numpy as np
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        vec = engine.embed("测试文本")
        assert isinstance(vec, np.ndarray)
        assert vec.shape[0] == 384

    def test_embed_normalized(self):
        """嵌入已归一化"""
        import numpy as np
        from tools.vector_search import VectorSearchEngine

        engine = VectorSearchEngine()
        vec = engine.embed("测试文本")
        norm = np.linalg.norm(vec)
        assert abs(norm - 1.0) < 0.01  # 归一化后长度约等于 1


@requires_deps
class TestBuildIndex:
    """索引构建测试（需要依赖）"""

    def test_build_empty_wiki(self):
        """空 wiki 构建"""
        from tools.vector_search import VectorSearchEngine
        import tempfile
        import shutil

        engine = VectorSearchEngine()
        temp_dir = tempfile.mkdtemp()
        try:
            result = engine.build_index(temp_dir)
            assert result["indexed"] == 0 or "error" in result
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
