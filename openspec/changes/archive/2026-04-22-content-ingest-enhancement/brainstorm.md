# Brainstorm: 内容摄入增强

> 创建时间：2026-04-22
> 状态：已完成 → proposal.md

---

## 背景分析

### 当前状态

**前端 IngestDrawer.vue**：
- ✅ PDF 上传：已实现（调用 `/api/pdf/upload`）
- ❌ 网页抓取：有 UI 但 `fetchUrls()` 是 TODO
- ❌ 视频字幕：有 UI 但未实现，且用户要求移除

**后端 ingest.py**：
- ✅ `/api/pdf/upload` - PDF 上传转 Markdown
- ✅ `/api/stubs` - Stub 列表
- ✅ `/api/stubs/fill` - Stub 填充
- ✅ `/api/generate` - 内容生成
- ❌ 无网页抓取 API

**tools/clip.py**：
- ✅ `run_clip(url)` - 抓取网页转 Markdown（使用 markitdown）
- ✅ `run_clip_file(path)` - 本地文件转换

### 需求明确

| 需求 | 优先级 | 说明 |
|------|--------|------|
| 网页抓取 API | P0 | 后端新增 `/api/clip` |
| 前端网页抓取 | P0 | IngestDrawer 调用 API |
| 移除视频字幕 | P0 | 删除 Tab 和相关代码 |
| PDF 上传优化 | P1 | 已实现，可保持现状 |

---

## 探索问题

### Q1: 网页抓取 API 设计

**选项 A：简单 URL 参数**
```python
@router.post("/clip")
async def clip_url(url: str = Form(...)):
    """抓取单个 URL"""
    result = run_clip(url)
    return result
```

**选项 B：批量 + 编译**
```python
@router.post("/clip")
async def clip_urls(
    urls: str = Form(...),  # 换行分隔的多个 URL
    compile: bool = Form(True),  # 是否立即编译
):
    """批量抓取 URL，可选编译"""
    ...
```

**推荐**：选项 A（简单优先），批量由前端循环调用

---

### Q2: 文件上传扩展

当前 PDF 上传使用 PyMuPDF，但 clip.py 使用 markitdown。是否统一？

**现状**：
- `/api/pdf/upload` → 调用 `tools/pdf_to_md.py`（PyMuPDF）
- `tools/clip.py` → 使用 `markitdown`

**选项**：
- A：统一使用 markitdown（推荐）
- B：保持双轨（PDF 用 PyMuPDF，网页用 markitdown）

**推荐**：选项 A，markitdown 支持 PDF 和多种格式，减少依赖

---

### Q3: 前端交互优化

**抓取流程**：
```
输入 URL → 点击抓取 → 显示进度 → 显示结果 → 可选编译
```

**UX 设计**：
- 单次抓取：立即反馈
- 批量抓取：逐个处理，显示进度
- 抓取完成后：显示文件名、字符数

---

### Q4: 编译触发时机

抓取完成后是否自动触发编译？

**选项**：
- A：用户手动触发编译
- B：抓取完成自动编译（推荐）
- C：提供选项让用户选择

**推荐**：选项 B，但提供 `auto_compile` 参数

---

## 决策

### D1: 网页抓取 API

**决策**：新增 `/api/clip` 端点

```python
@router.post("/clip")
async def clip_url(url: str = Form(...)):
    """抓取网页 URL 并保存到 raw/articles/"""
    from tools.clip import run_clip
    result = await asyncio.to_thread(run_clip, url)
    return result
```

**理由**：
- 简单直接
- 复用现有 `tools/clip.py`
- 前端可批量调用

---

### D2: 移除视频字幕功能

**决策**：删除视频字幕 Tab

修改内容：
- `IngestDrawer.vue`：删除 `video` Tab
- 删除 `videoUrl`, `subtitleLang`, `fetchVideo()` 相关代码

---

### D3: 统一使用 markitdown

**决策**：PDF 上传也改用 markitdown

修改内容：
- `/api/pdf/upload` 改为调用 `tools/clip.run_clip_file()`
- 可选：删除 `tools/pdf_to_md.py`（或保留兼容）

---

### D4: 前端交互流程

**决策**：抓取完成后显示结果，不自动编译

理由：
- 编译是耗时操作
- 用户可能需要先检查抓取内容
- 编译由专门的编译按钮触发

---

## 实现范围

### In Scope

| 模块 | 工作内容 | 优先级 |
|------|----------|--------|
| backend/ | 新增 `/api/clip` 路由 | P0 |
| backend/ | `/api/pdf/upload` 改用 markitdown | P1 |
| frontend/ | IngestDrawer 实现网页抓取 | P0 |
| frontend/ | 移除视频字幕 Tab | P0 |

### Out of Scope

- 自动编译（可选参数，后续扩展）
- Office 文件上传（markitdown 支持，但非当前需求）
- 批量抓取进度条（前端优化）

---

## 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| markitdown PDF 转换质量 | 中 | 可保留 PyMuPDF 作为备选 |
| 网页抓取超时 | 低 | 设置合理 timeout |
| URL 格式错误 | 低 | 前端校验 + 后端校验 |

---

## 下一步

- [ ] 用户确认以上决策
- [ ] 执行 `sdd-propose` 固化提案
