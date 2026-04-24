# Spec Review Report

> 审查时间：2026-04-23
> 审查员：Spec Reviewer
> 审查版本：R1

---

## 总评分：3.8/5

---

## 各维度评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 可测试性 | 3/5 | AC 缺少 GIVEN/WHEN/THEN 格式，部分标准不可量化 |
| 完整性 | 4/5 | proposal 中的 6 项决策基本覆盖，但缺少部分边界场景 |
| 一致性 | 4/5 | 接口命名基本统一，但存在 minor 不一致 |
| 依赖正确性 | 4/5 | 依赖链合理，无明显循环依赖 |
| 路径覆盖 | 3/5 | 正常路径覆盖良好，边界/异常路径缺失较多 |
| tasks 链接 | 4/5 | 任务可追溯，但缺少部分 spec 引用 |
| 决策追溯 | 4/5 | 6 项决策基本体现，细节有遗漏 |

---

## CRITICAL 问题（必须修复）

### C1: AC 缺乏可测试的 GIVEN/WHEN/THEN 格式

所有 spec 的 AC 均采用简表格形式，缺失结构化场景描述。例如：

**当前状态（p1a-confidence-scoring）：**
```
| AC1 | 新编译条目自动包含 confidence 字段 |
```

**应改为：**
```
AC1: 新编译条目自动包含 confidence 字段
  GIVEN: 一个有效的 markdown 文件位于 raw/articles/
  WHEN: 执行 `python tools/compile_wiki.py --file <filename>`
  THEN: 生成的 wiki/*.md 文件 frontmatter 包含 confidence 字段
        AND confidence.base_score 在 [0, 1] 范围内
        AND confidence.source_type 在 {official, paper, blog, forum, unknown} 中
```

**影响范围：** 所有 5 个 spec

---

### C2: p2b 缺少矛盾检测的具体实现细节

R5 定义了 `detect_contradictions()` 函数调用 `llm_detect_contradiction()`，但：
- 未定义 LLM prompt 模板
- 未定义矛盾判断标准（何为矛盾？）
- 未定义 API 接口返回格式

**建议：** 补充 `templates/contradiction_detection.txt` 模板，或明确复用现有模板。

---

### C3: p2a 层迁移规则存在歧义

R4 定义的迁移规则：
```
- 访问 > 10 次 且置信度 > 0.8 → tier2 → tier1
- 置信度 < 0.2 → tier2 → tier3
```

问题：
1. "访问" 指的是 `access_count` 还是 `last_accessed`？
2. tier1 条件只说了 `> 0.8`，但没有定义上限（core 层呢？）
3. tier3 只说了 `< 0.2`，那 `0.2-0.5` 之间的条目在哪里？

**当前 tier 定义与迁移规则不一致：**
- R1 定义 tier3 为置信度 `< 0.5`
- R4 迁移规则说 `< 0.2` 进入 tier3

---

## HIGH 问题（强烈建议修复）

### H1: 缺少异常路径定义

所有 spec 都缺少以下异常场景：
- 文件不存在时的处理逻辑
- 配置项缺失时的默认值或错误处理
- LLM API 调用失败时的回退策略

**示例（p1c-vector-search）：**
- R5 提到 "首次运行自动下载模型并缓存"，但未定义：
  - 网络失败时的处理？
  - 模型下载中断后的断点续传？
  - 缓存目录权限不足时的报错？

---

### H2: p1b 知识图谱缺少关系方向性语义

R2 定义的关系类型中，部分为有向关系（如 `causes`, `depends_on`），但：
- 类定义中 `add_relation(source, target, relation_type)` 方向如何确定？
- 反向关系如何处理？（如 `A causes B` 是否自动生成 `B caused_by A`？）
- `relates_to` 作为双向关系，存储时如何避免重复？

---

### H3: design.md 与 spec 文件的配置字段不一致

**design.md 配置：**
```yaml
forgetting:
  base_half_life_days: 30
```

**p2b-forgetting-curve R8 配置：**
```yaml
memory:
  forgetting_curve:
    base_half_life_days: 30
```

- 顶层 key 不一致（`forgetting` vs `memory.forgetting_curve`）
- 在两个文件中重复定义，应统一引用

---

### H4: 缺少 API 错误响应规范

所有 spec 定义了成功响应，但缺少：
- HTTP 状态码规范（400/404/500？）
- 错误响应格式（`{"error": "..."}?`）
- 分页参数（对于可能返回大量数据的接口）

**示例（p1b R6）：**
- `GET /api/graph/traverse?depth=5` 未定义最大 depth
- `POST /api/graph/rebuild` 未定义异步任务的状态查询机制

---

## MEDIUM 问题（建议修复）

### M1: 缺少并发访问处理

- p2a 工作记忆的 session 多客户端并发写入？
- p1c 向量索引并发更新时的一致性？
- p1b SQLite 的写锁机制？

---

### M2: p2a 工作记忆的 "会话" 概念未定义

R2 定义：
```json
{
  "session_id": "uuid",
  "created_at": "2026-04-23T10:00:00",
  ...
}
```

问题：
- session 何时创建？（首次 API 调用？前端初始化？）
- session 何时结束？（超时？显式关闭？）
- 多 session 如何管理？

---

### M3: 置信度评分的数值范围不一致

**proposal D1：**
```python
final_confidence = static_base * source_weight * time_factor + ...
```

**p1a R1：**
`base_score: 0.8`（看起来是乘法后会 > 1？）

**公式说明：**
- `static_base` 和 `source_weight` 都在 [0, 1] 范围
- 但 `+ dynamic_verified_boost` 可能导致结果 > 1
- 未定义 `clamp(0, 1)` 操作

---

### M4: p1c 缺少索引增量更新的细节

R3 只说 "增量更新：编译新条目时自动更新索引"，但：
- 如何识别需更新的条目？（hash 变化？）
- 如何处理删除的条目？
- 索引损坏时的恢复机制？

---

## LOW 问题（可选改进）

### L1: 建议 AC 增加 ID 便于追溯

当前 AC 使用表格行号，建议：
```
| AC-CONF-001 | 新编译条目自动包含 confidence 字段 |
| AC-CONF-002 | 来源类型推断准确率 > 80% |
```

---

### L2: tasks.md 的任务名称可更具描述性

当前：
```
- [ ] **T1a-1**: 创建 `tools/confidence.py`
```

建议：
```
- [ ] **T1a-1**: [CONF] 创建置信度评分引擎核心类
```

---

### L3: frontend 改动缺少详细设计

design.md 的前端改动只有代码片段占位，缺少：
- 组件 prop 定义
- 状态管理集成方式
- API 调用流程

---

## 逐 Spec 审查

### p1a-confidence-scoring

**评分：3.5/5**

**优点：**
- 来源类型权重定义清晰
- Frontmatter 扩展字段设计合理
- CLI/API 工具覆盖完整

**问题：**
- [C1] AC 缺少 GIVEN/WHEN/THEN
- [H1] 缺少文件读取失败的异常处理
- [M3] 置信度计算结果范围未定义边界

**建议补充：**
```gherkin
AC2: 来源类型推断准确率 > 80%
  GIVEN: 测试集包含 100 个已知来源类型的文件
         包括 official(20), paper(20), blog(20), forum(20), unknown(20)
  WHEN: 执行 `python tools/confidence.py --update-all`
  THEN: 推断正确率 >= 80%
        AND 每类来源的召回率 >= 70%
```

---

### p1b-knowledge-graph

**评分：3.8/5**

**优点：**
- 15 种实体类型和 15 种关系类型覆盖业务需求
- SQLite 索引设计合理（有 proper index）
- 类型推断规则可扩展

**问题：**
- [H2] 有向关系的方向性语义缺失
- [H4] 图遍历 API 缺少分页和深度限制
- [M1] SQLite 写入并发未定义

**建议补充：**
```python
# 明确有向关系的存储约定
DIRECTED_RELATIONS = {"causes", "depends_on", "extends", ...}
UNDIRECTED_RELATIONS = {"relates_to", "conflicts_with"}

def add_relation(self, source, target, relation_type):
    if relation_type in UNDIRECTED_RELATIONS:
        # 双向存储，确保 source < target 避免重复
        source, target = sorted([source, target])
    ...
```

---

### p1c-vector-search

**评分：4.0/5**

**优点：**
- RRF 融合算法定义清晰
- 配置项完整
- 依赖声明明确

**问题：**
- [H1] 模型下载失败的异常路径缺失
- [M4] 增量更新机制不完整
- 配置项 `bm25_weight` 和 `vector_weight` 在 RRF 公式中未使用？

**建议：**
- 补充网络故障时的 fallback 策略
- 明确 `bm25_weight`/`vector_weight` 的使用方式（RRF 加权 or post-fusion tuning?）

---

### p2a-memory-layers

**评分：3.5/5**

**优点：**
- 四层架构定义清晰
- 层迁移规则设计合理
- 搜索优先级明确

**问题：**
- [C3] 迁移规则与 tier 定义不一致
- [M2] "会话" 概念未定义生命周期
- 缺少 working memory 容量满时的驱逐策略

**建议补充：**
```gherkin
AC2: 会话结束自动压缩 working → episodic
  GIVEN: working/current.json 包含 {session_id, queries: [...], ...}
  WHEN: 会话超时（30 分钟无活动）或显式关闭
  THEN: working/current.json 内容追加到 episodic/daily_{date}.json
        AND working/current.json 被清空/重置
```

---

### p2b-forgetting-curve

**评分：3.5/5**

**优点：**
- 遗忘曲线公式推导清晰
- 冷静期和锁定机制设计合理
- 自动化规则定义完整

**问题：**
- [C2] 矛盾检测 LLM 实现缺失
- [H3] 配置路径与 design.md 不一致
- 矛盾检测的计算成本未评估（O(n^2) 两两比较）

**建议：**
- 为矛盾检测添加采样或索引优化策略
- 统一配置结构

---

## Tasks 审查

**整体评分：4/5**

**优点：**
- 任务粒度适中，便于估算
- 依赖关系图清晰
- 验证清单覆盖单元测试和集成测试

**问题：**
- 任务未引用具体 spec（如 T1a-1 应注明实现 AC1-AC5）
- 缺少 spec ID 到 task 的反向映射表

**建议增加：**
```markdown
### 任务追溯矩阵

| Spec AC | Task |
|---------|------|
| p1a-AC1 | T1a-2, T1a-3 |
| p1a-AC2 | T1a-1 |
| ... | ... |
```

---

## 决策追溯检查

| 决策 | Proposal 定义 | Spec 体现 | 完整度 |
|------|--------------|-----------|--------|
| D1 置信度评分 | 混合模式公式 | p1a R1-R3 | 90% |
| D2 分层记忆 | 四层架构 | p2a R1-R6 | 85% |
| D3 知识图谱类型化 | 15+15 类型 | p1b R1-R2 | 100% |
| D4 混合检索 | RRF 公式 | p1c R4 | 95% |
| D5 遗忘曲线 | 可配置参数 | p2b R1,R8 | 90% |
| D6 数据存储 | 双模式 | design.md 存储层 | 100% |

**缺失项：**
- D1 的 "矛盾发现自动降权" 在 p2b 中定义了但与 p1a 的连接不明确
- D2 的 "procedural 永久存储" 在 p2a 中定义了目录但无管理 API

---

## 结论：Issues

**必须修复后方可进入实施阶段：**

1. **[C1-C3] CRITICAL 问题** — AC 格式、矛盾检测、迁移规则
2. **[H1-H4] HIGH 问题** — 异常路径、关系方向、配置一致性、API 规范

**建议修复流程：**
1. 先修复 C1（AC 格式），这是后续测试用例编写的基础
2. 修复 C3（迁移规则）确保 P2A 自洽
3. 补充 H1、H4 的定义

**预计修复时间：** 2-4 小时

---

## 审查签名

```
Reviewed by: Spec Reviewer
Date: 2026-04-23
Version: R1
Status: Issues Found
```
