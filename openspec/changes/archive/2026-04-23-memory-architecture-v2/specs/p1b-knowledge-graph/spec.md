# Spec: 知识图谱类型化（Knowledge Graph Typing）

## Context

当前系统支持 `[[双向链接]]`，但链接无类型，节点无分类。GraphView 无法展示实体类型和关系语义。

**目标：** 为条目添加实体类型和关系类型，实现带类型的知识图谱。

## Requirements

### R1: 实体类型定义

支持 15 种实体类型，覆盖通用、医疗、软件工程、合同管理领域：

```yaml
# 通用
concept, technology, pattern, standard

# 医疗
medical_device, medical_standard, diagnosis_term

# 软件
framework, api, workflow

# 合同
contract_type, system

# 元类型
methodology, question
```

### R2: 关系类型定义

支持 15 种关系类型，分为有向和无向：

```yaml
# 有向关系（source → target 语义明确）
DIRECTED_RELATIONS:
  depends_on: "A depends_on B → A 依赖 B"
  extends: "A extends B → A 扩展 B"
  implements: "A implements B → A 实现 B"
  causes: "A causes B → A 导致 B"
  prevents: "A prevents B → A 阻止 B"
  part_of: "A part_of B → A 是 B 的一部分"
  specializes: "A specializes B → A 特化 B"
  diagnoses: "A diagnoses B → A 诊断 B"
  treated_by: "A treated_by B → A 由 B 治疗"
  compliant_with: "A compliant_with B → A 符合 B"
  uses: "A uses B → A 使用 B"
  provides: "A provides B → A 提供 B"
  configures: "A configures B → A 配置 B"

# 无向关系（双向语义相同）
UNDIRECTED_RELATIONS:
  relates_to: "A relates_to B ≡ B relates_to A"
  contradicts: "A contradicts B ≡ B contradicts A"
  conflicts_with: "A conflicts_with B ≡ B conflicts_with A"
```

### R3: Frontmatter 扩展

```yaml
---
entity_type: medical_device
relations:
  - target: 心电图首要诊断术语
    type: diagnoses
  - target: GB_9706.225-2021
    type: compliant_with
---
```

### R4: 类型推断规则

编译时自动推断实体类型：

```python
INFERENCE_RULES = [
    (r"^GB_\d+", "medical_standard"),
    (r"^YY_\d+", "medical_standard"),
    (r"(心电图|CT|MRI|X光)", "medical_device"),
    (r"(诊断|症状|体征)", "diagnosis_term"),
    (r"(Fast|Django|Vue)", "framework"),
    (r"(规范|标准|指南)", "standard"),
    (r"(合同|协议)", "contract_type"),
    (r"(系统|平台)", "system"),
]
```

### R5: SQLite 图索引

创建 `.state/graph.db` 存储图结构：

```sql
CREATE TABLE entities (
    id TEXT PRIMARY KEY,       -- 条目名
    entity_type TEXT,
    confidence REAL,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE relations (
    source TEXT,
    target TEXT,
    relation_type TEXT,
    is_directed BOOLEAN,       -- 新增：标记有向/无向
    created_at TEXT,
    PRIMARY KEY (source, target, relation_type)
);

CREATE INDEX idx_relations_source ON relations(source);
CREATE INDEX idx_relations_target ON relations(target);
```

**关系存储约定：**
- 有向关系：按 frontmatter 定义的 source→target 存储
- 无向关系：按 `sorted([source, target])` 存储，避免重复

### R6: API 接口

| 端点 | 方法 | 描述 | 参数 | 成功响应 | 错误响应 |
|------|------|------|------|----------|----------|
| `/api/graph/entity/{name}` | GET | 获取实体详情 | - | 200: `{entity_type, confidence, ...}` | 404 |
| `/api/graph/relations/{name}` | GET | 获取实体关系 | `?direction=in\|out\|both` | 200: `[{target, type, ...}]` | 404 |
| `/api/graph/traverse` | GET | 图遍历 | `?start=xxx&depth=1-5&mode=bfs\|dfs` | 200: `[{entity, depth, path}]` | 400/404 |
| `/api/graph/rebuild` | POST | 重建图索引 | - | 202: `{task_id}` | 500 |

**分页：** 所有列表接口支持 `?offset=0&limit=20`

### R7: GraphView 增强

- 节点颜色按 entity_type 区分
- 边样式按 relation_type 区分（实线=有向，虚线=无向）
- 有向边显示箭头
- 悬停显示类型信息

---

## Acceptance Criteria

### AC-KG-001: 条目 frontmatter 包含 entity_type 字段

```gherkin
GIVEN: 一个条目 "心电图" 位于 wiki/
WHEN: 执行编译流程
THEN: 条目 frontmatter 包含 entity_type 字段
      AND entity_type 在 15 种预定义类型中
```

### AC-KG-002: 类型推断准确率 > 85%

```gherkin
GIVEN: 测试集包含 50 个已知类型的条目
WHEN: 执行编译流程
THEN: 推断正确率 >= 85%
```

### AC-KG-003: SQLite 图索引正确存储实体和关系

```gherkin
GIVEN: 条目 A 有 relations: [{target: B, type: depends_on}]
WHEN: 执行编译流程
THEN: SQLite relations 表包含 (source=A, target=B, relation_type=depends_on, is_directed=true)
      AND entities 表包含 A 和 B 的记录
```

### AC-KG-004: 无向关系避免重复存储

```gherkin
GIVEN: 条目 A 有 relations: [{target: B, type: relates_to}]
       条目 B 有 relations: [{target: A, type: relates_to}]
WHEN: 执行编译流程
THEN: SQLite relations 表只包含一条记录
      AND 记录为 (source=A, target=B, ...) 或 (source=B, target=A, ...)
```

### AC-KG-005: 图遍历 API 返回正确路径

```gherkin
GIVEN: 图中存在路径 A → B → C
WHEN: GET /api/graph/traverse?start=A&depth=2&mode=bfs
THEN: 返回 [{entity: A, depth: 0}, {entity: B, depth: 1}, {entity: C, depth: 2}]
```

### AC-KG-006: GraphView 显示类型颜色和边样式

```gherkin
GIVEN: 条目 A 的 entity_type = medical_device
       条目 A → B 的 relation_type = depends_on
WHEN: 前端渲染 GraphView
THEN: 节点 A 的颜色为 #E91E63 (medical_device 颜色)
      AND 边 A→B 为实线带箭头
```

---

## Error Handling

| 场景 | 处理方式 |
|------|----------|
| 条目不存在 | 返回 404 |
| entity_type 不在预定义列表 | 设为 "concept"，记录警告 |
| relation 的 target 条目不存在 | 创建 stub 条目，记录 info |
| SQLite 写入失败 | 回滚事务，返回 500 |
| traverse depth > 5 | 返回 400，提示 "max depth is 5" |

---

## Dependencies

- 依赖 P1a 置信度评分（confidence 字段）
- 需新增 `tools/graph_store.py`
- 需修改前端 `GraphView.vue`
