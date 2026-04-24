# Code Review: LLM Wiki V2 记忆架构增强

> 审查时间：2026-04-24
> 审查范围：P1a, P1b, P1c, P2a, P2b, P3
> 审查后端：Superpowers (两阶段审查)
> 关联 commits: a5ad0d8, 303bb26, f0ecdd2, a696bbc, 9ea668c, 9ab582b

---

## Phase 1: Spec 合规审查

### P1a: 置信度评分

| AC 编号 | 标准 | 状态 | 说明 |
|---------|------|------|------|
| AC-CONF-001 | 新编译条目自动包含 confidence 字段 | ⚠️ PARTIAL | `create_confidence_field()` 正确创建字段，但 `compile_wiki.py` 未集成自动计算 |
| AC-CONF-002 | 来源类型推断准确率 > 80% | ⚠️ PARTIAL | 推断规则已实现，但无 100 条测试集验证 |
| AC-CONF-003 | 时间衰减公式正确实现 | ✅ PASS | `forgetting.py:compute_decay()` 正确实现 S(t) = 1/(1+t/T)，测试验证通过 |
| AC-CONF-004 | API 端点返回正确数据 | ⚠️ PARTIAL | GET `/confidence` ✅, POST `/verify` ✅, **缺少** POST `/decay` |
| AC-CONF-005 | CLI 工具可独立运行 | ⚠️ PARTIAL | `--update-all` ✅, `--stats` ✅, **缺少** `--decay` |

**缺失项**：
- `POST /api/entry/{name}/decay` 端点未实现
- `compile_wiki.py` 编译流程未集成置信度自动计算

---

### P1b: 知识图谱类型化

| AC 编号 | 标准 | 状态 | 说明 |
|---------|------|------|------|
| AC-KG-001 | frontmatter 包含 entity_type | ⚠️ PARTIAL | 类型推断逻辑存在，但编译流程未集成自动写入 |
| AC-KG-002 | 类型推断准确率 > 85% | ⚠️ PARTIAL | 规则已实现，无 50 条测试集验证 |
| AC-KG-003 | SQLite 正确存储实体和关系 | ✅ PASS | `GraphStore` schema 正确，`is_directed` 字段存在 |
| AC-KG-004 | 无向关系避免重复存储 | ✅ PASS | `add_relation()` 对无向关系做 `sorted([source, target])` |
| AC-KG-005 | 图遍历 API 返回正确路径 | ✅ PASS | `traverse()` 支持 BFS/DFS，深度限制 1-5 |
| AC-KG-006 | GraphView 显示类型颜色和边样式 | ✅ PASS | `useGraph.ts` 有 14 种实体颜色，有向边带箭头 |

**说明**：Spec 说 15 种实体类型，实际定义 14 种（proposal 文档计数偏差，非实现问题）

---

### P1c: 向量搜索

| AC 编号 | 标准 | 状态 | 说明 |
|---------|------|------|------|
| AC-VEC-001 | 向量索引正确构建 | ✅ PASS | `build_index()` 创建 Faiss IndexFlatIP，保存 metadata |
| AC-VEC-002 | 向量搜索返回语义相关结果 | ⏸️ SKIP | 需下载模型后验证 |
| AC-VEC-003 | RRF 融合正确合并结果 | ✅ PASS | `rrf_fusion()` 实现加权 RRF |
| AC-VEC-004 | 混合搜索返回置信度加权结果 | ❌ FAIL | RRF 未乘以 confidence，缺少最终加权 |
| AC-VEC-005 | 首次运行自动下载模型 | ✅ PASS | 懒加载模型，`cache_folder` 配置正确 |

**关键问题**：
- `AC-VEC-004`：Spec 要求 `最终分数 = RRF_score × confidence`，实现未做此加权

---

### P2a: 分层记忆架构

| AC 编号 | 标准 | 状态 | 说明 |
|---------|------|------|------|
| AC-MEM-001 | 四层目录正确创建 | ✅ PASS | `_ensure_structure()` 创建所有层级目录 |
| AC-MEM-002 | 会话结束压缩 working → episodic | ⚠️ PARTIAL | `close_session()` 正确实现，但无自动超时检测 |
| AC-MEM-003 | 7 天自动归档 episodic → semantic | ⚠️ PARTIAL | `archive_episodic_to_semantic()` 正确实现，无定时任务 |
| AC-MEM-004 | 层迁移规则正确执行 | ⚠️ PARTIAL | 缺少 "30天未访问且 confidence > 0.5 → tier1→tier2" |
| AC-MEM-005 | 搜索按层级优先级排序 | ❌ FAIL | 搜索逻辑未实现层级优先级 |
| AC-MEM-006 | core 层条目永不衰减 | ✅ PASS | `should_decay()` 检查 locked 标志 |

**关键问题**：
- `AC-MEM-005`：搜索结果未按 working > episodic > core > tier1 > tier2 > tier3 排序

---

### P2b: 遗忘曲线治理

| AC 编号 | 标准 | 状态 | 说明 |
|---------|------|------|------|
| AC-FGT-001 | 遗忘曲线公式正确实现 | ✅ PASS | `compute_decay()` 正确实现双曲公式 |
| AC-FGT-002 | 每日衰减正确执行 | ✅ PASS | `run_daily_decay()` 迭代所有条目 |
| AC-FGT-003 | 锁定条目不参与衰减 | ✅ PASS | 双重检查（should_decay + apply_decay） |
| AC-FGT-004 | 冷静期条目不衰减 | ⚠️ PARTIAL | 逻辑正确，但缺少 info 日志输出 |
| AC-FGT-005 | 归档条目移动到 archive/ | ✅ PASS | `run_archive()` 移动低置信度条目 |
| AC-FGT-006 | 矛盾检测记录到 contradictions.json | ❌ FAIL | `detect_contradictions()` 是空桩，无实际检测 |

**关键问题**：
- `AC-FGT-006`：矛盾检测未实现 LLM 集成，无置信度惩罚，无图关系创建

---

### P3: 前端集成

| 任务 | 标准 | 状态 | 说明 |
|------|------|------|------|
| T3-1 | Sidebar 置信度展示 | ✅ PASS | 分数、来源类型、颜色编码、验证/锁定按钮 |
| T3-2 | GraphView 类型可视化 | ⚠️ PARTIAL | 颜色和边样式正确，**缺少图例** |
| T3-3 | StatusBar 内存统计 | ⚠️ PARTIAL | 显示层级数量，**缺少平均置信度** |
| T3-4 | SettingsDrawer 配置 | ⚠️ PARTIAL | UI 存在，**配置未持久化到 config.yaml** |
| - | 搜索框模式切换 | ❌ FAIL | SearchPage 未暴露 BM25/Vector/Hybrid 切换 |

**关键问题**：
- 搜索模式切换 UI 缺失（API 支持，前端未暴露）

---

## 问题汇总

### CRITICAL (阻塞)

| 编号 | 问题 | 影响范围 |
|------|------|----------|
| C1 | 矛盾检测是空桩 | AC-FGT-006 |
| C2 | 搜索未按记忆层级排序 | AC-MEM-005 |

### HIGH

| 编号 | 问题 | 影响范围 |
|------|------|----------|
| H1 | 混合搜索未应用置信度加权 | AC-VEC-004 |
| H2 | 搜索页面无模式切换 UI | P3 验收标准 |
| H3 | tier1→tier2 降级规则未实现 | AC-MEM-004 |

### MEDIUM

| 编号 | 问题 | 影响范围 |
|------|------|----------|
| M1 | `/api/entry/{name}/decay` 端点缺失 | AC-CONF-004 |
| M2 | 记忆配置未持久化 | T3-4 |
| M3 | GraphView 缺少图例 | T3-2 |
| M4 | StatusBar 缺少平均置信度 | T3-3 |

### LOW

| 编号 | 问题 | 影响范围 |
|------|------|----------|
| L1 | 编译流程未集成置信度/entity_type 自动计算 | AC-CONF-001, AC-KG-001 |
| L2 | 会话超时自动压缩未实现 | AC-MEM-002 |
| L3 | 定时归档任务未实现 | AC-MEM-003 |
| L4 | 冷静期跳过无日志 | AC-FGT-004 |

---

## Phase 1 结论

**状态**: ⚠️ **有条件通过**

2 个 CRITICAL 问题需要修复后才能进入 Phase 2 代码质量审查。

---

## Phase 2: 代码质量审查

> 待 Phase 1 CRITICAL 问题修复后继续

---

## 下一步

1. 修复 C1: 实现矛盾检测 LLM 集成或标记为 Phase 2 功能
2. 修复 C2: 在搜索逻辑中添加层级优先级排序
3. 修复 H1: 在 RRF 融合后乘以 confidence
4. 修复 H2: SearchPage 添加搜索模式切换器
5. 回归测试后进入 Phase 2
