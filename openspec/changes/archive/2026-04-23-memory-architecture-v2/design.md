# Design: LLM Wiki V2 记忆架构增强

> 设计时间：2026-04-23
> 基于：[proposal.md](./proposal.md)

---

## 架构概览

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Frontend (Vue 3)                             │
├─────────────────────────────────────────────────────────────────────┤
│  TopBar    │  GraphView (D3)  │  Sidebar  │  StatusBar  │  Drawers  │
│            │  + Entity Types  │  + Conf   │  + Memory   │           │
└────────────┴──────────────────┴───────────┴─────────────┴───────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Backend (FastAPI)                            │
├─────────────────────────────────────────────────────────────────────┤
│  /api/search      │  /api/graph      │  /api/memory    │  /api/entry │
│  (Hybrid Search)  │  (KG Queries)    │  (Layer Mgmt)   │  (Conf)     │
└───────────────────┴──────────────────┴──────────────────┴────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Tools Layer                                  │
├─────────────────────────────────────────────────────────────────────┤
│  confidence.py  │  vector_search.py  │  graph_store.py              │
│  memory_manager.py  │  forgetting.py  │  compile_wiki.py (modified) │
└───────────────────┴───────────────────┴──────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Storage Layer                                │
├─────────────────────────────────────────────────────────────────────┤
│  wiki/*.md        │  .state/graph.db  │  .state/vectors/            │
│  (Markdown)       │  (SQLite KG)      │  (Faiss Index)              │
│                   │                   │                             │
│  .state/memory/   │  .state/contradictions.json                     │
│  (4 Layers)       │  (Conflict Log)   │                             │
└───────────────────┴───────────────────┴──────────────────────────────┘
```

---

## 模块设计

### 1. tools/confidence.py

**职责：** 置信度评分引擎

```python
class ConfidenceEngine:
    SOURCE_WEIGHTS = {
        "official": 0.95,
        "paper": 0.85,
        "blog": 0.70,
        "forum": 0.50,
        "unknown": 0.60,
    }

    def __init__(self, config: dict):
        self.half_life_hours = config.get("half_life_hours", 720)

    def infer_source_type(self, filepath: str, content: str) -> str:
        """推断来源类型"""
        ...

    def compute_base_score(self, source_type: str) -> float:
        """计算基线分数"""
        return self.SOURCE_WEIGHTS.get(source_type, 0.60)

    def apply_decay(self, entry: dict, hours_since_access: int) -> float:
        """应用时间衰减（委托给 forgetting.py 统一公式）"""
        # 公式：S(t) = 1 / (1 + t/T)，见 P2b R1
        from tools.forgetting import ForgettingEngine
        engine = ForgettingEngine({})
        decay = engine.compute_decay(hours_since_access, entry["confidence"]["access_count"])
        return entry["confidence"]["base_score"] * decay

    def boost_on_access(self, entry: dict) -> float:
        """访问时提升"""
        boost = min(0.2, entry["confidence"]["access_count"] * 0.02)
        return entry["confidence"]["base_score"] + boost
```

---

### 2. tools/vector_search.py

**职责：** 向量搜索与混合检索

```python
class VectorSearchEngine:
    def __init__(self, config: dict):
        self.model = SentenceTransformer(config.get("model"))
        self.index = self._load_or_create_index()

    def embed(self, text: str) -> np.ndarray:
        """生成向量嵌入"""
        return self.model.encode(text, normalize_embeddings=True)

    def search(self, query: str, top_k: int = 10) -> list:
        """向量搜索"""
        query_vec = self.embed(query)
        scores, ids = self.index.search(query_vec.reshape(1, -1), top_k)
        return self._map_to_entries(ids[0], scores[0])

    def hybrid_search(self, query: str, top_k: int = 10) -> list:
        """混合检索：BM25 + Vector + Graph"""
        from tools.search import search_wiki
        from tools.graph_store import GraphStore

        bm25_results = search_wiki(query, top_k=15)
        vector_results = self.search(query, top_k=15)
        graph_results = GraphStore().traverse_from_query(query, depth=2)

        return self.rrf_fusion([bm25_results, vector_results, graph_results])[:top_k]

    def rrf_fusion(self, results_list: list, weights: dict = None, k: int = 60) -> list:
        """Reciprocal Rank Fusion (加权版)"""
        if weights is None:
            weights = {"bm25": 0.4, "vector": 0.6, "graph": 0.3}
        weight_values = list(weights.values())
        scores = defaultdict(float)
        for results, w in zip(results_list, weight_values):
            for rank, doc in enumerate(results, 1):
                scores[doc["id"]] += w * (1 / (k + rank))
        return sorted(scores.items(), key=lambda x: -x[1])
```

---

### 3. tools/graph_store.py

**职责：** 知识图谱存储与查询

```python
class GraphStore:
    ENTITY_TYPES = ["concept", "technology", "pattern", "standard", ...]
    RELATION_TYPES = ["relates_to", "depends_on", "causes", ...]

    def __init__(self, db_path: str = ".state/graph.db"):
        self.conn = sqlite3.connect(db_path)
        self._ensure_schema()

    def _ensure_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS entities (
                id TEXT PRIMARY KEY,
                entity_type TEXT DEFAULT 'concept',
                confidence REAL DEFAULT 0.6,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS relations (
                source TEXT,
                target TEXT,
                relation_type TEXT,
                is_directed BOOLEAN,
                created_at TEXT,
                PRIMARY KEY (source, target, relation_type)
            );
            CREATE INDEX IF NOT EXISTS idx_source ON relations(source);
            CREATE INDEX IF NOT EXISTS idx_target ON relations(target);
        """)

    def infer_entity_type(self, name: str, content: str) -> str:
        """推断实体类型"""
        for pattern, entity_type in INFERENCE_RULES:
            if re.search(pattern, name) or re.search(pattern, content):
                return entity_type
        return "concept"

    def add_entity(self, name: str, entity_type: str, confidence: float):
        ...

    # 关系方向性定义
    DIRECTED_RELATIONS = {"depends_on", "extends", "implements", "causes",
                          "prevents", "part_of", "specializes", "diagnoses",
                          "treated_by", "compliant_with", "uses", "provides",
                          "configures"}
    UNDIRECTED_RELATIONS = {"relates_to", "contradicts", "conflicts_with"}

    def add_relation(self, source: str, target: str, relation_type: str):
        is_directed = relation_type in self.DIRECTED_RELATIONS
        if not is_directed:
            # 无向关系按排序存储，避免重复
            source, target = sorted([source, target])
        self.conn.execute(
            "INSERT OR REPLACE INTO relations VALUES (?, ?, ?, ?, ?)",
            (source, target, relation_type, is_directed, datetime.now().isoformat())
        )

    def traverse(self, start: str, depth: int = 2) -> list:
        """BFS 图遍历"""
        ...

    def get_neighbors(self, entity: str) -> list:
        """获取邻居节点"""
        ...
```

---

### 4. tools/memory_manager.py

**职责：** 分层记忆管理

```python
class MemoryManager:
    def __init__(self, state_dir: str = ".state"):
        self.memory_dir = Path(state_dir) / "memory"
        self._ensure_structure()

    def _ensure_structure(self):
        for layer in ["working", "episodic", "semantic", "procedural"]:
            (self.memory_dir / layer).mkdir(parents=True, exist_ok=True)
        for tier in ["core", "tier1", "tier2", "tier3"]:
            (self.memory_dir / "semantic" / tier).mkdir(exist_ok=True)

    def get_layer(self, entry_name: str) -> str:
        """获取条目所在层级"""
        ...

    def migrate(self, entry_name: str, from_layer: str, to_layer: str):
        """层迁移"""
        ...

    def check_migration_rules(self, entry: dict) -> Optional[str]:
        """检查是否需要迁移"""
        conf = entry["confidence"]["base_score"]
        access = entry["confidence"]["access_count"]

        if entry["confidence"].get("locked", False):
            return "core"
        if access > 10 and conf > 0.8:
            return "tier1"
        if 0.5 <= conf <= 0.8:
            return "tier2"
        if conf < 0.5:
            return "tier3"
        return None

    def compress_working_to_episodic(self):
        """会话结束：working → episodic"""
        ...

    def archive_episodic_to_semantic(self):
        """7天归档：episodic → semantic"""
        ...
```

---

### 5. tools/forgetting.py

**职责：** 遗忘曲线治理

```python
class ForgettingEngine:
    def __init__(self, config: dict):
        self.base_half_life = config.get("base_half_life_hours", 720)
        self.min_confidence = config.get("min_confidence", 0.2)
        self.archive_threshold = config.get("archive_threshold", 0.1)

    def compute_decay(self, hours_since_access: int, access_count: int) -> float:
        """计算衰减因子"""
        stability = self.base_half_life * (1 + math.log10(access_count + 1))
        return 1 / (1 + hours_since_access / stability)

    def apply_decay(self, entry: dict) -> float:
        """应用衰减"""
        if entry["confidence"].get("locked", False):
            return entry["confidence"]["base_score"]

        hours = self._hours_since_last_access(entry)
        decay = self.compute_decay(hours, entry["confidence"]["access_count"])
        return entry["confidence"]["base_score"] * decay

    def should_archive(self, entry: dict) -> bool:
        """判断是否应归档"""
        return entry["confidence"]["base_score"] < self.archive_threshold

    def detect_contradictions(self, entries: list) -> list:
        """检测矛盾条目对"""
        ...

    def run_daily_decay(self):
        """每日衰减任务"""
        ...
```

---

## 数据流

### 编译流程（增强后）

```
raw/*.md
    │
    ▼
┌─────────────────────────────────────┐
│ compile_wiki.py                      │
│  1. 读取原始文件                      │
│  2. LLM 提取知识                      │
│  3. 推断实体类型 (graph_store)        │
│  4. 计算置信度 (confidence)           │
│  5. 写入 wiki/*.md                    │
│  6. 更新图索引 (graph_store)          │
│  7. 更新向量索引 (vector_search)      │
└─────────────────────────────────────┘
    │
    ▼
wiki/*.md + .state/graph.db + .state/vectors/
```

### 搜索流程（混合检索）

```
Query
    │
    ▼
┌─────────────────────────────────────┐
│ Hybrid Search                        │
│  1. BM25 关键词搜索                   │
│  2. Vector 语义搜索                   │
│  3. Graph 关联遍历                    │
│  4. RRF 融合                         │
│  5. 置信度加权排序                    │
└─────────────────────────────────────┘
    │
    ▼
Ranked Results
```

### 遗忘治理流程

```
每日 03:00
    │
    ▼
┌─────────────────────────────────────┐
│ Forgetting Engine                    │
│  1. 遍历所有条目                      │
│  2. 跳过锁定条目                      │
│  3. 跳过冷静期条目                    │
│  4. 计算衰减因子                      │
│  5. 更新置信度                        │
│  6. 检查层迁移                        │
│  7. 归档低置信度条目                  │
└─────────────────────────────────────┘
    │
    ▼
Updated Confidence + Archived Entries
```

---

## 配置扩展

```yaml
# config.yaml 新增配置节

# 置信度评分
confidence:
  source_weights:
    official: 0.95
    paper: 0.85
    blog: 0.70
    forum: 0.50
    unknown: 0.60
  half_life_hours: 720
  access_boost: 0.02

# 向量搜索
search:
  vector:
    enabled: true
    model: "paraphrase-multilingual-MiniLM-L12-v2"
    dimension: 384
  hybrid:
    rrf_k: 60
    bm25_weight: 0.4
    vector_weight: 0.6

# 知识图谱
graph:
  entity_types: [...]  # 使用默认值
  relation_types: [...]  # 使用默认值
  inference_rules: [...]  # 使用默认值

# 分层记忆 + 遗忘曲线（统一 memory 配置节）
memory:
  layers:
    working:
      max_items: 100
      session_timeout_minutes: 30
    episodic:
      retention_days: 7
    semantic:
      tier1_threshold: 0.8
      tier2_threshold: 0.5
      migration_access_threshold: 10
      migration_days: 30
  forgetting_curve:
    enabled: true
    base_half_life_days: 30
    min_confidence: 0.2
    archive_threshold: 0.1
    cooldown_days: 7
    contradiction_sample_size: 100
  hooks:
    daily_decay: "03:00"
    weekly_archive: "Sunday 04:00"
    weekly_contradiction: "Sunday 06:00"
```

---

## 前端改动

### GraphView.vue 增强

```vue
<script setup lang="ts">
// 节点颜色映射
const ENTITY_COLORS = {
  concept: "#4A90D9",
  technology: "#50C878",
  medical_device: "#E91E63",
  framework: "#2196F3",
  // ...
}

// 边样式映射
const RELATION_STYLES = {
  relates_to: { strokeDasharray: "5,5", color: "#999" },
  causes: { strokeDasharray: "", color: "#E74C3C" },
  depends_on: { strokeDasharray: "", color: "#3498DB" },
  // ...
}
</script>
```

### Sidebar.vue 增强

```vue
<template>
  <!-- 置信度展示 -->
  <div class="confidence-badge">
    <span :class="confidenceClass">{{ confidenceScore.toFixed(2) }}</span>
    <span class="source-type">{{ sourceType }}</span>
  </div>
</template>
```

### SearchPage.vue 增强

```vue
<template>
  <!-- 搜索模式切换 -->
  <div class="search-modes">
    <button @click="mode = 'bm25'">关键词</button>
    <button @click="mode = 'vector'">语义</button>
    <button @click="mode = 'hybrid'">混合</button>
  </div>
</template>
```
