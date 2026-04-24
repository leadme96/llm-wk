# Spec Review Report (R2)

> 审查时间：2026-04-23
> 审查员：Spec Reviewer
> 审查版本：R2（针对 R1 问题修复后的二审）

---

## 总评分：4.3/5

R1 评分 3.8/5，本轮提升至 4.3/5。3 项 CRITICAL 和 4 项 HIGH 问题均得到修复，剩余为 MEDIUM/LOW 级别及新发现的轻微不一致。

---

## 修复验证

| 问题 | 状态 | 验证结果 |
|------|------|----------|
| C1 | PASS | 所有 5 个 spec 的 AC 已改为 GIVEN/WHEN/THEN 格式（gherkin 语法块），AC 编号体系化（AC-CONF-xxx, AC-KG-xxx, AC-VEC-xxx, AC-MEM-xxx, AC-FGT-xxx），可测试性大幅提升 |
| C2 | PASS | p2b R5 新增完整的 LLM prompt 模板（`templates/contradiction_detection.txt`），定义了判断标准（直接/间接/无矛盾）、输出格式（结构化 XML）、采样策略（100 对随机 + 增量 + 周期全量），Dependencies 节已声明需新增该模板文件 |
| C3 | PASS | p2a R4 层迁移规则已统一为表格形式，4 条规则条件明确：提升 tier1 需 `access_count > 10` 且 `confidence > 0.8`；降级 tier2 需 `30 天未访问` 且 `confidence > 0.5`；降级 tier3 需 `confidence < 0.5`；锁定进 core 需 `locked = true`。与 tier 定义（core/tier1/tier2/tier3 阈值）完全一致，无歧义 |
| H1 | PASS | 所有 5 个 spec 新增 Error Handling 表格。p1a 覆盖 5 种场景（文件不存在、配置缺失、frontmatter 解析失败、置信度越界）；p1b 覆盖 5 种场景（条目不存在、类型无效、target 缺失、SQLite 写入失败、depth 超限）；p1c 覆盖 6 种场景（模型下载失败、权限不足、索引损坏、内容为空、参数缺失、参数无效）；p2a 覆盖 5 种场景（条目不存在、IO 错误、容量满、session 损坏、配置缺失）；p2b 覆盖 5 种场景（条目不存在、LLM 失败、目录不存在、文件已存在、配置缺失） |
| H2 | PASS | p1b R2 关系类型分为 DIRECTED_RELATIONS（13 种有向）和 UNDIRECTED_RELATIONS（3 种无向），每类附带语义说明（如 `A depends_on B -> A 依赖 B`）；R5 SQLite schema 新增 `is_directed BOOLEAN` 字段；关系存储约定明确（有向按 frontmatter 方向、无向按 sorted 避免重复）；design.md GraphStore 类同步体现 add_relation 方向性逻辑；AC-KG-004 验证无向关系去重 |
| H3 | PASS | p2b R8 配置路径统一为 `memory.forgetting_curve`；design.md 配置扩展节使用相同路径，并注释标注 `统一配置路径：memory.forgetting_curve`；两处一致 |
| H4 | PASS | 所有 API 表格新增"错误响应"列。p1a：404 Entry not found；p1b：404/400/500 各有明确场景；p1c：400 参数无效、500 重建失败；p2a：404/500；p2b：404/500。p1b R6 新增分页说明 `所有列表接口支持 ?offset=0&limit=20`；p1b traverse depth 限制 max=5（Error Handling 中定义） |

---

## 各维度评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 可测试性 | 4.5/5 | AC 全部改为 GIVEN/WHEN/THEN 格式，含可量化的阈值（如 >80%、>85%、=0.5 等）。扣分项：AC-CONF-002 的"100 个测试集"和 AC-KG-002 的"50 个测试集"属于外部测试数据准备，spec 未定义测试数据来源；AC-MEM-005 搜索排序验证缺少 "同等相关性" 的操作化定义（如何判定三者"都与查询相关"？） |
| 完整性 | 4.5/5 | 6 项设计决策全覆盖。Error Handling 表覆盖主要异常路径。扣分项：R1 中 M2（会话生命周期）已在 p2a R2 补充了创建/活跃/结束/容量满的完整描述，但 procedural memory 仍缺少管理 API（R1 遗留问题）；矛盾检测的计算成本虽有采样策略缓解，但未给出 LLM 调用次数上限和超时预算 |
| 一致性 | 4.0/5 | 配置路径已统一为 `memory.forgetting_curve`。关系方向性语义在 spec 和 design.md 同步。扣分项：design.md 配置节中 `memory` 键出现两次（L391-402 的 `memory.layers` 和 L405-417 的 `memory.forgetting_curve`），YAML 语法上第二个 `memory:` 会覆盖第一个，应合并为一个 `memory:` 块下嵌套 `layers` 和 `forgetting_curve`；p1a R3 衰减公式用 `exp(-hours/720)`（指数衰减），p2b R1 用 `1/(1+t/T)`（双曲衰减），两处公式不同但语义均为"遗忘曲线衰减"，需明确是否为同一计算在不同场景的简化，还是两种独立机制 |
| 错误处理 | 4.5/5 | 5 个 spec 均有 Error Handling 表，覆盖文件 I/O、配置缺失、数据损坏、参数校验等。扣分项：LLM API 调用超时/限流的处理仅在 p2b 提到"跳过该条目对"，未定义重试策略或降级方案；p2a 层迁移 IO 错误"回滚"未说明回滚粒度（单条目还是整个批次？） |

---

## 剩余问题

### M1（R1 遗留）：并发访问处理未定义

p2a working memory session 的多客户端并发写入、p1c Faiss 索引并发更新、p1b SQLite 写锁均未在 spec 中说明。对于单用户本地工具链场景可接受，但如果后续部署为多用户服务，需补充。

**建议：** 当前阶段可标注为"单用户假设"，后续迭代补充。

### M2（R1 遗留）：procedural memory 缺少管理 API

p2a R5 定义了 procedural 目录结构（patterns/ + workflows/），但无 CRUD API，也无需迁移规则。条目写入和查询路径不明。

**建议：** 补充 `GET /api/memory/procedural` 列表接口，或在 R5 注明"procedural 条目通过编译流程自动写入，手动管理通过文件系统"。

### NEW-1：design.md 配置节 YAML 语法错误

design.md L391-417 中 `memory:` 键出现两次：

```yaml
# L391-402
memory:
  layers:
    working: ...

# L405-417
memory:
  forgetting_curve:
    ...
```

标准 YAML 中后者会覆盖前者。应合并为：

```yaml
memory:
  layers:
    working: ...
    episodic: ...
    semantic: ...
  forgetting_curve:
    ...
  hooks:
    ...
```

### NEW-2：p1a 与 p2b 衰减公式不一致

- p1a R3：`exp(-hours/720)` — 纯指数衰减
- p2b R1：`1 / (1 + t/T)` — 双曲衰减

两处都描述"遗忘曲线"，但数学形式不同。AC-CONF-003 验证的是指数衰减（0.8 * exp(-1) = 0.29），AC-FGT-001 验证的是双曲衰减（0.8 * 0.5 = 0.4）。

**可能解释：** p1a R3 的 `exp` 衰减是旧的简化描述，p2b R1 的双曲公式是最终设计。

**建议：** p1a R3 应改为引用 p2b R1 的公式，或明确注释"此处为概念描述，实际计算由 forgetting.py 统一执行"。

### NEW-3：p1c RRF 融合权重配置与代码不一致

spec R7 配置中 weights 写法：

```yaml
weights:
  bm25: 0.4
  vector: 0.6
  graph: 0.3
```

但 R4 的 `rrf_fusion` 函数签名接收 `weights: list[float]`，而 design.md 的 `rrf_fusion` 未使用 weights 参数。三处实现不一致。

**建议：** 统一 R4 函数签名和 design.md 代码，明确权重在 RRF 中的乘法位置。

---

## 逐 Spec R2 审查

### p1a-confidence-scoring

**评分：4.2/5**（R1: 3.5）

- AC 格式完整，5 个 AC 均有 gherkin 块
- Error Handling 表覆盖主要异常
- API 表含错误响应列
- 残留：R3 衰减公式与 p2b 不一致（NEW-2）

### p1b-knowledge-graph

**评分：4.5/5**（R1: 3.8）

- 关系方向性语义完整，有向/无向分类清晰
- AC-KG-004 验证无向关系去重
- 分页参数和 depth 限制已补充
- Error Handling 表完整
- 残留：并发写入（M1）

### p1c-vector-search

**评分：4.3/5**（R1: 4.0）

- Error Handling 表新增 6 种场景，含模型下载失败和网络错误
- API 表含错误响应和参数说明
- 残留：RRF 权重配置与代码不一致（NEW-3）；增量更新的 hash 识别和 lazy deletion 细节仍偏简略（R1 M4 遗留）

### p2a-memory-layers

**评分：4.2/5**（R1: 3.5）

- 层迁移规则表格化，与 tier 定义一致
- 会话生命周期完整描述
- AC-MEM-002/003 验证 working->episodic->semantic 迁移链
- Error Handling 表含 session 损坏和容量满场景
- 残留：procedural memory 无 API（M2）

### p2b-forgetting-curve

**评分：4.3/5**（R1: 3.5）

- LLM prompt 模板完整，含判断标准和输出格式
- 采样策略避免 O(n^2)
- 配置路径统一为 memory.forgetting_curve
- AC-FGT-001 公式推导清晰可验证
- 残留：LLM 调用超时预算未定义

### design.md

**评分：4.2/5**

- 架构图、模块设计、数据流覆盖完整
- GraphStore 类同步了关系方向性逻辑
- 残留：YAML 配置节 `memory:` 重复键（NEW-1）

---

## 结论：Approved (with minor issues)

R1 的 3 项 CRITICAL 和 4 项 HIGH 问题全部修复通过。剩余 4 项问题均为 MEDIUM 级别，不阻塞实施：

1. **NEW-1**（design.md YAML 语法错误）— 建议在 sdd-apply 阶段合并
2. **NEW-2**（p1a 与 p2b 衰减公式不一致）— 建议在实施前对齐
3. **NEW-3**（RRF 权重配置与代码不一致）— 建议在 p1c 实施时统一
4. **M2**（procedural memory 无 API）— 可延后到后续迭代

**准入判断：** 可以进入 sdd-apply 阶段。建议在 T1a 实施前解决 NEW-2，在 T1c 实施前解决 NEW-3。

---

## 审查签名

```
Reviewed by: Spec Reviewer
Date: 2026-04-23
Version: R2
Status: Approved (with minor issues)
```
