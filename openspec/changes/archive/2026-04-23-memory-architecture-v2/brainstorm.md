# Brainstorm: LLM Wiki V2 记忆架构增强

> 探索时间：2026-04-23
> 探索目标：基于 Karpathy LLM Wiki V2 引入仿生学记忆架构、置信度评分、知识图谱、混合检索、遗忘曲线

---

## 背景理解

### 当前系统状态

**已完成的核心功能：**
- `tools/compile_wiki.py` - 将 raw/ 编译为 wiki/ 条目
- `tools/search.py` - TF-IDF 关键词搜索（中文 bigram + 英文分词）
- `tools/ask.py` - LLM 问答 + 答案回流
- `tools/state.py` - 状态管理（断点续做、文件哈希）
- Vue 3 前端（TopBar + GraphView + Sidebar + StatusBar + Drawers）

**当前架构的局限：**
```
1. 平铺式存储 — wiki/*.md 文件平铺，缺乏层级结构
2. 无置信度 — 所有知识等权重，无法区分可靠性
3. 纯关键词搜索 — TF-IDF 无法理解语义相似性
4. 无遗忘机制 — 知识只增不减，噪音累积
5. 静态条目 — 缺乏访问统计、时效性追踪
```

### 参考文章核心观点

> "LLM Wiki 的本质并非'AI 写文档'，而是'文档在养育 AI'"

**v2 核心理念转变：** 从「记住所有」到「记住重要的」

**仿生学记忆分层：**
| 层级 | 功能 | 类比 |
|------|------|------|
| 工作记忆 | 即时观察、当前上下文 | 短期缓冲区 |
| 情景记忆 | 压缩的会话摘要 | 最近使用 |
| 语义记忆 | 跨会话事实知识 | 长期存储 |
| 程序记忆 | 工作流、模式 | 最佳实践 |

**置信度因子：**
- 来源可靠性（官方文档 > 博客 > 论坛）
- 证据数量（引用数、验证次数）
- 时效性（新鲜度衰减）

---

## 探索问题

### Q1: 置信度评分（Confidence Scoring）

**问题本质：** 如何让系统知道哪些知识更可信？

**方案探索：**

#### 方案 A：静态评分（编译时确定）

```yaml
# frontmatter 扩展
---
related_concepts: [概念A, 概念B]
sources: [原始文件名]
last_updated: 2026-04-23
confidence:
  base_score: 0.8           # 来源基础分
  source_type: official     # 来源类型
  verified_count: 0         # 被验证次数
  access_count: 0           # 被访问次数
  decay_factor: 1.0         # 衰减因子
---
```

**来源类型权重：**
| 类型 | 基础分 | 示例 |
|------|--------|------|
| official | 0.95 | 官方文档、RFC、标准规范 |
| paper | 0.85 | 学术论文、技术报告 |
| blog | 0.70 | 技术博客、教程 |
| forum | 0.50 | 论坛讨论、问答 |
| unknown | 0.60 | 默认值 |

**优点：** 简单直观，易于实现和调试
**缺点：** 无法动态调整，缺少使用反馈

---

#### 方案 B：动态评分（运行时演化）

```python
# 置信度动态计算
def compute_confidence(entry, hours_since_update):
    base = entry.confidence.base_score
    source_boost = SOURCE_WEIGHTS.get(entry.confidence.source_type, 0.6)
    usage_boost = min(0.2, entry.confidence.access_count * 0.02)
    decay = math.exp(-hours_since_update / 720)  # 30天半衰期

    return min(1.0, base * source_boost * decay + usage_boost)
```

**演化因子：**
- 访问即验证：每次被阅读/引用 +0.02
- 时间衰减：30天未更新衰减 37%
- 答案回流置信：LLM 生成的答案初始分较低

**优点：** 自适应，反映真实使用
**缺点：** 需要访问统计，复杂度更高

---

#### 方案 C：混合评分（静态基线 + 动态调整）

```
final_confidence = static_base * source_weight * time_factor
                 + dynamic_verified_boost
                 - contradiction_penalty
```

**冷静期机制：**
- 新条目高置信度需验证后才能稳定
- 矛盾发现时自动降权

**倾向：方案 C（混合评分）**

---

### Q2: 仿生学分层记忆架构

**问题本质：** 如何让知识按「使用频率和重要性」分层存储？

**当前问题：** 所有 wiki 条目平铺在 `wiki/` 目录，无优先级区分

**分层设计方案：**

```
.state/memory/
├── working/           # 工作记忆（当前会话）
│   └── session_*.json # 最近问答、临时笔记
├── episodic/          # 情景记忆（最近7天）
│   └── daily_*.json   # 每日摘要、热点条目
├── semantic/          # 语义记忆（长期知识）
│   └── core/          # 高置信度核心知识
│   └── tier1/         # 一级知识（置信度 > 0.8）
│   └── tier2/         # 二级知识（置信度 0.5-0.8）
│   └── tier3/         # 三级知识（置信度 < 0.5）
└── procedural/        # 程序记忆（模式、模板）
    └── patterns/      # 复用模式
    └── workflows/     # 工作流模板
```

**层级特性：**

| 层级 | 存储周期 | 清理策略 | 访问优先级 |
|------|----------|----------|------------|
| working | 当前会话 | 会话结束压缩 | 最高 |
| episodic | ~7 天 | 滚动归档 | 高 |
| semantic | 永久 | 遗忘曲线衰减 | 中 |
| procedural | 永久 | 手动管理 | 低 |

**搜索优先级：**
```
1. working/ → 最相关当前上下文
2. episodic/ → 最近活跃知识
3. semantic/core/ → 高置信核心知识
4. semantic/tier1-3/ → 按置信度降序
5. procedural/ → 模式匹配
```

**疑问：这是否过度设计？**

**简化版本：**
```
wiki/
├── core/      # 手动标记的核心条目
├── *.md       # 普通条目
└── answers/   # 答案回流（初始低置信度）
```

**需要用户确认：**
- 是否需要完整的四层架构？还是简化版足够？

---

### Q3: 知识图谱取代平铺页面

**问题本质：** 如何实现带类型的实体与关系？

**当前状态：**
- `[[双向链接]]` 已实现，但无类型
- GraphView 显示节点，但关系不明确

**知识图谱设计：**

#### 实体类型（EntityType）

```yaml
entity_types:
  concept:        # 概念
    color: "#4A90D9"
    icon: "💡"
  technology:     # 技术/框架
    color: "#50C878"
    icon: "⚙️"
  person:         # 人物
    color: "#FFB347"
    icon: "👤"
  project:        # 项目
    color: "#9B59B6"
    icon: "📁"
  pattern:        # 模式/最佳实践
    color: "#E74C3C"
    icon: "🔄"
  question:       # 问题/疑问
    color: "#F39C12"
    icon: "❓"
```

#### 关系类型（RelationType）

```yaml
relation_types:
  relates_to:      # 相关（默认）
    style: "dashed"
    directed: false
  causes:         # 导致
    style: "solid"
    color: "#E74C3C"
    directed: true
  conflicts_with:  # 冲突
    style: "dashed"
    color: "#C0392B"
    directed: false
  depends_on:     # 依赖
    style: "solid"
    color: "#3498DB"
    directed: true
  extends:        # 扩展/继承
    style: "solid"
    color: "#9B59B6"
    directed: true
  contradicts:    # 矛盾
    style: "dashed"
    color: "#E74C3C"
    directed: true
  implements:     # 实现
    style: "solid"
    color: "#27AE60"
    directed: true
```

#### 扩展后的 Wiki 条目格式

```markdown
---
related_concepts: [知识外脑, 答案回流]
sources: [Karpathy_LLM_Wiki_V2_方法论.md]
last_updated: 2026-04-23
# 新增字段
entity_type: concept
confidence: 0.85
relations:
  - target: 知识外脑
    type: implements
  - target: LLM研究员
    type: causes
  - target: 扁平化工具层
    type: depends_on
---

## 定义
...

## 关联概念
- [[知识外脑]] — implements → 实现
- [[LLM研究员]] — causes → 催生
- [[扁平化工具层]] — depends_on → 依赖
```

#### 数据存储方案

**选项 A：纯 Markdown Frontmatter**
- ✅ 无需新依赖，兼容现有系统
- ⚠️ 解析复杂，查询效率低

**选项 B：SQLite 图数据库**
- ✅ 高效图遍历，支持复杂查询
- ⚠️ 需要引入 SQLite，增加依赖

**选项 C：双模式（Markdown + SQLite 缓存）**
- ✅ Markdown 为主，SQLite 为索引
- ✅ 向后兼容，查询高效
- ⚠️ 需要同步机制

**倾向：选项 C（双模式）**

---

### Q4: 混合检索（Hybrid Search）

**问题本质：** 如何结合关键词、语义、图遍历三种搜索？

**当前状态：** 仅 TF-IDF 关键词搜索

**混合检索架构：**

```
┌─────────────────────────────────────────────────────────────┐
│                      Hybrid Search Engine                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│   Query                                                       │
│     │                                                         │
│     ▼                                                         │
│   ┌─────────────────┐                                         │
│   │ Query Analysis  │ — LLM 分析意图，提取关键词             │
│   └────────┬────────┘                                         │
│            │                                                   │
│     ┌──────┴──────┬──────────────┐                            │
│     ▼             ▼              ▼                            │
│   ┌─────┐    ┌─────────┐    ┌─────────┐                       │
│   │BM25 │    │ Vector  │    │  Graph  │                       │
│   │     │    │ Search  │    │Traversal│                       │
│   └──┬──┘    └────┬────┘    └────┬────┘                       │
│      │            │              │                             │
│      └──────┬─────┴──────────────┘                            │
│             ▼                                                  │
│   ┌─────────────────────┐                                     │
│   │ Reciprocal Rank      │                                     │
│   │ Fusion (RRF)         │                                     │
│   │ k=60                │                                     │
│   └──────────┬──────────┘                                     │
│              ▼                                                 │
│   ┌─────────────────────┐                                     │
│   │ Confidence-weighted │                                     │
│   │ Final Ranking       │                                     │
│   └─────────────────────┘                                     │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

**Reciprocal Rank Fusion 公式：**
```
RRF_score(d) = Σ (1 / (k + rank_i(d)))
             × confidence(d)

其中 k = 60（调优参数）
     rank_i(d) = 文档 d 在第 i 个检索器中的排名
     confidence(d) = 条目置信度
```

**实现方案：**

#### 方案 A：最小实现（现有 TF-IDF + LLM 语义搜索）

```python
def hybrid_search(query, top_k=10):
    # 1. BM25/TF-IDF 关键词搜索
    bm25_results = search_wiki(query, top_k=15)

    # 2. LLM 语义扩展（用 LLM 提取同义词、相关词）
    expanded_query = llm_expand_query(query)
    semantic_results = search_wiki(expanded_query, top_k=15)

    # 3. 简单 RRF 融合
    return rrf_fusion([bm25_results, semantic_results], k=60)[:top_k]
```

**优点：** 最小改动，立即可用
**缺点：** 无真正向量搜索

---

#### 方案 B：引入向量搜索

```python
# 向量嵌入使用 sentence-transformers
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

def embedding_search(query, top_k=15):
    query_vec = model.encode(query)
    # cosine similarity 计算
    return vector_index.search(query_vec, top_k)
```

**依赖增加：**
- `sentence-transformers`
- `faiss` 或 `tikv`（向量索引）

**优点：** 真正语义搜索，效果好
**缺点：** 依赖重，模型文件大（~100MB）

---

#### 方案 C：混合架构（可配置后端）

```python
# 配置化检索器
class HybridSearch:
    def __init__(self, config):
        self.retrievers = []
        if config.get('bm25', True):
            self.retrievers.append(BM25Retriever())
        if config.get('vector', False):
            self.retrievers.append(VectorRetriever())
        if config.get('graph', False):
            self.retrievers.append(GraphRetriever())

    def search(self, query, top_k=10):
        results = [r.search(query) for r in self.retrievers]
        return self.rrf_fusion(results)[:top_k]
```

**MVP 推荐配置：**
```yaml
search:
  bm25: true      # 默认启用
  vector: false   # Phase 2
  graph: false    # Phase 2
```

**倾向：方案 A（最小实现）→ 方案 C（渐进增强）**

---

### Q5: 遗忘曲线与自动化治理

**问题本质：** 如何让知识「用进废退」，自动清理噪音？

**遗忘曲线原理：**

```
记忆强度 = 1 / (1 + t/S)

其中 t = 距上次访问时间
     S = 稳定性因子（基于访问次数）
```

**自动化治理 Hook 设计：**

```yaml
# config.yaml
memory:
  # 遗忘曲线参数
  forgetting_curve:
    half_life_days: 30        # 30天未访问衰减至50%
    min_confidence: 0.2        # 低于此值标记清理
    archive_threshold: 0.1     # 低于此值归档

  # 自动化 Hook
  hooks:
    on_compile_end:
      - update_confidence_scores
      - detect_contradictions
      - trigger_memory_tier_migration

    on_search:
      - increment_access_count
      - refresh_confidence

    daily:
      - apply_forgetting_curve
      - archive_low_confidence
      - merge_duplicates
      - cleanup_stale_answers
```

**具体规则：**

| 规则 | 触发条件 | 动作 |
|------|----------|------|
| 衰减 | 每日 00:00 | 所有条目置信度 × decay_factor |
| 归档 | 置信度 < 0.1 | 移动到 `wiki/archive/` |
| 提升层 | 访问 > 10次 且置信度 > 0.8 | 从 tier2 → tier1 |
| 降层 | 30天未访问 | tier1 → tier2 |
| 矛盾检测 | 新条目与已有内容冲突 | 创建 contradiction 关系，降低置信度 |

**疑问：是否需要「手动干预」？**

- 用户是否可以「锁定」重要条目防止遗忘？
- 是否需要「忘记此条目」的手动操作？

---

## 方案对比总结

| 特性 | 复杂度 | 价值 | MVP 建议 |
|------|--------|------|----------|
| 置信度评分 | 低 | 高 | ✅ Phase 1 |
| 分层记忆架构 | 中 | 中 | ⚠️ 简化版 |
| 知识图谱类型化 | 中 | 高 | ✅ Phase 1 |
| 混合检索 | 高 | 高 | ⚠️ 分阶段 |
| 遗忘曲线治理 | 中 | 中 | ⚠️ 可选 |

---

## 待确认问题

### Q1: 分层记忆架构是否过度设计？

**完整版本：** 四层架构（Working/Episodic/Semantic/Procedural）
**简化版本：** 核心/普通/答案 三层

**你的选择：**
- A. 完整架构 — 更精细管理，但复杂
- B. 简化架构 — 核心足够，易维护
- C. 暂不实现分层 — 先观察其他特性效果

### Q2: 向量搜索何时引入？

**选项：**
- A. MVP 即引入（依赖增加约 100MB）
- B. Phase 2 引入（先验证其他特性价值）
- C. 作为可选插件（用户自行配置）

### Q3: 遗忘曲线是否需要用户可配？

**选项：**
- A. 全自动 — 用户无需关心
- B. 可配置 — 用户可调整半衰期、阈值
- C. 手动优先 — 用户标记锁定/删除，自动仅建议

### Q4: 知识图谱的实体/关系类型是否需要扩展？

**当前类型：** concept, technology, person, project, pattern, question
**关系类型：** relates_to, causes, conflicts_with, depends_on, extends, contradicts, implements

**问题：**
- 这组类型是否覆盖你的知识域？
- 是否需要业务特定类型？（如医疗领域的 diagnosis, symptom, treatment）

---

## 决策确认（2026-04-23）

### D1: 分层记忆架构 → **完整四层**

```
.state/memory/
├── working/           # 工作记忆（当前会话）
├── episodic/          # 情景记忆（最近7天）
├── semantic/          # 语义记忆（长期知识）
│   ├── core/          # 高置信度核心知识
│   ├── tier1/         # 一级知识（置信度 > 0.8）
│   ├── tier2/         # 二级知识（置信度 0.5-0.8）
│   └── tier3/         # 三级知识（置信度 < 0.5）
└── procedural/        # 程序记忆（模式、模板）
```

**依据：** 用户选择完整架构，接受复杂度换取精细管理

---

### D2: 向量搜索 → **MVP 即引入**

**新增依赖：**
```txt
sentence-transformers>=2.2.0
faiss-cpu>=1.7.4  # 或 faiss-gpu
```

**向量模型选择：**
- `paraphrase-multilingual-MiniLM-L12-v2` — 多语言，~118MB
- 或 `text-embedding-3-small` via API — 无本地模型

**依据：** 用户选择 MVP 即引入，接受依赖增加

---

### D3: 遗忘曲线 → **可配置**

```yaml
# config.yaml 新增配置
memory:
  forgetting_curve:
    enabled: true
    half_life_days: 30          # 可调整
    min_confidence: 0.2
    archive_threshold: 0.1
  hooks:
    daily_cleanup: "03:00"      # 可调整执行时间
```

**依据：** 用户选择可配置，平衡自动化与用户控制

---

### D4: 知识图谱类型 → **业务特定 + 可扩展**

**知识域分析：**
| 领域 | 条目示例 |
|------|----------|
| 医疗 | 心电图, 心电图机, GB_9706.225-2021, 诊断术语 |
| 软件工程 | FastApp, FastapiAdmin, 开发规范, Git提交规范 |
| 合同管理 | 合同分类管理, 合同系统技术架构, OnlyOffice配置 |
| 方法论 | Karpathy_LLM_Wiki_V2, 知识外脑, 答案回流 |

**扩展后的实体类型：**

```yaml
entity_types:
  # 通用类型
  concept:
    color: "#4A90D9"
    icon: "💡"
    description: "抽象概念、理论"
  technology:
    color: "#50C878"
    icon: "⚙️"
    description: "技术、框架、工具"
  pattern:
    color: "#E74C3C"
    icon: "🔄"
    description: "模式、最佳实践"
  standard:
    color: "#9B59B6"
    icon: "📋"
    description: "标准、规范、RFC"

  # 医疗领域
  medical_device:
    color: "#E91E63"
    icon: "🏥"
    description: "医疗器械、设备"
  medical_standard:
    color: "#C2185B"
    icon: "📄"
    description: "医疗标准、国标"
  diagnosis_term:
    color: "#F48FB1"
    icon: "🩺"
    description: "诊断术语、医学概念"

  # 软件工程
  framework:
    color: "#2196F3"
    icon: "🔧"
    description: "开发框架"
  api:
    color: "#03A9F4"
    icon: "🔌"
    description: "API、接口"
  workflow:
    color: "#00BCD4"
    icon: "📊"
    description: "工作流、流程"

  # 合同管理
  contract_type:
    color: "#FF9800"
    icon: "📝"
    description: "合同类型"
  system:
    color: "#FFC107"
    icon: "🖥️"
    description: "系统、平台"

  # 元类型
  methodology:
    color: "#673AB7"
    icon: "📚"
    description: "方法论、思想"
  question:
    color: "#F39C12"
    icon: "❓"
    description: "问题、疑问"
```

**扩展后的关系类型：**

```yaml
relation_types:
  # 通用关系
  relates_to: { style: dashed, directed: false }
  depends_on: { style: solid, color: "#3498DB", directed: true }
  extends: { style: solid, color: "#9B59B6", directed: true }
  implements: { style: solid, color: "#27AE60", directed: true }
  contradicts: { style: dashed, color: "#E74C3C", directed: true }

  # 因果关系
  causes: { style: solid, color: "#E74C3C", directed: true }
  prevents: { style: dashed, color: "#27AE60", directed: true }

  # 层级关系
  part_of: { style: solid, color: "#95A5A6", directed: true }
  has_part: { style: solid, color: "#95A5A6", directed: true }
  specializes: { style: solid, color: "#9B59B6", directed: true }

  # 医疗领域
  diagnoses: { style: solid, color: "#E91E63", directed: true }
  treated_by: { style: solid, color: "#C2185B", directed: true }
  compliant_with: { style: solid, color: "#673AB7", directed: true }

  # 软件工程
  uses: { style: solid, color: "#2196F3", directed: true }
  provides: { style: solid, color: "#03A9F4", directed: true }
  configures: { style: solid, color: "#00BCD4", directed: true }
```

**类型推断规则（供 LLM 编译时使用）：**

```yaml
inference_rules:
  - pattern: "^GB_\\d+"           → medical_standard
  - pattern: "^YY_\\d+"           → medical_standard
  - pattern: "(心电图|CT|MRI|X光)" → medical_device
  - pattern: "(诊断|症状|体征)"    → diagnosis_term
  - pattern: "(Fast|Django|Vue)"  → framework
  - pattern: "(规范|标准|指南)"    → standard
  - pattern: "(合同|协议)"         → contract_type
  - pattern: "(系统|平台)"         → system
  - pattern: "(方法论|思想|理念)"  → methodology
```

**依据：** 用户需要业务特定类型，覆盖医疗、软件工程、合同管理领域

---

## 实施优先级（最终版）

| Phase | 特性 | 依赖 | 工作量 |
|-------|------|------|--------|
| **P1** | 置信度评分 | 无 | 2-3 天 |
| **P1** | 知识图谱类型化 | 无 | 3-4 天 |
| **P1** | 向量搜索 | sentence-transformers, faiss | 2-3 天 |
| **P2** | 分层记忆架构 | 置信度评分 | 3-4 天 |
| **P2** | 遗忘曲线治理 | 置信度评分 + 访问统计 | 2-3 天 |

**总工作量估算：** 12-17 天

---

## 下一步

- [x] 用户确认待决策问题（已确认）
- [x] 根据反馈调整方案优先级（已调整）
- [ ] 执行 `sdd-propose` 固化变更提案
