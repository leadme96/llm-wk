# Spec: 遗忘曲线治理（Forgetting Curve Governance）

## Context

知识只增不减，噪音累积。低价值内容占用存储和搜索资源，降低系统效率。

**目标：** 实现基于遗忘曲线的自动化知识治理，让知识「用进废退」。

## Requirements

### R1: 遗忘曲线公式

```
记忆强度 S(t) = 1 / (1 + t/T)

其中：
- t = 距上次访问时间（小时）
- T = 稳定性因子（基于访问次数调整）

稳定性因子：
T = base_half_life * (1 + log10(access_count + 1))
```

**默认参数：**
- `base_half_life = 720` 小时（30 天）
- 访问 10 次后稳定性翻倍

### R2: 自动化规则

| 规则 | 触发条件 | 动作 |
|------|----------|------|
| 每日衰减 | 03:00 定时 | 所有条目 `confidence *= decay_factor` |
| 归档 | 置信度 < 0.1 | 移动到 `wiki/archive/` |
| 提示清理 | 置信度 < 0.2 | 标记待清理，通知用户 |
| 层迁移 | 见 P2a 规则 | 自动执行 |

### R3: 冷静期机制

新条目（< 7 天）不参与衰减，给予验证时间：

```python
def should_decay(entry, days_since_created):
    if days_since_created < 7:
        return False
    if entry.confidence.get("locked", False):
        return False
    return True
```

### R4: 锁定机制

用户可锁定重要条目，防止遗忘：

```yaml
# frontmatter
confidence:
  locked: true  # 永不衰减
```

- 锁定条目不参与衰减计算
- 锁定条目始终在 core 层

### R5: 矛盾检测

检测内容矛盾的条目对，自动降权：

**LLM Prompt 模板：** `templates/contradiction_detection.txt`

```
你是一个知识矛盾检测器。判断以下两个条目是否存在语义矛盾。

条目 A:
{entry_a_content}

条目 B:
{entry_b_content}

判断标准：
- 直接矛盾：A 明确否定 B 的核心观点
- 间接矛盾：A 和 B 的结论在特定条件下冲突
- 无矛盾：A 和 B 可以同时成立

输出格式：
<result>
<has_contradiction>true|false</has_contradiction>
<type>direct|indirect|none</type>
<explanation>矛盾说明...</explanation>
</result>
```

**检测策略：**
- 采样检测：每次检测 100 对随机条目（避免 O(n²)）
- 增量检测：新条目与已有条目比对
- 周期检测：每周日 06:00 全量采样

检测到矛盾后：
- 创建 `contradicts` 关系
- 双方置信度各降 0.1
- 记录到 `.state/contradictions.json`

```json
{
  "contradictions": [
    {
      "entry_a": "条目A",
      "entry_b": "条目B",
      "type": "direct",
      "explanation": "A 说 X 是 true，B 说 X 是 false",
      "detected_at": "2026-04-23T10:00:00"
    }
  ]
}
```

### R6: CLI 工具

```bash
python tools/forgetting.py --decay           # 执行衰减
python tools/forgetting.py --archive         # 归档低置信度
python tools/forgetting.py --detect-conflict # 检测矛盾
python tools/forgetting.py --stats           # 输出统计
python tools/forgetting.py --dry-run         # 预览不执行
```

### R7: API 接口

| 端点 | 方法 | 描述 | 成功响应 | 错误响应 |
|------|------|------|----------|----------|
| `/api/memory/decay` | POST | 手动触发衰减 | 200: `{decayed: N, archived: M}` | 500 |
| `/api/memory/archive` | POST | 手动触发归档 | 200: `{archived: [...]}` | 500 |
| `/api/entry/{name}/lock` | POST | 锁定条目 | 200: `{locked: true}` | 404 |
| `/api/entry/{name}/lock` | DELETE | 解锁条目 | 200: `{locked: false}` | 404 |
| `/api/memory/candidates` | GET | 获取归档候选 | 200: `[{name, confidence}]` | - |

### R8: 配置项

```yaml
# config.yaml（统一路径）
memory:
  forgetting_curve:
    enabled: true
    base_half_life_days: 30
    min_confidence: 0.2          # 提示清理阈值
    archive_threshold: 0.1       # 归档阈值
    cooldown_days: 7             # 冷静期
    contradiction_sample_size: 100  # 矛盾检测采样数
  hooks:
    daily_decay: "03:00"         # 每日衰减时间
    weekly_archive: "Sunday 04:00"
    weekly_contradiction: "Sunday 06:00"
```

---

## Acceptance Criteria

### AC-FGT-001: 遗忘曲线公式正确实现

```gherkin
GIVEN: 条目 A 的 access_count = 0, last_accessed = 30 天前
       base_half_life = 720 小时
WHEN: 计算衰减因子
THEN: T = 720 * (1 + log10(1)) = 720
      AND decay = 1 / (1 + 720/720) = 0.5
```

### AC-FGT-002: 每日衰减正确执行

```gherkin
GIVEN: 条目 A 的 confidence = 0.8, last_accessed = 30 天前, locked = false
WHEN: 执行每日衰减任务
THEN: confidence 更新为 0.8 * 0.5 = 0.4
```

### AC-FGT-003: 锁定条目不参与衰减

```gherkin
GIVEN: 条目 A 的 locked = true, confidence = 0.8
WHEN: 执行每日衰减任务
THEN: 条目 A 的 confidence 保持 0.8
```

### AC-FGT-004: 冷静期条目不衰减

```gherkin
GIVEN: 条目 A 创建于 3 天前
WHEN: 执行每日衰减任务
THEN: 条目 A 跳过衰减
      AND 记录 info 日志 "Skipping cooldown entry: A"
```

### AC-FGT-005: 归档条目移动到 archive/

```gherkin
GIVEN: 条目 A 的 confidence = 0.08 < archive_threshold(0.1)
WHEN: 执行归档任务
THEN: 条目 A 移动到 wiki/archive/A.md
      AND 原 wiki/A.md 被删除
      AND 不删除条目内容
```

### AC-FGT-006: 矛盾检测记录到 contradictions.json

```gherkin
GIVEN: 条目 A 和 B 内容矛盾
WHEN: 执行矛盾检测
THEN: .state/contradictions.json 包含 {entry_a: "A", entry_b: "B", type: "direct", ...}
      AND A 和 B 的 confidence 各降 0.1
      AND 图谱中创建 A --contradicts--> B 关系
```

---

## Error Handling

| 场景 | 处理方式 |
|------|----------|
| 条目不存在 | 跳过，记录警告 |
| LLM 矛盾检测失败 | 跳过该条目对，记录错误 |
| 归档目录不存在 | 自动创建 |
| 归档文件已存在 | 覆盖，记录警告 |
| 配置缺失 | 使用默认值，记录 info |

---

## Dependencies

- 依赖 P1a 置信度评分
- 依赖 P1b 知识图谱（创建 contradicts 关系）
- 依赖 P2a 分层记忆（层迁移）
- 需新增 `tools/forgetting.py`
- 需新增 `templates/contradiction_detection.txt`
