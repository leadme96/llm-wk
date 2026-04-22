# Proposal: 重构为 Karpathy LLM Wiki V2 风格

> 提案时间：2024-04-21
> 状态：待审批
> 来源：[brainstorm.md](./brainstorm.md)

---

## 概述

基于 Karpathy LLM Wiki V2 方法论重构项目，实现：
- 知识外脑（可搜索、可追问、可关联）
- 答案回流（问答写回知识库）
- 双向链接（`[[概念]]` 知识图谱）
- 扁平化工具层（CLI 独立 + API 调用）

---

## 范围

### In Scope

| 模块 | 工作内容 | 优先级 |
|------|----------|--------|
| **tools/** | 新增 chunker.py, stub_fill.py, pdf_to_md.py | P2 |
| **backend/** | 新增 PDF 上传、Stub 填充 API | P2 |
| **frontend/** | 重构为单页布局 + Drawers + Vue Router | P1 |
| **验证** | 编译流程、搜索、问答功能验证 | P0 |

### Out of Scope

- MCP 协议支持（Phase 3）
- 向量搜索（Phase 3）
- 视频字幕提取（Phase 3）

---

## 决策追溯

> 以下决策源自 [brainstorm.md](./brainstorm.md) 探索

### D1: 工具层架构

**决策**：选项 B — API 直接导入 tools/

```python
# backend/app/api/compile.py
from tools.compile_wiki import run_compile
result = await asyncio.to_thread(run_compile, ...)
```

**依据**：
- ✅ 单一实现源，避免重复
- ✅ 保持 CLI 独立性（Karpathy 扁平化原则）
- ✅ 代码复用好

**brainstorm 参考**：Q1

---

### D2: 前端架构

**决策**：Vue Router + 单页布局 + Drawers

**布局结构**：
```
┌─────────────────────────────────────────┐
│ TopBar: Logo + 搜索 + 操作按钮           │
├─────────────────────────────────────────┤
│ GraphView      │ Sidebar               │
│ (D3 知识图谱)   │ (条目/搜索/问答)       │
├─────────────────────────────────────────┤
│ StatusBar: 统计 + 编译状态               │
└─────────────────────────────────────────┘
```

**Drawers**（从右侧滑出）：
- IngestDrawer — 添加内容（URL/视频/PDF）
- GenerateDrawer — 生成报告 + Stub 填充
- SettingsDrawer — API 配置
- LogsDrawer — 系统日志（SSE）

**路由规划**：
- `/` — 知识图谱首页
- `/entry/:name` — 条目详情页
- `/search` — 搜索页面
- `/settings` — 设置页面

**依据**：
- 保持流畅的单页体验
- Drawers 替代多页面
- 路由支持未来扩展

**brainstorm 参考**：Q2

---

### D3: 数据目录

**决策**：保持现状，按需扩展

**依据**：
- 当前结构已满足需求
- 符合 Karpathy 方法论
- YAGNI 原则

**brainstorm 参考**：Q3

---

### D4: PDF 摄入

**决策**：✅ 需要

**新增工具**：`tools/pdf_to_md.py`
**依赖**：PyMuPDF（已在 requirements.txt）

**依据**：
- 扩展原始资料来源
- 用户明确需求

**brainstorm 参考**：待确认问题 Q1

---

### D5: 视频字幕提取

**决策**：⏸️ Phase 2

**原因**：
- 需要额外依赖（yt-dlp + Whisper）
- 增加复杂度

**brainstorm 参考**：待确认问题 Q2

---

### D6: Git 自动提交

**决策**：可配置开关

**实现**：
```yaml
# config.yaml
compile:
  git_auto_commit: false  # 默认关闭
```

**brainstorm 参考**：待确认问题 Q3

---

### D7: 前端路由

**决策**：✅ 需要多页面路由

**页面规划**：
- `/` — 知识图谱首页
- `/entry/:name` — 条目详情页
- `/search` — 搜索页面
- `/settings` — 设置页面

**brainstorm 参考**：待确认问题 Q4

---

### D8: 搜索引擎

**决策**：MVP 阶段保持 TF-IDF，后续可添加向量搜索

**依据**：
- TF-IDF 已实现，零依赖
- 语义搜索非 MVP 必需

**brainstorm 参考**：Q5

---

## 验收标准

### P0: 核心功能验证

| 验收项 | 标准 |
|--------|------|
| 编译流程 | `python tools/compile_wiki.py --full` 成功执行 |
| 搜索功能 | `python tools/search.py "关键词"` 返回相关结果 |
| 问答功能 | `python tools/ask.py "问题" --save` 返回答案并写入 wiki/answers/ |

### P1: 前端重构

| 验收项 | 标准 |
|--------|------|
| 单页布局 | TopBar + GraphView + Sidebar + StatusBar 渲染正常 |
| Drawers | 4 个 Drawer 可从右侧滑出 |
| Vue Router | 4 个路由可访问 |
| API 集成 | 前端可调用后端 API |

### P2: 工具层增强

| 验收项 | 标准 |
|--------|------|
| chunker.py | 大文件（>50KB）自动分块编译 |
| stub_fill.py | 自动填充 `[[stub]]` 条目 |
| pdf_to_md.py | PDF 文件提取为 Markdown |

---

## 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| LLM API 费用超支 | 高 | 添加 token 预算控制 |
| 大文件编译失败 | 中 | chunker 分块 + 断点续做 |
| 前端重构范围蔓延 | 中 | 严格按优先级执行 |
| PDF 解析质量差 | 低 | 使用 PyMuPDF 成熟方案 |

---

## 时间线

| 阶段 | 内容 | 状态 |
|------|------|------|
| Phase 0 | 核心功能验证 | 待开始 |
| Phase 1 | 前端重构 | 待开始 |
| Phase 2 | 工具层增强 | 待开始 |
| Phase 3 | MCP + 向量搜索 | 未规划 |

---

## 下一步

- [ ] 用户审批本提案
- [ ] 执行 `sdd-ff` 生成实施计划
