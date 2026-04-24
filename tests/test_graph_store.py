"""知识图谱存储测试"""
import pytest
import tempfile
import os
from pathlib import Path

from tools.graph_store import GraphStore


class TestInferEntityType:
    """实体类型推断测试"""

    def setup_method(self):
        self.store = GraphStore(":memory:")

    def test_medical_standard_gb(self):
        assert self.store.infer_entity_type("GB_9706.225-2021") == "medical_standard"

    def test_medical_standard_yy(self):
        assert self.store.infer_entity_type("YY_0505-2012") == "medical_standard"

    def test_medical_device_ecg(self):
        assert self.store.infer_entity_type("心电图机") == "medical_device"

    def test_medical_device_ct(self):
        assert self.store.infer_entity_type("CT扫描仪") == "medical_device"

    def test_diagnosis_term(self):
        assert self.store.infer_entity_type("心肌梗死诊断") == "diagnosis_term"

    def test_framework_vue(self):
        assert self.store.infer_entity_type("Vue组件开发") == "framework"

    def test_framework_fastapi(self):
        assert self.store.infer_entity_type("FastAPI教程") == "framework"

    def test_standard(self):
        assert self.store.infer_entity_type("开发规范") == "standard"

    def test_system(self):
        # "合同管理系统" 先匹配到 contract_type（合同），是合理的
        assert self.store.infer_entity_type("合同管理系统") == "contract_type"

    def test_system_pure(self):
        assert self.store.infer_entity_type("管理平台") == "system"

    def test_default_concept(self):
        assert self.store.infer_entity_type("随机概念") == "concept"

    def test_infer_from_content(self):
        content = "这是一台心电图设备的技术说明"
        assert self.store.infer_entity_type("unknown", content) == "medical_device"


class TestAddEntity:
    """添加实体测试"""

    def setup_method(self):
        self.store = GraphStore(":memory:")

    def test_add_basic_entity(self):
        self.store.add_entity("测试实体", "concept", 0.8)
        entity = self.store.get_entity("测试实体")
        assert entity is not None
        assert entity["entity_type"] == "concept"
        assert entity["confidence"] == 0.8

    def test_add_entity_auto_infer(self):
        self.store.add_entity("心电图机")
        entity = self.store.get_entity("心电图机")
        assert entity["entity_type"] == "medical_device"

    def test_update_entity(self):
        self.store.add_entity("实体A", "concept", 0.5)
        self.store.add_entity("实体A", "technology", 0.9)
        entity = self.store.get_entity("实体A")
        assert entity["entity_type"] == "technology"
        assert entity["confidence"] == 0.9


class TestAddRelation:
    """添加关系测试"""

    def setup_method(self):
        self.store = GraphStore(":memory:")

    def test_add_directed_relation(self):
        self.store.add_relation("A", "B", "depends_on")
        neighbors = self.store.get_neighbors("A")
        assert len(neighbors) == 1
        assert neighbors[0]["entity"] == "B"
        assert neighbors[0]["relation_type"] == "depends_on"
        assert neighbors[0]["direction"] == "out"

    def test_add_undirected_relation(self):
        self.store.add_relation("A", "B", "relates_to")
        neighbors_a = self.store.get_neighbors("A")
        neighbors_b = self.store.get_neighbors("B")
        # 无向关系双方都能看到
        assert len(neighbors_a) == 1
        assert len(neighbors_b) == 1

    def test_undirected_no_duplicate(self):
        """无向关系避免重复存储"""
        self.store.add_relation("A", "B", "relates_to")
        self.store.add_relation("B", "A", "relates_to")
        neighbors = self.store.get_neighbors("A")
        assert len(neighbors) == 1  # 只有一条

    def test_unknown_relation_type_defaults_to_relates(self):
        self.store.add_relation("A", "B", "unknown_type")
        neighbors = self.store.get_neighbors("A")
        assert neighbors[0]["relation_type"] == "relates_to"


class TestTraverse:
    """图遍历测试"""

    def setup_method(self):
        self.store = GraphStore(":memory:")
        # 构建测试图: A -> B -> C, A -> D
        self.store.add_entity("A")
        self.store.add_entity("B")
        self.store.add_entity("C")
        self.store.add_entity("D")
        self.store.add_relation("A", "B", "depends_on")
        self.store.add_relation("B", "C", "depends_on")
        self.store.add_relation("A", "D", "relates_to")

    def test_bfs_traverse_depth_1(self):
        result = self.store.traverse("A", depth=1)
        assert len(result) == 3  # A, B, D
        entities = [r["entity"] for r in result]
        assert "A" in entities
        assert "B" in entities
        assert "D" in entities
        assert "C" not in entities

    def test_bfs_traverse_depth_2(self):
        result = self.store.traverse("A", depth=2)
        assert len(result) == 4  # A, B, D, C
        entities = [r["entity"] for r in result]
        assert "C" in entities

    def test_traverse_no_cycles(self):
        """遍历不重复访问"""
        # 添加循环: C -> A
        self.store.add_relation("C", "A", "relates_to")
        result = self.store.traverse("A", depth=3)
        entities = [r["entity"] for r in result]
        assert entities.count("A") == 1


class TestGetStats:
    """统计测试"""

    def setup_method(self):
        self.store = GraphStore(":memory:")

    def test_empty_stats(self):
        stats = self.store.get_stats()
        assert stats["entities"] == 0
        assert stats["relations"] == 0

    def test_stats_with_data(self):
        self.store.add_entity("A", "concept", 0.8)
        self.store.add_entity("B", "technology", 0.9)
        self.store.add_relation("A", "B", "depends_on")
        stats = self.store.get_stats()
        assert stats["entities"] == 2
        assert stats["relations"] == 1
        assert "concept" in stats["entity_types"]
        assert "depends_on" in stats["relation_types"]


class TestRebuildFromWiki:
    """重建索引测试"""

    def setup_method(self):
        # 创建临时 wiki 目录
        self.temp_dir = tempfile.mkdtemp()
        self.wiki_path = Path(self.temp_dir) / "wiki"
        self.wiki_path.mkdir()

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_rebuild_basic(self):
        # 创建测试条目
        entry_content = """---
entity_type: concept
confidence:
  base_score: 0.8
---

# 测试条目

这是一个测试，包含 [[另一个条目]] 链接。
"""
        (self.wiki_path / "测试条目.md").write_text(entry_content, encoding="utf-8")

        store = GraphStore(":memory:")
        result = store.rebuild_from_wiki(str(self.wiki_path))

        assert result["entities"] == 1
        assert result["relations"] >= 1  # 至少有一个 wiki link
