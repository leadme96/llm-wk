# Tasks: LLM Wiki V2 记忆架构增强

> 生成时间：2026-04-23
> 基于：[proposal.md](./proposal.md) + [design.md](./design.md)

---

## Phase 1: 核心特性（P1）

### P1a: 置信度评分

- [x] **T1a-1**: 创建 `tools/confidence.py`
  - 实现 `ConfidenceEngine` 类
  - 实现 `infer_source_type()` 推断逻辑
  - 实现 `compute_base_score()` 基线计算
  - 实现 `apply_decay()` 时间衰减
  - 实现 `boost_on_access()` 访问提升

- [x] **T1a-2**: 扩展 frontmatter 模板
  - 修改 `templates/compile.txt` 添加 confidence 字段
  - 修改 `tools/parser.py` 解析 confidence 字段

- [x] **T1a-3**: 修改编译流程
  - 修改 `tools/compile_wiki.py` 调用置信度引擎
  - 编译时自动计算并写入 confidence

- [x] **T1a-4**: 添加 API 端点
  - 创建 `backend/app/api/confidence.py`
  - `GET /api/entry/{name}/confidence`
  - `POST /api/entry/{name}/verify`

- [x] **T1a-5**: CLI 工具支持
  - 添加 `python tools/confidence.py --update-all`
  - 添加 `python tools/confidence.py --stats`

---

### P1b: 知识图谱类型化

- [x] **T1b-1**: 创建 `tools/graph_store.py`
  - 实现 `GraphStore` 类
  - 实现 SQLite schema (entities, relations)
  - 实现 `add_entity()`, `add_relation()`
  - 实现 `traverse()`, `get_neighbors()`

- [x] **T1b-2**: 定义类型常量
  - 15 种 `ENTITY_TYPES`
  - 15 种 `RELATION_TYPES`
  - `INFERENCE_RULES` 推断规则

- [x] **T1b-3**: 扩展 frontmatter
  - 添加 `entity_type` 字段
  - 添加 `relations` 数组字段
  - 修改编译模板

- [x] **T1b-4**: 修改编译流程
  - 编译时推断 entity_type
  - 解析 relations 并写入图索引
  - 同步更新 SQLite

- [x] **T1b-5**: 添加 API 端点
  - 创建 `backend/app/api/graph.py`
  - `GET /api/graph/entity/{name}`
  - `GET /api/graph/relations/{name}`
  - `GET /api/graph/traverse`
  - `POST /api/graph/rebuild`

- [x] **T1b-6**: 前端 GraphView 增强
  - 节点颜色按 entity_type 区分
  - 边样式按 relation_type 区分
  - 悬停显示类型信息

---

### P1c: 向量搜索

- [x] **T1c-1**: 添加依赖
  - 更新 `requirements.txt`:
    - `sentence-transformers>=2.2.0`
    - `faiss-cpu>=1.7.4`

- [x] **T1c-2**: 创建 `tools/vector_search.py`
  - 实现 `VectorSearchEngine` 类
  - 实现 `embed()` 向量嵌入
  - 实现 `build_index()` 构建索引
  - 实现 `search()` 向量搜索
  - 实现 `hybrid_search()` 混合检索
  - 实现 `rrf_fusion()` RRF 融合

- [x] **T1c-3**: 索引存储结构
  - 创建 `.state/vectors/` 目录
  - 实现 Faiss 索引持久化
  - 实现条目 ID 映射

- [x] **T1c-4**: 修改编译流程
  - 编译后自动更新向量索引

- [x] **T1c-5**: 添加 API 端点
  - 修改 `backend/app/api/query.py`
  - `GET /api/search?q=xxx&mode=vector`
  - `GET /api/search?q=xxx&mode=hybrid`
  - `POST /api/search/index/rebuild`

- [x] **T1c-6**: 前端搜索增强
  - SearchPage 添加模式切换 (BM25/Vector/Hybrid)
  - 显示搜索模式标签

- [x] **T1c-7**: 配置扩展
  - 添加 `search.vector` 配置节
  - 添加 `search.hybrid` 配置节

---

## Phase 2: 分层与治理（P2）

### P2a: 分层记忆架构

- [x] **T2a-1**: 创建目录结构
  - `.state/memory/working/`
  - `.state/memory/episodic/`
  - `.state/memory/semantic/{core,tier1,tier2,tier3}/`
  - `.state/memory/procedural/{patterns,workflows}/`

- [x] **T2a-2**: 创建 `tools/memory_manager.py`
  - 实现 `MemoryManager` 类
  - 实现 `get_layer()` 获取层级
  - 实现 `migrate()` 层迁移
  - 实现 `check_migration_rules()` 迁移规则
  - 实现 `compress_working_to_episodic()`
  - 实现 `archive_episodic_to_semantic()`

- [x] **T2a-3**: 工作记忆管理
  - 会话开始创建 working 记录
  - 访问条目记录到 working
  - 会话结束压缩到 episodic

- [x] **T2a-4**: 情景记忆管理
  - 每日创建 daily 记录
  - 7 天滚动归档到 semantic

- [x] **T2a-5**: 层迁移自动化
  - 定时检查迁移规则
  - 自动执行迁移

- [x] **T2a-6**: 添加 API 端点
  - 创建 `backend/app/api/memory.py`
  - `POST /api/memory/migrate`
  - `POST /api/memory/lock/{name}`
  - `POST /api/memory/unlock/{name}`
  - `GET /api/memory/stats`

- [x] **T2a-7**: 搜索优先级
  - 修改搜索逻辑按层级排序
  - working > episodic > core > tier1 > tier2 > tier3

---

### P2b: 遗忘曲线治理

- [x] **T2b-1**: 创建 `tools/forgetting.py`
  - 实现 `ForgettingEngine` 类
  - 实现 `compute_decay()` 衰减计算
  - 实现 `apply_decay()` 应用衰减
  - 实现 `should_archive()` 归档判断
  - 实现 `detect_contradictions()` 矛盾检测
  - 实现 `run_daily_decay()` 每日任务

- [x] **T2b-2**: 锁定机制
  - frontmatter 添加 `confidence.locked` 字段
  - 锁定条目跳过衰减

- [x] **T2b-3**: 冷静期机制
  - 新条目 < 7 天不参与衰减
  - 配置 `cooldown_days`

- [x] **T2b-4**: 矛盾检测
  - 创建 `.state/contradictions.json`
  - 检测到矛盾创建 `contradicts` 关系
  - 双方置信度各降 0.1

- [x] **T2b-5**: 定时任务
  - 每日 03:00 执行衰减
  - 每周日 04:00 执行归档

- [x] **T2b-6**: 添加 API 端点
  - 修改 `backend/app/api/memory.py`
  - `POST /api/memory/decay`
  - `POST /api/memory/archive`
  - `GET /api/memory/candidates`

- [x] **T2b-7**: CLI 工具
  - `python tools/forgetting.py --decay`
  - `python tools/forgetting.py --archive`
  - `python tools/forgetting.py --detect-conflict`
  - `python tools/forgetting.py --dry-run`

- [x] **T2b-8**: 配置扩展
  - 添加 `forgetting` 配置节

---

## Phase 3: 前端集成（P3）

- [x] **T3-1**: Sidebar 置信度展示
  - 显示置信度分数
  - 显示来源类型
  - 置信度颜色编码

- [x] **T3-2**: GraphView 类型可视化
  - 节点颜色按 entity_type
  - 边样式按 relation_type
  - 图例显示

- [x] **T3-3**: StatusBar 内存统计
  - 显示各层条目数
  - 显示总置信度均值

- [x] **T3-4**: SettingsDrawer 配置
  - 添加记忆配置面板
  - 添加遗忘曲线配置面板

---

## 验证清单

### 单元测试

- [x] `confidence.py` 测试
  - 来源类型推断准确率
  - 衰减公式正确性
  - 访问提升逻辑

- [x] `vector_search.py` 测试
  - 向量嵌入正确性
  - RRF 融合正确性
  - 混合搜索返回结果

- [x] `graph_store.py` 测试
  - 实体类型推断准确率
  - 图遍历正确性
  - 索引同步正确性

- [x] `memory_manager.py` 测试
  - 层迁移规则正确性
  - 搜索优先级正确性

- [x] `forgetting.py` 测试
  - 遗忘曲线公式正确性
  - 锁定跳过逻辑
  - 冷静期跳过逻辑

### 集成测试

- [x] 编译流程端到端
  - raw → wiki + graph.db + vectors/

- [x] 搜索流程端到端
  - Query → Hybrid Search → Ranked Results

- [x] 遗忘治理端到端
  - 每日衰减 → 层迁移 → 归档

---

## 依赖关系

```
T1a-1 ─→ T1a-2 ─→ T1a-3 ─→ T1a-4 ─→ T1a-5
   │
   └────→ T1b-1 ─→ T1b-2 ─→ T1b-3 ─→ T1b-4 ─→ T1b-5 ─→ T1b-6
   │
   └────→ T1c-1 ─→ T1c-2 ─→ T1c-3 ─→ T1c-4 ─→ T1c-5 ─→ T1c-6 ─→ T1c-7

T1a-* ─→ T2a-1 ─→ T2a-2 ─→ T2a-3 ─→ T2a-4 ─→ T2a-5 ─→ T2a-6 ─→ T2a-7
   │
   └────→ T2b-1 ─→ T2b-2 ─→ T2b-3 ─→ T2b-4 ─→ T2b-5 ─→ T2b-6 ─→ T2b-7 ─→ T2b-8

T1b-6 ─→ T3-2
T1a-4 ─→ T3-1
T2a-6 ─→ T3-3
T2b-8 ─→ T3-4
```
