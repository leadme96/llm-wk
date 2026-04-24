# Spec: 分层记忆架构（Layered Memory Architecture）

## Context

当前 wiki 条目平铺存储，无优先级区分。高价值知识和低价值噪音混杂，搜索效率低。

**目标：** 实现仿生学四层记忆架构，支持层迁移和优先级搜索。

## Requirements

### R1: 四层目录结构

```
.state/memory/
├── working/           # 工作记忆
│   ├── session_{id}.json
│   └── current.json
├── episodic/          # 情景记忆
│   ├── daily_{date}.json
│   └── weekly_summary.json
├── semantic/          # 语义记忆
│   ├── core/          # 手动锁定核心条目
│   ├── tier1/         # 置信度 > 0.8
│   ├── tier2/         # 置信度 0.5-0.8
│   └── tier3/         # 置信度 < 0.5
└── procedural/        # 程序记忆
    ├── patterns/
    └── workflows/
```

### R2: 工作记忆（Working Memory）

存储当前会话上下文：

```json
{
  "session_id": "uuid",
  "created_at": "2026-04-23T10:00:00",
  "last_activity_at": "2026-04-23T10:30:00",
  "queries": ["查询1", "查询2"],
  "accessed_entries": ["条目A", "条目B"],
  "context_window": 4096
}
```

**会话生命周期：**
- 创建：首次 API 调用时自动创建
- 活跃：每次 API 调用更新 `last_activity_at`
- 结束：`last_activity_at` 超过 `session_timeout_minutes` 或显式调用 `/api/session/close`
- 容量满：LRU 驱逐最旧条目

特性：
- 会话结束自动压缩到 episodic
- 最大容量限制（最近 N 条）
- 零成本清空

### R3: 情景记忆（Episodic Memory）

存储最近 7 天活跃记录：

```json
{
  "date": "2026-04-23",
  "hot_entries": ["条目A", "条目B"],
  "queries_count": 42,
  "summary": "今日热点..."
}
```

特性：
- 每日滚动归档
- 7 天后迁移到 semantic
- 支持快速恢复上下文

### R4: 语义记忆（Semantic Memory）

长期知识存储，按置信度分层：

| 层级 | 条件 | 特性 |
|------|------|------|
| core | `locked = true` | 永不衰减，最高搜索优先级 |
| tier1 | `confidence > 0.8` 且 `locked = false` | 高优先级 |
| tier2 | `0.5 <= confidence <= 0.8` 且 `locked = false` | 中优先级 |
| tier3 | `confidence < 0.5` 且 `locked = false` | 低优先级，候选归档 |

**层迁移规则（统一）：**
| 规则 | 条件 | 迁移 |
|------|------|------|
| 提升到 tier1 | `access_count > 10` 且 `confidence > 0.8` | tier2 → tier1 |
| 降级到 tier2 | `30 天未访问` 且 `confidence > 0.5` | tier1 → tier2 |
| 降级到 tier3 | `confidence < 0.5` | tier1/tier2 → tier3 |
| 锁定到 core | `locked = true` | 任意 → core |

### R5: 程序记忆（Procedural Memory）

存储复用模式和工作流：

```
procedural/
├── patterns/
│   ├── api-design.md      # API 设计模式
│   └── error-handling.md  # 错误处理模式
└── workflows/
    ├── compile-cycle.md   # 编译工作流
    └── review-process.md  # 代码审查流程
```

### R6: 搜索优先级

```
1. working/ → 当前上下文
2. episodic/ → 最近活跃
3. semantic/core/ → 核心知识
4. semantic/tier1/ → 高置信度
5. semantic/tier2/ → 中置信度
6. semantic/tier3/ → 低置信度
7. procedural/ → 模式匹配
```

### R7: 层迁移 API

| 端点 | 方法 | 描述 | 成功响应 | 错误响应 |
|------|------|------|----------|----------|
| `/api/memory/migrate` | POST | 手动触发层迁移 | 200: `{migrated: [...]}` | 500 |
| `/api/memory/lock/{name}` | POST | 锁定到 core | 200: `{layer: "core"}` | 404 |
| `/api/memory/unlock/{name}` | POST | 解锁 | 200: `{layer: "tier1"}` | 404 |
| `/api/memory/stats` | GET | 各层统计 | 200: `{core: N, tier1: N, ...}` | - |
| `/api/session/close` | POST | 结束当前会话 | 200: `{archived_to: "episodic"}` | - |

### R8: 配置项

```yaml
# config.yaml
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
```

---

## Acceptance Criteria

### AC-MEM-001: 四层目录正确创建

```gherkin
GIVEN: 项目初始化
WHEN: 执行 `python tools/memory_manager.py --init`
THEN: .state/memory/ 包含 working/, episodic/, semantic/, procedural/
      AND semantic/ 包含 core/, tier1/, tier2/, tier3/
```

### AC-MEM-002: 会话结束自动压缩 working → episodic

```gherkin
GIVEN: working/current.json 包含 {session_id, queries: [...], accessed_entries: [...]}
WHEN: 会话超时（30 分钟无活动）或调用 POST /api/session/close
THEN: working/current.json 内容追加到 episodic/daily_{date}.json
      AND working/current.json 被清空
```

### AC-MEM-003: 7 天自动归档 episodic → semantic

```gherkin
GIVEN: episodic/daily_2026-04-16.json 存在（7 天前）
WHEN: 执行每日归档任务
THEN: 该文件内容合并到 semantic/ 对应 tier
      AND 文件被删除
```

### AC-MEM-004: 层迁移规则正确执行

```gherkin
GIVEN: 条目 A 在 tier2, access_count=15, confidence=0.85
WHEN: 执行层迁移检查
THEN: 条目 A 迁移到 tier1
```

### AC-MEM-005: 搜索按层级优先级排序

```gherkin
GIVEN: 条目 A 在 core, 条目 B 在 tier1, 条目 C 在 tier3
       三者都与查询相关
WHEN: 执行搜索
THEN: 结果顺序为 A, B, C（按层级优先级）
```

### AC-MEM-006: core 层条目永不衰减

```gherkin
GIVEN: 条目 A 的 locked = true, 在 core 层
WHEN: 执行遗忘曲线衰减
THEN: 条目 A 的 confidence 不变
      AND 条目 A 仍在 core 层
```

---

## Error Handling

| 场景 | 处理方式 |
|------|----------|
| 条目不存在 | 返回 404 |
| 层迁移失败（IO 错误） | 回滚，返回 500 |
| working memory 容量满 | LRU 驱逐最旧条目 |
| session 文件损坏 | 创建新 session，记录警告 |
| 配置缺失 | 使用默认值，记录 info |

---

## Dependencies

- 依赖 P1a 置信度评分（用于层判定）
- 依赖 P2b 遗忘曲线（用于层迁移触发）
- 需新增 `tools/memory_manager.py`
