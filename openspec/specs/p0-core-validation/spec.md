# Spec: P0 核心功能验证

## Context

在开始前端重构和工具层增强之前，需要先验证现有的编译、搜索、问答功能是否正常工作。这是重构的基线验证。

## Requirements

### R1: 编译流程验证

**输入**：`raw/` 目录下的 Markdown 文件

**处理**：
- 读取 `raw/` 目录下的所有 `.md` 文件
- 分块（如有必要）
- 调用 LLM 提取知识条目
- 解析 LLM 返回的 XML
- 写入 `wiki/` 目录

**输出**：
- `wiki/` 目录下生成 `.md` 条目文件
- `.state/processed_files.json` 更新处理状态
- `.state/compile_log.json` 记录编译日志

**验收标准**：
```bash
python tools/compile_wiki.py --full
# 预期：无错误退出，wiki/ 目录生成条目
```

### R2: 搜索功能验证

**输入**：用户查询关键词

**处理**：
- 加载 `wiki/` 目录下的所有条目
- 构建 TF-IDF 索引（中文 bigram + 英文分词）
- 匹配查询关键词
- 按相关性排序

**输出**：
- 返回相关条目列表（标题 + 摘要 + 分数）

**验收标准**：
```bash
python tools/search.py "关键词"
# 预期：返回相关条目列表
```

### R3: 问答功能验证

**输入**：用户问题

**处理**：
- 搜索相关条目作为上下文
- 构建 prompt（模板：`templates/ask.txt`）
- 调用 LLM 生成答案
- 将答案写入 `wiki/answers/` 目录

**输出**：
- LLM 生成的答案
- 新增答案条目文件

**验收标准**：
```bash
python tools/ask.py "你的问题" --save
# 预期：返回答案，wiki/answers/ 目录新增文件
```

## Acceptance Criteria

| AC# | 描述 | 验证方法 |
|-----|------|----------|
| AC1 | 编译流程无错误 | `python tools/compile_wiki.py --full` 成功退出 |
| AC2 | 搜索返回相关结果 | `python tools/search.py "测试"` 返回非空列表 |
| AC3 | 问答生成答案 | `python tools/ask.py "测试问题" --save` 写入答案文件 |

## Dependencies

- LLM API 可用（需配置 API Key）
- `raw/` 目录存在测试数据
- `templates/ask.txt` 存在

## Out of Scope

- 前端集成
- 性能优化
- 大文件分块（P2）
