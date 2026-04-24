# Spec: 置信度评分（Confidence Scoring）

## Context

当前系统所有 wiki 条目等权重，无法区分知识可靠性。用户难以判断某条目是否可信，系统也无法基于置信度进行知识治理。

**目标：** 为每个条目建立置信度评分机制，支持静态基线计算和动态演化。

## Requirements

### R1: 静态置信度基线

条目编译时自动计算初始置信度：

- 来源类型权重（official=0.95, paper=0.85, blog=0.70, forum=0.50, unknown=0.60）
- 从文件名、路径、内容推断来源类型
- 写入 frontmatter 的 `confidence` 字段

### R2: Frontmatter 扩展

```yaml
---
related_concepts: [概念A, 概念B]
sources: [原始文件名]
last_updated: 2026-04-23
# 新增字段
confidence:
  base_score: 0.8
  source_type: official
  verified_count: 0
  access_count: 0
  last_accessed: null
  decay_factor: 1.0
  locked: false
---
```

### R3: 动态演化

- 访问即验证：每次被阅读/引用 +0.02（上限 0.2）
- 时间衰减：由 `forgetting.py` 统一执行，公式见 P2b R1
- 矛盾发现：检测到冲突时自动降权 0.1
- **结果范围：** 最终置信度 clamp 到 [0, 1]

### R4: API 接口

| 端点 | 方法 | 描述 | 成功响应 | 错误响应 |
|------|------|------|----------|----------|
| `/api/entry/{name}/confidence` | GET | 获取置信度详情 | 200: `{confidence, source_type, ...}` | 404: `{"error": "Entry not found"}` |
| `/api/entry/{name}/verify` | POST | 手动验证 | 200: `{verified_count: N}` | 404: `{"error": "Entry not found"}` |
| `/api/entry/{name}/decay` | POST | 手动触发衰减 | 200: `{old: 0.8, new: 0.75}` | 404/400 |

### R5: CLI 工具

```bash
python tools/confidence.py --update-all     # 更新所有条目置信度
python tools/confidence.py --decay          # 执行时间衰减
python tools/confidence.py --stats          # 输出置信度统计
```

---

## Acceptance Criteria

### AC-CONF-001: 新编译条目自动包含 confidence 字段

```gherkin
GIVEN: 一个有效的 markdown 文件位于 raw/articles/
WHEN: 执行 `python tools/compile_wiki.py --file <filename>`
THEN: 生成的 wiki/*.md 文件 frontmatter 包含 confidence 字段
      AND confidence.base_score 在 [0, 1] 范围内
      AND confidence.source_type 在 {official, paper, blog, forum, unknown} 中
      AND confidence.access_count = 0
      AND confidence.locked = false
```

### AC-CONF-002: 来源类型推断准确率 > 80%

```gherkin
GIVEN: 测试集包含 100 个已知来源类型的文件
       包括 official(20), paper(20), blog(20), forum(20), unknown(20)
WHEN: 执行 `python tools/confidence.py --update-all`
THEN: 推断正确率 >= 80%
      AND 每类来源的召回率 >= 70%
```

### AC-CONF-003: 时间衰减公式正确实现（委托给 forgetting.py）

```gherkin
GIVEN: 条目 A 的 confidence.base_score = 0.8, access_count = 0, last_accessed = 30 天前
WHEN: 执行衰减计算（使用 P2b R1 双曲公式：1/(1+t/T)）
THEN: T = 720 * (1 + log10(1)) = 720
      AND decay = 1 / (1 + 720/720) = 0.5
      AND 新 confidence = 0.8 * 0.5 = 0.4
      AND 结果在 [0, 1] 范围内
```

### AC-CONF-004: API 端点返回正确数据

```gherkin
GIVEN: 条目 "心电图" 存在于 wiki/
WHEN: GET /api/entry/心电图/confidence
THEN: 返回 200 状态码
      AND 响应体包含 {base_score, source_type, verified_count, access_count, last_accessed}
```

### AC-CONF-005: CLI 工具可独立运行

```gherkin
GIVEN: 项目环境已配置（config.yaml 存在）
WHEN: 执行 `python tools/confidence.py --stats`
THEN: 输出包含总条目数、平均置信度、各来源类型分布
      AND 退出码 = 0
```

---

## Error Handling

| 场景 | 处理方式 |
|------|----------|
| 文件不存在 | 返回 404，记录警告日志 |
| config.yaml 缺失 confidence 配置节 | 使用默认值，记录 info 日志 |
| frontmatter 解析失败 | 跳过该条目，记录错误日志 |
| 置信度计算结果 > 1 | clamp 到 1.0 |
| 置信度计算结果 < 0 | clamp 到 0.0 |

---

## Dependencies

- 无外部依赖
- 需修改 `tools/compile_wiki.py`、`tools/parser.py`
- 需扩展 frontmatter 模板
