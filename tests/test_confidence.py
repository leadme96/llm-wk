"""置信度评分引擎测试"""
import pytest
from tools.confidence import ConfidenceEngine, update_all_confidence, get_confidence_stats


class TestInferSourceType:
    """来源类型推断测试"""

    def setup_method(self):
        self.engine = ConfidenceEngine()

    def test_official_from_path(self):
        assert self.engine.infer_source_type("service_xxx_官方.md") == "official"

    def test_official_from_content(self):
        content = "这是 official documentation 的说明"
        assert self.engine.infer_source_type("unknown.md", content) == "official"

    def test_paper_from_path(self):
        assert self.engine.infer_source_type("arxiv_paper.md") == "paper"

    def test_paper_from_content(self):
        content = "这篇 research paper 提出了新方法"
        assert self.engine.infer_source_type("notes.md", content) == "paper"

    def test_blog_from_path(self):
        assert self.engine.infer_source_type("service_FastApi_项目前端.md") == "blog"

    def test_forum_from_path(self):
        assert self.engine.infer_source_type("community_discussion.md") == "forum"

    def test_forum_from_content(self):
        content = "来自 stack overflow 的讨论"
        assert self.engine.infer_source_type("notes.md", content) == "forum"

    def test_unknown_when_no_match(self):
        assert self.engine.infer_source_type("random_notes.md", "普通内容") == "unknown"

    def test_empty_content(self):
        result = self.engine.infer_source_type("random.md", "")
        assert result == "unknown"

    def test_priority_first_match(self):
        """official 规则优先于 blog"""
        content = "这是 official documentation"
        assert self.engine.infer_source_type("service_xxx.md", content) == "official"


class TestComputeBaseScore:
    """基线分数计算测试"""

    def setup_method(self):
        self.engine = ConfidenceEngine()

    def test_official_score(self):
        assert self.engine.compute_base_score("official") == 0.95

    def test_paper_score(self):
        assert self.engine.compute_base_score("paper") == 0.85

    def test_blog_score(self):
        assert self.engine.compute_base_score("blog") == 0.70

    def test_forum_score(self):
        assert self.engine.compute_base_score("forum") == 0.50

    def test_unknown_score(self):
        assert self.engine.compute_base_score("unknown") == 0.60

    def test_invalid_type_default(self):
        assert self.engine.compute_base_score("nonexistent") == 0.60


class TestBoostOnAccess:
    """访问提升测试"""

    def setup_method(self):
        self.engine = ConfidenceEngine()

    def test_no_access_no_boost(self):
        entry = {"confidence": {"base_score": 0.7, "access_count": 0}}
        assert self.engine.boost_on_access(entry) == 0.7

    def test_single_access_boost(self):
        entry = {"confidence": {"base_score": 0.7, "access_count": 1}}
        result = self.engine.boost_on_access(entry)
        assert result == pytest.approx(0.72, abs=0.01)

    def test_max_boost_cap(self):
        """提升不超过 0.2"""
        entry = {"confidence": {"base_score": 0.7, "access_count": 100}}
        result = self.engine.boost_on_access(entry)
        assert result == pytest.approx(0.9, abs=0.01)  # 0.7 + 0.2

    def test_score_capped_at_1(self):
        """总分不超过 1.0"""
        entry = {"confidence": {"base_score": 0.95, "access_count": 100}}
        result = self.engine.boost_on_access(entry)
        assert result <= 1.0


class TestCreateConfidenceField:
    """confidence 字段创建测试"""

    def setup_method(self):
        self.engine = ConfidenceEngine()

    def test_basic_field(self):
        field = self.engine.create_confidence_field("service_xxx.md")
        assert "base_score" in field
        assert "source_type" in field
        assert "verified_count" in field
        assert "access_count" in field
        assert "last_accessed" in field
        assert "decay_factor" in field
        assert "locked" in field

    def test_default_values(self):
        field = self.engine.create_confidence_field("random.md")
        assert field["base_score"] > 0
        assert field["base_score"] <= 1.0
        assert field["verified_count"] == 0
        assert field["access_count"] == 0
        assert field["last_accessed"] is None
        assert field["decay_factor"] == 1.0
        assert field["locked"] is False

    def test_inferred_source_type(self):
        field = self.engine.create_confidence_field("service_xxx_官方.md")
        assert field["source_type"] == "official"

    def test_custom_params(self):
        field = self.engine.create_confidence_field(
            "test.md", access_count=5, verified_count=2, locked=True
        )
        assert field["access_count"] == 5
        assert field["verified_count"] == 2
        assert field["locked"] is True


class TestApplyDecay:
    """衰减接口测试（P2b 实现前返回 base_score）"""

    def setup_method(self):
        self.engine = ConfidenceEngine()

    def test_returns_base_score_before_p2b(self):
        entry = {"confidence": {"base_score": 0.8}}
        result = self.engine.apply_decay(entry, hours_since_access=720)
        assert result == 0.8


class TestConfigOverride:
    """配置覆盖测试"""

    def test_custom_half_life(self):
        engine = ConfidenceEngine(config={"half_life_hours": 360})
        assert engine.half_life_hours == 360

    def test_default_half_life(self):
        engine = ConfidenceEngine()
        assert engine.half_life_hours == 720
