# Proposal: LLM Wiki V2 记忆架构增强

> 提案时间：2026-04-23
> 状态：待审批
> 来源：[brainstorm.md](./brainstorm.md)

---

## 概述

基于 Karpathy LLM Wiki V2 方法论，引入仿生学记忆架构，实现：
- **置信度评分** — 区分知识可靠性，动态演化
- **分层记忆架构** — Working/Episodic/Semantic/Procedural 四层
- **知识图谱类型化** — 15 种实体类型 + 15 种关系类型
- **混合检索** — BM25 + Vector + Graph 三路融合
- **遗忘曲线治理** — 自动衰减、归档、层迁移

---

## 范围

### In Scope

| 模块 | 工作内容 | 优先级 |
|------|----------|--------|
| **tools/confidence.py** | 置信度评分引擎 | P1 |
| **tools/vector_search.py** | 向量搜索（sentence-transformers + faiss） | P1 |
| **tools/graph_store.py** | 知识图谱存储（SQLite + Markdown 双模式） | P1 |
| **tools/memory_manager.py** | 分层记忆管理器 | P2 |
| **tools/forgetting.py** | 遗忘曲线治理引擎 | P2 |
| **backend/app/api/** | 新增置信度、图谱、向量搜索 API | P1 |
| **frontend/** | 图谱可视化增强、置信度展示 | P1 |
| **config.yaml** | 新增 memory、search 配置节 | P1 |

### Out of Scope

- MCP 协议支持（未来 Phase）
- 视频字幕提取（已有独立工具）
- 分布式向量索引（单机 faiss 足够）

---

## 决策追溯

> 以下决策源自 [brainstorm.md](./brainstorm.md) 探索

### D1: 置信度评分 — 混合模式

**决策**：静态基线 + 动态调整

```python
final_confidence = static_base * source_weight * time_factor
                 + dynamic_verified_boost
                 - contradiction_penalty
```

**来源类型权重：**
| 类型 | 基础分 | 示例 |
|------|--------|------|
| official | 0.95 | 官方文档、RFC、国标 |
| paper | 0.85 | 学术论文、技术报告 |
| blog | 0.70 | 技术博客、教程 |
| forum | 0.50 | 论坛讨论、问答 |
| unknown | 0.60 | 默认值 |

**动态因子：**
- 访问即验证：每次被阅读/引用 +0.02
- 时间衰减：30天半衰期
- 矛盾发现：自动降权

**brainstorm 参考**：Q1 方案 C

---

### D2: 分层记忆架构 — 完整四层

**决策**：实现完整四层架构

```
.state/memory/
├── working/           # 工作记忆（当前会话）
│   └── session_*.json
├── episodic/          # 情景记忆（最近7天）
│   └── daily_*.json
├── semantic/          # 语义记忆（长期知识）
│   ├── core/          # 手动标记核心
│   ├── tier1/         # 置信度 > 0.8
│   ├── tier2/         # 置信度 0.5-0.8
│   └── tier3/         # 置信度 < 0.5
└── procedural/        # 程序记忆
    └── patterns/
```

**层级特性：**
| 层级 | 存储周期 | 清理策略 | 搜索优先级 |
|------|----------|----------|------------|
| working | 当前会话 | 会话结束压缩 | 最高 |
| episodic | ~7 天 | 滚动归档 | 高 |
| semantic | 永久 | 遗忘曲线衰减 | 中 |
| procedural | 永久 | 手动管理 | 低 |

**brainstorm 参考**：D1 决策确认

---

### D3: 知识图谱类型化 — 业务特定

**决策**：扩展 15 种实体类型 + 15 种关系类型

**实体类型：**
```yaml
# 通用类型
concept, technology, pattern, standard

# 医疗领域
medical_device, medical_standard, diagnosis_term

# 软件工程
framework, api, workflow

# 合同管理
contract_type, system

# 元类型
methodology, question
```

**关系类型：**
```yaml
# 通用
relates_to, depends_on, extends, implements, contradicts

# 因果
causes, prevents

# 层级
part_of, has_part, specializes

# 医疗
diagnoses, treated_by, compliant_with

# 软件
uses, provides, configures
```

**类型推断规则：**
```yaml
- pattern: "^GB_\\d+"           → medical_standard
- pattern: "(心电图|CT|MRI)"    → medical_device
- pattern: "(Fast|Django|Vue)"  → framework
- pattern: "(规范|标准|指南)"   → standard
```

**brainstorm 参考**：D4 决策确认

---

### D4: 混合检索 — MVP 即引入

**决策**：BM25 + Vector + Graph 三路融合

```
Query → [Query Analysis] → ┬→ BM25
                           ├→ Vector Search
                           └→ Graph Traversal
                              ↓
                         [RRF Fusion]
                              ↓
                    [Confidence-weighted Ranking]
```

**RRF 公式：**
```
RRF_score(d) = Σ (1 / (k + rank_i(d))) × confidence(d)
k = 60
```

**新增依赖：**
```txt
sentence-transformers>=2.2.0
faiss-cpu>=1.7.4
```

**向量模型：** `paraphrase-multilingual-MiniLM-L12-v2`（~118MB）

**brainstorm 参考**：D2 决策确认

---

### D5: 遗忘曲线 — 可配置

**决策**：用户可配置半衰期、阈值等参数

```yaml
# config.yaml
memory:
  forgetting_curve:
    enabled: true
    half_life_days: 30          # 可调整
    min_confidence: 0.2
    archive_threshold: 0.1
  hooks:
    daily_cleanup: "03:00"
```

**遗忘曲线公式：**
```
记忆强度 = 1 / (1 + t/S)
t = 距上次访问时间
S = 稳定性因子
```

**自动化规则：**
| 规则 | 触发条件 | 动作 |
|------|----------|------|
| 衰减 | 每日 03:00 | 所有条目置信度 × decay_factor |
| 归档 | 置信度 < 0.1 | 移动到 archive/ |
| 提升层 | 访问 > 10次 且置信度 > 0.8 | tier2 → tier1 |
| 降层 | 30天未访问 | tier1 → tier2 |

**brainstorm 参考**：D3 决策确认

---

### D6: 数据存储 — 双模式

**决策**：Markdown 为主，SQLite 为索引

```
wiki/*.md        ← 主存储（人类可读、版本控制）
.state/graph.db  ← 图索引（高效查询）
.state/vectors/  ← 向量索引（faiss）
```

**同步策略：**
- 编译时：同时写入 Markdown + SQLite + Faiss
- 搜索时：优先读索引，fallback 读 Markdown
- 迁移时：从 Markdown 重建索引

**brainstorm 参考**：Q3 方案 C

---

## 验收标准

### P1: 核心特性

| 验收项 | 标准 |
|--------|------|
| 置信度评分 | 新条目自动计算置信度，frontmatter 包含 confidence 字段 |
| 向量搜索 | `search.py --mode vector` 返回语义相关结果 |
| 图谱类型化 | 条目 frontmatter 包含 entity_type、relations 字段 |
| 混合检索 | `search.py --mode hybrid` 返回 RRF 融合结果 |

### P2: 分层记忆

| 验收项 | 标准 |
|--------|------|
| 四层架构 | .state/memory/ 包含 working/episodic/semantic/procedural |
| 层迁移 | 条目根据置信度自动迁移 tier |
| 遗忘曲线 | 每日自动执行衰减，低置信度条目归档 |

### P3: 前端集成

| 验收项 | 标准 |
|--------|------|
| 置信度展示 | 条目详情显示置信度分数和来源类型 |
| 图谱增强 | GraphView 显示实体类型颜色和关系类型 |
| 混合搜索 | 搜索框支持切换 BM25/Vector/Hybrid 模式 |

---

## 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 向量模型下载慢 | 中 | 首次启动自动下载，缓存到 .state/ |
| SQLite 与 Markdown 不同步 | 高 | 编译时原子写入，定期校验 |
| 遗忘曲线误删重要知识 | 高 | 锁定机制 + 归档而非删除 |
| 依赖冲突 | 中 | 使用 requirements.txt 锁定版本 |
| 索引文件过大 | 低 | 定期清理、增量更新 |

---

## 时间线

| 阶段 | 内容 | 工作量 | 状态 |
|------|------|--------|------|
| Phase 1a | 置信度评分 | 2-3 天 | 待开始 |
| Phase 1b | 知识图谱类型化 | 3-4 天 | 待开始 |
| Phase 1c | 向量搜索 | 2-3 天 | 待开始 |
| Phase 2a | 分层记忆架构 | 3-4 天 | 待开始 |
| Phase 2b | 遗忘曲线治理 | 2-3 天 | 待开始 |
| Phase 3 | 前端集成 | 2-3 天 | 待开始 |

**总工作量：** 14-20 天

---

## 下一步

- [ ] 用户审批本提案
- [ ] 执行 `sdd-ff` 生成实施计划
