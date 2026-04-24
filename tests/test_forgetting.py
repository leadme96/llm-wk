"""遗忘曲线引擎测试"""
import pytest
import math

from tools.forgetting import ForgettingEngine


class TestComputeDecay:
    """衰减公式测试"""

    def setup_method(self):
        self.engine = ForgettingEngine()

    def test_no_decay_for_recent_access(self):
        """最近访问不衰减"""
        decay = self.engine.compute_decay(hours_since_access=0, access_count=0)
        assert decay == pytest.approx(1.0, abs=0.01)

    def test_decay_after_30_days_no_access(self):
        """30 天未访问，access_count=0"""
        # T = 720 * (1 + log10(1)) = 720
        # decay = 1 / (1 + 720/720) = 0.5
        decay = self.engine.compute_decay(hours_since_access=720, access_count=0)
        assert decay == pytest.approx(0.5, abs=0.01)

    def test_stability_increases_with_access(self):
        """访问次数增加稳定性"""
        decay_no_access = self.engine.compute_decay(hours_since_access=720, access_count=0)
        decay_with_access = self.engine.compute_decay(hours_since_access=720, access_count=10)

        # 有访问的衰减因子应该更大（衰减更慢）
        assert decay_with_access > decay_no_access

    def test_access_10_doubles_stability(self):
        """访问 10 次后稳定性翻倍"""
        # T = 720 * (1 + log10(11)) ≈ 720 * 2.04 ≈ 1470
        # decay = 1 / (1 + 720/1470) ≈ 0.67
        decay = self.engine.compute_decay(hours_since_access=720, access_count=10)
        assert decay == pytest.approx(0.67, abs=0.02)

    def test_decay_decreases_over_time(self):
        """时间越长衰减越大"""
        decay_30 = self.engine.compute_decay(hours_since_access=720, access_count=0)
        decay_60 = self.engine.compute_decay(hours_since_access=1440, access_count=0)

        assert decay_60 < decay_30


class TestShouldDecay:
    """衰减条件测试"""

    def setup_method(self):
        self.engine = ForgettingEngine()

    def test_locked_entry_not_decay(self):
        """锁定条目不衰减"""
        entry = {"confidence": {"locked": True}}
        assert not self.engine.should_decay(entry, days_since_created=30)

    def test_cooldown_entry_not_decay(self):
        """冷静期内不衰减"""
        entry = {"confidence": {"locked": False}}
        assert not self.engine.should_decay(entry, days_since_created=3)

    def test_normal_entry_should_decay(self):
        """正常条目应衰减"""
        entry = {"confidence": {"locked": False}}
        assert self.engine.should_decay(entry, days_since_created=10)

    def test_custom_cooldown(self):
        """自定义冷静期"""
        engine = ForgettingEngine(config={"cooldown_days": 14})
        entry = {"confidence": {"locked": False}}

        assert not engine.should_decay(entry, days_since_created=10)
        assert engine.should_decay(entry, days_since_created=15)


class TestApplyDecay:
    """应用衰减测试"""

    def setup_method(self):
        self.engine = ForgettingEngine()

    def test_locked_entry_unchanged(self):
        """锁定条目置信度不变"""
        entry = {"confidence": {"base_score": 0.9, "locked": True, "access_count": 0}}
        new_score = self.engine.apply_decay(entry, hours_since_access=720)
        assert new_score == 0.9

    def test_normal_decay(self):
        """正常衰减"""
        entry = {"confidence": {"base_score": 0.8, "locked": False, "access_count": 0}}
        new_score = self.engine.apply_decay(entry, hours_since_access=720)
        # 0.8 * 0.5 = 0.4
        assert new_score == pytest.approx(0.4, abs=0.01)

    def test_score_clamped_to_zero(self):
        """置信度不低于 0"""
        entry = {"confidence": {"base_score": 0.1, "locked": False, "access_count": 0}}
        # 极长时间未访问
        new_score = self.engine.apply_decay(entry, hours_since_access=100000)
        assert new_score >= 0.0


class TestShouldArchive:
    """归档判断测试"""

    def setup_method(self):
        self.engine = ForgettingEngine()

    def test_below_threshold_archive(self):
        """低于阈值应归档"""
        entry = {"confidence": {"base_score": 0.05}}
        assert self.engine.should_archive(entry)

    def test_above_threshold_no_archive(self):
        """高于阈值不归档"""
        entry = {"confidence": {"base_score": 0.5}}
        assert not self.engine.should_archive(entry)

    def test_custom_archive_threshold(self):
        """自定义归档阈值"""
        engine = ForgettingEngine(config={"archive_threshold": 0.3})
        entry = {"confidence": {"base_score": 0.25}}
        assert engine.should_archive(entry)


class TestConfig:
    """配置测试"""

    def test_default_config(self):
        """默认配置"""
        engine = ForgettingEngine()
        assert engine.config["base_half_life_hours"] == 720
        assert engine.config["cooldown_days"] == 7
        assert engine.config["archive_threshold"] == 0.1

    def test_custom_config(self):
        """自定义配置"""
        engine = ForgettingEngine(config={
            "base_half_life_hours": 360,
            "cooldown_days": 14,
            "archive_threshold": 0.2,
        })
        assert engine.config["base_half_life_hours"] == 360
        assert engine.config["cooldown_days"] == 14
        assert engine.config["archive_threshold"] == 0.2


class TestStats:
    """统计测试"""

    def test_stats_empty_wiki(self):
        """空 wiki 统计"""
        import tempfile
        from pathlib import Path
        import tools.forgetting as f

        original_root = f.ROOT
        with tempfile.TemporaryDirectory() as tmpdir:
            f.ROOT = Path(tmpdir)
            engine = ForgettingEngine()
            stats = engine.get_stats()
            assert stats["total"] == 0
            f.ROOT = original_root
