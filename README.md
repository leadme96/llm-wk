# LLM-WK — Agent 结构化知识层

> 基于 Karpathy LLM Wiki 方法论，为 Agent 系统构建结构化知识层
> 技术栈：FastAPI + Vue 3 + TypeScript + Anthropic Claude SDK

---

## 核心理念

灵感来自 [Andrej Karpathy](https://karpathy.ai) 提倡的 **"LLM 知识外脑"** 概念：

```
原始资料（PDF / 网页 / 视频 / 笔记）
        ↓  LLM 编译
结构化知识层（Markdown 条目 + [[双向链接]]）
        ↓  TF-IDF / LLM 语义搜索
问答 → 答案回流 → 知识层持续生长
        ↓
Agent 系统调用（MCP / API）
```

### 核心原则

| 原则 | 说明 |
|------|------|
| **知识外脑** | 知识不仅要记录，更要可搜索、可追问、可互相关联 |
| **答案回流** | 每次问答的答案写回知识库，越用越智能 |
| **双向链接** | `[[概念]]` 形成知识图谱，支持图谱可视化 |
| **LLM 研究员** | 提取概念、建立关联、去重合并，不只是存储 |
| **Agent 就绪** | 知识层作为 Agent 的结构化记忆，支持 MCP 协议 |

---

## 架构设计

### 扁平化架构（Karpathy LLM Wiki V2 方法论）

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  ┌─────────────────┐  ┌─────────────────┐                   │
│  │   Vue 3 + TS    │  │   REST API      │                   │
│  │   (前端 SPA)     │  │   (FastAPI)     │                   │
│  └─────────────────┘  └─────────────────┘                   │
├─────────────────────────────────────────────────────────────┤
│                    Tools Layer (CLI + API)                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ compile  │ │   ask    │ │  search  │ │ llm_     │       │
│  │ _wiki.py │ │   .py    │ │   .py    │ │ client.py│       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                    ↓ 可独立 CLI 使用 ↓                       │
├─────────────────────────────────────────────────────────────┤
│                    Data Layer                                │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │   raw/   │ │  wiki/   │ │templates/│ │  .state/ │       │
│  │ 原始资料  │ │ 知识条目  │ │LLM 模板  │ │ 编译状态  │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
└─────────────────────────────────────────────────────────────┘

特点：tools/ 层可独立运行 CLI，也可被 API 调用
```

### 数据流转

```
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│  Input  │───▶│  Raw    │───▶│  Wiki   │───▶│  Agent  │
│  Layer  │    │  Layer  │    │  Layer  │    │  Layer  │
└─────────┘    └─────────┘    └─────────┘    └─────────┘
     │              │              │              │
     ▼              ▼              ▼              ▼
  PDF/URL     Markdown        [[Links]]      MCP/API
  Video/Note  Documents      Knowledge      Integration
              (待编译)         Graph          Layer
```

---

## 目录结构

```
llm-wk/
├── raw/                        # 原始输入资料
│   ├── articles/              # 网页文章
│   ├── papers/                # 论文（.md 或 .pdf）
│   ├── repos/                 # 代码仓库笔记
│   └── media-notes/           # 视频/播客字幕
│
├── wiki/                       # 编译后的结构化知识层
│   ├── INDEX.md               # 自动生成的条目索引
│   ├── *.md                   # wiki 条目（概念名.md）
│   ├── answers/               # 问答记录（答案回流）
│   └── slides/                # 生成的 Marp 幻灯片
│
├── templates/                  # LLM Prompt 模板
│   ├── compile.txt            # 编译 prompt
│   ├── ask.txt                # 问答 prompt
│   └── merge.txt              # 合并 prompt
│
├── .state/                     # 编译状态（hash 缓存）
│   ├── checkpoints.json
│   ├── processed_files.json
│   └── compile_log.json
│
├── tools/                      # CLI 工具（核心）
│   ├── __init__.py
│   ├── compile_wiki.py        # 编译引擎：raw/ → wiki/
│   ├── ask.py                 # 问答工具：搜索 + LLM
│   ├── search.py              # TF-IDF 搜索引擎
│   ├── llm_client.py          # LLM API 封装
│   ├── state.py               # 状态管理
│   └── parser.py              # XML 解析器
│
├── backend/                    # FastAPI 后端
│   ├── app/
│   │   ├── main.py            # 入口
│   │   ├── config.py          # 配置管理
│   │   └── api/               # API 路由（调用 tools/）
│   │       ├── config.py
│   │       ├── wiki.py
│   │       ├── query.py
│   │       ├── compile.py
│   │       └── logs.py
│   ├── tests/
│   ├── requirements.txt
│   └── pyproject.toml
│
├── frontend/                   # Vue 3 前端
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.vue
│   │   ├── api/               # API 客户端
│   │   ├── components/        # Vue 组件
│   │   ├── composables/       # 组合式函数
│   │   ├── stores/            # Pinia 状态管理
│   │   ├── styles/            # 样式
│   │   └── types/             # TypeScript 类型
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
│
├── config.yaml                 # 全局配置
├── .gitignore
└── README.md
```

---

## 核心功能模块

### 1. 数据摄入层（Ingest）

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   PDF       │     │    Web      │     │   Video     │
│   提取      │     │    抓取     │     │   字幕      │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           ▼
                   ┌─────────────┐
                   │   Normalized │
                   │   Markdown   │
                   │   + YAML     │
                   │   Frontmatter│
                   └─────────────┘
                           │
                           ▼
                   ┌─────────────┐
                   │    raw/     │
                   │   目录存储   │
                   └─────────────┘
```

**功能**：
- PDF 提取 → Markdown（PyMuPDF）
- 网页抓取 → Markdown（urllib + html.parser）
- 视频字幕 → Markdown（yt-dlp / Whisper）
- 手动笔记模板生成

### 2. 编译引擎（Compile）

```
┌──────────────────────────────────────────────────────────┐
│                    编译主流程                              │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  raw/*.md  ──▶  [分块器]  ──▶  [LLM 提取]  ──▶  wiki/*.md │
│                   │               │                      │
│                   ▼               ▼                      │
│              chunker.py      XML Parser                  │
│            (>50KB 分段)     <wiki_entry>                 │
│                                                           │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ LLM Prompt (compile.txt)                             │ │
│  │                                                      │ │
│  │ <raw_content> {content} </raw_content>              │ │
│  │ <current_index> {index} </current_index>            │ │
│  │ <related_entries> {related} </related_entries>      │ │
│  │                                                      │ │
│  │ 任务：分析原始资料，为每个核心概念生成 wiki 条目       │ │
│  │                                                      │ │
│  │ 输出：<wiki_entry>...</wiki_entry>                  │ │
│  └─────────────────────────────────────────────────────┘ │
│                                                           │
│  多 chunk ──▶ [LLM 合并] ──▶ 最终条目                     │
│                                                           │
└──────────────────────────────────────────────────────────┘
```

**功能**：
- 增量编译（只处理新增/修改文件）
- 智能分块（大文件自动分段）
- LLM 概念提取
- 同名条目智能合并
- 费用预算控制

### 3. 知识图谱引擎（Knowledge Graph）

```
┌─────────────────────────────────────────────────────────┐
│                   知识图谱模型                            │
├─────────────────────────────────────────────────────────┤
│                                                          │
│   Entry (条目)                                           │
│   ├── filename: str                                      │
│   ├── title: str                                         │
│   ├── content: str                                       │
│   ├── frontmatter: dict                                  │
│   │   ├── related_concepts: list[str]                   │
│   │   ├── sources: list[str]                            │
│   │   └── last_updated: date                            │
│   ├── links: list[str]       # [[概念]] 出链            │
│   └── backlinks: list[str]   # 反向引用                 │
│                                                          │
│   Graph (图谱)                                           │
│   ├── nodes: list[Node]                                  │
│   │   └── {id, label, type, description, cited_count}   │
│   └── edges: list[Edge]                                  │
│       └── {source, target}                               │
│                                                          │
│   Link Resolution (链接解析)                             │
│   ├── [[概念名]] → 条目.md                               │
│   ├── 断链检测 → stub 条目创建                          │
│   └── 图谱遍历 → 相关条目发现                           │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

### 4. 搜索与问答（Query）

```
┌─────────────────────────────────────────────────────────┐
│                     搜索架构                             │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  短查询 (≤15字)          长查询 (>15字)                  │
│       │                       │                         │
│       ▼                       ▼                         │
│  ┌─────────────┐        ┌─────────────┐                 │
│  │   TF-IDF    │        │    LLM      │                 │
│  │   搜索      │        │   语义搜索   │                 │
│  │             │        │             │                 │
│  │ • 中文 bigram│        │ • 跨语言    │                 │
│  │ • 英文分词   │        │ • 近义词    │                 │
│  │ • 权重:     │        │ • 深度理解   │                 │
│  │   标题 x3   │        │             │                 │
│  │   元数据 x2 │        └─────────────┘                 │
│  │   正文 x1   │                │                       │
│  └─────────────┘                │                       │
│       │                         │                       │
│       └────────────┬────────────┘                       │
│                    ▼                                    │
│             ┌─────────────┐                             │
│             │   问答引擎   │                             │
│             │             │                             │
│             │ 1. 检索 top-5 相关条目                    │
│             │ 2. 构造上下文 prompt                      │
│             │ 3. LLM 生成回答                           │
│             │ 4. 答案回流 wiki/answers/                 │
│             └─────────────┘                             │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

### 5. Agent 集成层（MCP）

```
┌─────────────────────────────────────────────────────────┐
│                  MCP 协议接口                            │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Resources (资源)                                        │
│  ├── wiki://entry/{name}     # 获取条目内容             │
│  ├── wiki://graph            # 获取知识图谱             │
│  └── wiki://search?q={query} # 搜索条目                 │
│                                                          │
│  Tools (工具)                                            │
│  ├── wiki_search            # TF-IDF 搜索               │
│  ├── wiki_ask               # 问答（支持答案回流）       │
│  ├── wiki_compile           # 触发编译                  │
│  └── wiki_generate          # 生成报告/幻灯片           │
│                                                          │
│  Prompts (提示词模板)                                    │
│  ├── wiki_explore           # 探索知识库                │
│  └── wiki_summarize         # 总结主题                  │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

---

## 技术选型

### 后端（FastAPI）

| 组件 | 技术选型 | 说明 |
|------|----------|------|
| Web 框架 | FastAPI | 高性能异步 API |
| 配置管理 | Pydantic Settings | 类型安全配置 |
| LLM SDK | Anthropic Python SDK | Claude API 调用 |
| PDF 处理 | PyMuPDF | 文本提取 |
| CLI | Click + Rich | 命令行工具 |
| 搜索 | 自研 TF-IDF | 零依赖，中文 bigram |

### 前端（Vue 3）

| 组件 | 技术选型 | 说明 |
|------|----------|------|
| 框架 | Vue 3 + TypeScript | 组合式 API |
| 构建 | Vite | 快速构建 |
| 状态管理 | Pinia | Vue 3 官方推荐 |
| 图谱可视化 | D3.js / Force Graph | 知识图谱渲染 |
| Markdown | marked.js | 条目渲染 |
| HTTP | Axios / Fetch | API 调用 |

---

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- pnpm / npm

### 安装

```bash
# 克隆项目
git clone <repo-url> llm-wk && cd llm-wk

# 后端安装
cd backend
pip install -r requirements.txt

# 前端安装
cd ../frontend
pnpm install

# 配置 API Key
export ANTHROPIC_API_KEY=sk-ant-...
```

### 启动开发服务器

```bash
# 后端
cd backend
uvicorn app.main:app --reload --port 8000

# 前端
cd frontend
pnpm dev
```

### 使用 Makefile

```bash
# 开发服务
make dev               # 启动前后端开发服务器
make backend           # 启动后端 (端口 8000)
make frontend          # 启动前端

# 生产部署
make build             # 打包前端到 backend/app/static
make serve             # 启动生产服务 (后端代理静态文件)

# 常用命令
make init              # 初始化目录结构
make clip URL=<url>    # 抓取网页
make compile           # 编译成 wiki
make search Q=<query>  # TF-IDF 搜索
make ask Q=<question>  # 问答
make install           # 安装所有依赖
```

---

## 配置说明

`config.yaml` 配置示例：

```yaml
api_key: ""              # Anthropic API Key
base_url: ""             # 中转 API 地址（可选）

llm:
  model: "claude-sonnet-4-6"
  max_tokens: 4096
  retry_count: 3
  retry_delay_base: 2

  # 按工具选模型（成本优化）
  model_by_tool:
    search: "claude-haiku-4-5-20251001"
    stub_fill: "claude-haiku-4-5-20251001"
    explore: "claude-haiku-4-5-20251001"

  # 定价（美元/百万 token）
  pricing:
    claude-sonnet-4-6:
      input: 9.0
      output: 45.0
    claude-haiku-4-5-20251001:
      input: 3.0
      output: 15.0

compile:
  max_file_size_kb: 50     # 超出则自动分段
  budget_limit_usd: 5.0    # 单次编译费用上限
  git_auto_commit: false

wiki:
  language: "zh"
  min_entry_length: 100

paths:
  raw: "raw"
  wiki: "wiki"
  state: ".state"
  templates: "templates"
```

---

## Wiki 条目格式

每个 wiki 条目是一个 Markdown 文件：

```markdown
---
related_concepts: [概念A, 概念B]
sources: [raw/articles/原始文件名.md]
last_updated: 2026-04-21
---

## 定义

3-5 句简洁定义。

## 关键要点

- 要点1
- 要点2

## 详细说明

展开阐述...

## 关联概念

- [[概念A]] — 关系说明
- [[概念B]] — 关系说明

## 来源

- raw/articles/原始文件名.md
```

---

## 与 Obsidian 配合

`wiki/` 目录可直接在 Obsidian 中打开：

- `[[双向链接]]` 自动渲染为图谱节点
- `wiki/slides/` 中的幻灯片可用 [Marp 插件](https://github.com/samuele-cozzi/obsidian-marp-slides) 预览

---

## 费用估算

| 操作 | 约花费 |
|------|--------|
| 编译 1 篇文章（~2000字） | ~$0.05 |
| 编译 10 篇文章 | ~$0.30–0.80 |
| 一次问答 | ~$0.01–0.03 |
| 生成报告/幻灯片 | ~$0.03–0.08 |

通过 `config.yaml` 的 `compile.budget_limit_usd` 设置单次上限，超出自动中止。

---

## 开发路线

### Phase 1: 项目脚手架
- [ ] 后端项目结构
- [ ] 前端项目结构
- [ ] 配置管理
- [ ] LLM Client 封装

### Phase 2: 数据摄入层
- [ ] PDF 提取工具
- [ ] 网页抓取工具
- [ ] 视频字幕提取
- [ ] 手动笔记模板

### Phase 3: 编译引擎
- [ ] 编译主流程
- [ ] XML 解析器
- [ ] 文件分块器
- [ ] 增量编译
- [ ] 条目合并

### Phase 4: 知识图谱
- [ ] 图谱 API
- [ ] TF-IDF 搜索
- [ ] 问答引擎
- [ ] 答案回流

### Phase 5: 前端界面
- [ ] 知识图谱可视化
- [ ] 条目详情页
- [ ] 搜索界面
- [ ] 摄入面板

### Phase 6: Agent 集成
- [ ] MCP 协议实现
- [ ] Agent SDK 集成

---

## 参考

- [Andrej Karpathy's Blog](https://karpathy.ai)
- [Anthropic API Documentation](https://docs.anthropic.com)
- [Model Context Protocol (MCP)](https://modelcontextprotocol.io)
- [FastAPI Documentation](https://fastapi.tiangolo.com)
- [Vue 3 Documentation](https://vuejs.org)

---

## License

MIT
