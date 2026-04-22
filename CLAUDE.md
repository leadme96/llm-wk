<!-- principles-version: 1.0 -->

# LLM Wiki — CLAUDE.md

> 基于 Karpathy LLM Wiki V2 方法论的知识库系统

## 项目架构

```
llm-wk/
├── tools/          # CLI 工具（核心层，可独立运行）
├── backend/        # FastAPI（调用 tools/）
├── frontend/       # Vue 3 前端
├── raw/            # 原始资料
├── wiki/           # 知识条目
├── templates/      # LLM prompt 模板
├── .state/         # 编译状态
└── openspec/       # SDD 工作流
```

## AI Behavior Principles

> **强制但有 override**：用户可显式 `ignore <原则名>` 绕过。

### 1. Think Before Coding
**解决**：错误假设、隐藏困惑、缺少权衡

**行为要求**：
- 遇到不确定点时，**必须提问确认**，而非假设
- 输出 `[Thinking...]` 标记，显式声明思考过程
- 如存在多种理解，呈现所有选项让用户选择
- 如发现更简单的方案，主动提出

### 2. Simplicity First
**解决**：过度复杂、臃肿抽象

**行为要求**：
- 只实现被请求的功能，不添加「未来可能需要」的特性
- 单次使用的代码不创建抽象层
- 不添加未被请求的「灵活性」或「可配置性」

**自检问题**：
- 200 行能否变成 50 行？

### 3. Surgical Changes
**解决**：无关编辑、触碰不应碰的代码

**行为要求**：
- 只修改与任务直接相关的代码
- 不「顺便」改进相邻代码、注释或格式
- 匹配现有代码风格，即使你不会这样写

### 4. Goal-Driven Execution
**解决**：通过测试优先、可验证的成功标准

**行为要求**：
- 将命令式任务转换为可验证目标
- 多步骤任务输出简要计划 + 验证检查点

## 代码风格

### Python (tools/ & backend/)

```python
# CLI 工具：独立脚本 + 函数式 API
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def run_xxx(...) -> dict:
    """执行核心逻辑，返回结果字典。"""
    ...

# API 路由：简洁，调用 tools/
@router.get("/xxx")
async def get_xxx():
    from tools.xxx import run_xxx
    result = await asyncio.to_thread(run_xxx)
    return result
```

### Vue 3 (frontend/)

```vue
<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useStore } from '@/stores'

const store = useStore()
const state = ref<Type>(initial)

onMounted(async () => {
  await store.load()
})
</script>
```

## SDD Workflow

使用 SDD 工作流进行开发：

| Action | 用途 |
|--------|------|
| `sdd-brainstorm` | 深度探索设计 |
| `sdd-propose` | 创建变更提案 |
| `sdd-ff` | 快进生成规划文档 |
| `sdd-plan` | 细化实施计划 |
| `sdd-apply` | TDD 实施 |
| `sdd-review-code` | 代码审查 |
| `sdd-ship` | 归档合并 |

## 常用命令

```bash
# 后端
cd backend && uvicorn app.main:app --reload --port 8000

# 前端
cd frontend && pnpm dev

# CLI 工具
python tools/compile_wiki.py --full
python tools/ask.py "你的问题" --save
python tools/search.py "关键词"
```
