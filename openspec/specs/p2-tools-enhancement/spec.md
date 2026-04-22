# Spec: P2 工具层增强

## Context

在核心功能验证和前端重构完成后，增强工具层功能：大文件分块、Stub 填充、PDF 摄入。

## Requirements

### R1: chunker.py — 大文件分块

**问题**：大文件（>50KB）直接发送 LLM 会超时或超出 token 限制

**方案**：
- 按段落/标题分块
- 每块独立编译
- 合并结果（去重）

**输入**：Markdown 文件内容

**输出**：分块后的内容列表

**接口**：
```python
def chunk_content(content: str, max_size: int = 50000) -> list[str]:
    """
    将大文件内容分块。

    Args:
        content: 文件内容
        max_size: 每块最大字符数

    Returns:
        分块后的内容列表
    """
    pass
```

**分块策略**：
1. 优先按 `#` 标题分块
2. 无标题时按段落分块
3. 单段落超长时按字数强制分块

### R2: stub_fill.py — Stub 填充

**问题**：编译过程中创建的 `[[stub]]` 条目需要手动填充

**方案**：
- 扫描 `wiki/` 目录下的 stub 条目（内容为空或仅有 `# 标题`）
- 使用 LLM 基于相关条目生成内容
- 写入填充后的内容

**接口**：
```python
def find_stubs(wiki_dir: Path) -> list[Path]:
    """找出所有 stub 条目"""
    pass

def fill_stub(stub_path: Path, context: list[str], llm_client: LLMClient) -> str:
    """
    使用 LLM 填充 stub 条目。

    Args:
        stub_path: stub 文件路径
        context: 相关条目内容列表
        llm_client: LLM 客户端

    Returns:
        生成的条目内容
    """
    pass

def run_stub_fill(wiki_dir: Path = None, dry_run: bool = False) -> dict:
    """
    执行 stub 填充流程。

    Args:
        wiki_dir: wiki 目录路径
        dry_run: 仅预览，不写入

    Returns:
        填充结果统计
    """
    pass
```

### R3: pdf_to_md.py — PDF 摄入

**问题**：当前仅支持 Markdown 原始资料

**方案**：
- 使用 PyMuPDF 提取 PDF 文本
- 转换为 Markdown 格式
- 写入 `raw/` 目录

**接口**：
```python
def extract_text(pdf_path: Path) -> str:
    """
    从 PDF 提取文本。

    Args:
        pdf_path: PDF 文件路径

    Returns:
        提取的文本内容
    """
    pass

def convert_to_markdown(text: str, title: str = None) -> str:
    """
    将文本转换为 Markdown 格式。

    Args:
        text: 原始文本
        title: 可选标题

    Returns:
        Markdown 格式文本
    """
    pass

def run_pdf_to_md(pdf_path: Path, output_dir: Path = None) -> Path:
    """
    执行 PDF 转 Markdown 流程。

    Args:
        pdf_path: PDF 文件路径
        output_dir: 输出目录（默认 raw/）

    Returns:
        生成的 Markdown 文件路径
    """
    pass
```

**Markdown 格式**：
```markdown
# {PDF 标题或文件名}

> 来源: {pdf_filename}
> 提取时间: {timestamp}

## 第 1 页

{页面内容}

## 第 2 页

{页面内容}
```

### R4: 后端 API 扩展

**新增 API**：

| 路由 | 方法 | 功能 |
|------|------|------|
| `/api/pdf/upload` | POST | 上传 PDF 并转换 |
| `/api/stubs` | GET | 获取 stub 列表 |
| `/api/stubs/fill` | POST | 填充 stub |

## Acceptance Criteria

| AC# | 描述 | 验证方法 |
|-----|------|----------|
| AC1 | chunker 分块正确 | 大文件分块后每块 ≤ 50KB |
| AC2 | stub_fill 生成内容 | stub 条目被填充相关内容 |
| AC3 | pdf_to_md 提取正确 | PDF 转换为可读 Markdown |
| AC4 | API 可调用 | 后端新增 API 返回正确响应 |

## Dependencies

- P0 核心功能验证通过
- PyMuPDF 已安装

## Out of Scope

- PDF 图片提取
- PDF 表格识别
- OCR（扫描版 PDF）
