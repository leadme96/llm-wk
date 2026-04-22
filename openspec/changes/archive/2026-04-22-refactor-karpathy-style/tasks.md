# Tasks: 重构为 Karpathy LLM Wiki V2 风格

> 基于 proposal.md + specs/ 生成

---

## Phase 0: 核心功能验证

**Spec**: [specs/p0-core-validation/spec.md](./specs/p0-core-validation/spec.md)

### T0.1: 环境准备
- [x] 确认 Python 依赖已安装（`requirements.txt`）
- [x] 配置 LLM API Key（`config.yaml` 或环境变量）
- [x] 准备测试数据（`raw/` 目录）

### T0.2: 编译流程验证
- [x] 执行 `python tools/compile_wiki.py --full`
- [x] 检查 `wiki/` 目录生成条目
- [x] 检查 `.state/` 状态更新

### T0.3: 搜索功能验证
- [x] 执行 `python tools/search.py "测试关键词"`
- [x] 验证返回结果相关性

### T0.4: 问答功能验证
- [x] 执行 `python tools/ask.py "测试问题" --save`
- [x] 检查 `wiki/answers/` 新增答案文件

**验收标准**：
- [x] AC1: 编译流程无错误
- [x] AC2: 搜索返回相关结果
- [x] AC3: 问答生成答案

---

## Phase 1: 前端重构

**Spec**: [specs/p1-frontend-refactor/spec.md](./specs/p1-frontend-refactor/spec.md)

### T1.1: Vue Router 配置
- [x] 安装 Vue Router
- [x] 配置路由（`/`, `/entry/:name`, `/search`, `/settings`）
- [x] 创建页面组件骨架

### T1.2: Stores 实现
- [x] `useGraphStore` - 图谱数据 + 选中节点
- [x] `useConfigStore` - 配置管理
- [x] `useCompileStore` - 编译状态 + SSE 连接
- [x] `useLogsStore` - 日志缓冲 + SSE 连接

### T1.3: Composables 实现
- [x] `useDrawer` - Drawer 开关状态管理
- [x] `useSSE` - SSE 连接封装
- [x] `useFileUpload` - 文件上传封装

### T1.4: TopBar 增强
- [x] 添加搜索框
- [x] 添加操作按钮（+添加、⚡生成、设置）
- [x] 集成 Drawer 触发

### T1.5: Sidebar 增强
- [x] 支持三种模式：条目详情、搜索结果、问答答案
- [x] 添加 `[[wiki links]]` 点击导航

### T1.6: IngestDrawer 实现
- [x] 创建 Drawer 组件骨架
- [x] 实现 URL Tab（输入框 + 抓取按钮）
- [x] 实现视频 Tab（URL + 字幕选项）
- [x] 实现 PDF Tab（拖拽上传）
- [x] 添加编译进度日志

### T1.7: GenerateDrawer 实现
- [x] 创建 Drawer 组件骨架
- [x] 实现生成类型选择（报告/幻灯片/摘要）
- [x] 实现 Stub 填充功能
- [x] 添加生成进度显示

### T1.8: SettingsDrawer 实现
- [x] 创建 Drawer 组件骨架
- [x] 实现 API 配置表单
- [x] 实现编译设置（Git 自动提交开关）

### T1.9: LogsDrawer 实现
- [x] 创建 Drawer 组件骨架
- [x] 实现日志级别过滤
- [x] 实现 SSE 实时推送

### T1.10: SetupOverlay 实现
- [x] 创建首次配置界面
- [x] 实现 API Key 输入
- [x] 实现连接测试

**验收标准**：
- [x] AC1: 单页布局渲染正常
- [x] AC2: 4 个 Drawer 可滑出
- [x] AC3: 4 个路由可访问
- [ ] AC4: API 集成正常（待后端运行验证）

---

## Phase 2: 工具层增强

**Spec**: [specs/p2-tools-enhancement/spec.md](./specs/p2-tools-enhancement/spec.md)

### T2.1: chunker.py 实现
- [x] 创建 `tools/chunker.py`
- [x] 实现按标题分块
- [x] 实现按段落分块
- [x] 实现按字数强制分块
- [ ] 集成到 `compile_wiki.py`（待后续）

### T2.2: stub_fill.py 实现
- [x] 创建 `tools/stub_fill.py`
- [x] 实现 `find_stubs()` 扫描 stub 条目
- [x] 实现 `fill_stub()` LLM 填充
- [x] 实现 `run_stub_fill()` 完整流程
- [x] 添加 CLI 入口

### T2.3: pdf_to_md.py 实现
- [x] 创建 `tools/pdf_to_md.py`
- [x] 实现 `extract_text()` PDF 文本提取
- [x] 实现 `convert_to_markdown()` 格式转换
- [x] 实现 `run_pdf_to_md()` 完整流程
- [x] 添加 CLI 入口

### T2.4: 后端 API 扩展
- [x] 添加 `/api/pdf/upload` 路由
- [x] 添加 `/api/stubs` 路由
- [x] 添加 `/api/stubs/fill` 路由
- [x] 添加 `/api/generate` 路由

**验收标准**：
- [x] AC1: chunker 分块正确
- [x] AC2: stub_fill 生成内容
- [ ] AC3: pdf_to_md 提取正确（需安装 PyMuPDF）
- [ ] AC4: API 可调用（待后端运行验证）

---

## 依赖关系

```
Phase 0 ──┬──> Phase 1
          │
          └──> Phase 2
```

- Phase 1 和 Phase 2 可并行，但都依赖 Phase 0

---

## 下一步

- [ ] 执行 `sdd-plan` 细化实施计划
- [ ] 或直接执行 `sdd-apply` 开始 TDD 实施
