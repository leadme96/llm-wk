# Proposal: 内容摄入增强

> 提案时间：2026-04-22
> 状态：已批准 → tasks.md
> 来源：[brainstorm.md](./brainstorm.md)

---

## 概述

优化内容摄入功能：
- 新增网页抓取 API，实现前端网页 URL 抓取
- 移除视频字幕功能（未实现，用户不需要）
- 统一使用 markitdown 处理 PDF 和网页

---

## 范围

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

## 决策追溯

> 以下决策源自 [brainstorm.md](./brainstorm.md) 探索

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

**依据**：
- ✅ 简单直接
- ✅ 复用现有 `tools/clip.py`（已实现 markitdown 转换）
- ✅ 前端可批量调用

**brainstorm 参考**：Q1

---

### D2: 移除视频字幕功能

**决策**：删除视频字幕 Tab

修改内容：
- `IngestDrawer.vue`：删除 `video` Tab 及相关代码
- 删除 `videoUrl`, `subtitleLang`, `fetchVideo()` 相关代码

**依据**：
- 用户明确不需要此功能
- 功能未实现，移除无破坏性

**brainstorm 参考**：需求明确

---

### D3: 统一使用 markitdown

**决策**：PDF 上传改用 markitdown

修改内容：
- `/api/pdf/upload` 改为调用 `tools/clip.run_clip_file()`
- 保留 `tools/pdf_to_md.py` 作为备选

**依据**：
- ✅ 减少依赖（统一使用 markitdown）
- ✅ markitdown 支持多种格式（PDF、Office 等）

**brainstorm 参考**：Q2

---

### D4: 前端交互流程

**决策**：抓取完成后显示结果，不自动编译

**流程**：
```
输入 URL → 点击抓取 → 显示进度 → 显示结果（文件名、字符数）
```

**依据**：
- 编译是耗时操作
- 用户可能需要先检查抓取内容
- 编译由专门的编译按钮触发

**brainstorm 参考**：Q3, Q4

---

## 验收标准

### P0: 网页抓取

| 验收项 | 标准 |
|--------|------|
| 后端 API | `POST /api/clip?url=...` 返回抓取结果 |
| 前端抓取 | IngestDrawer 可抓取网页 URL |
| 文件保存 | 抓取内容保存到 `raw/articles/` |

### P0: 移除视频字幕

| 验收项 | 标准 |
|--------|------|
| Tab 移除 | IngestDrawer 无视频字幕 Tab |
| 代码清理 | 无 `videoUrl`, `subtitleLang`, `fetchVideo()` |

### P1: PDF 上传优化

| 验收项 | 标准 |
|--------|------|
| markitdown | PDF 上传使用 markitdown 转换 |
| 兼容性 | 转换质量与原 PyMuPDF 相当 |

---

## 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| markitdown PDF 转换质量 | 中 | 保留 PyMuPDF 作为备选 |
| 网页抓取超时 | 低 | 设置合理 timeout（30s） |
| URL 格式错误 | 低 | 前端校验 + 后端校验 |

---

## 时间线

| 阶段 | 内容 | 状态 |
|------|------|------|
| Phase 0 | 后端 `/api/clip` 实现 | 待开始 |
| Phase 1 | 前端网页抓取实现 | 待开始 |
| Phase 2 | 移除视频字幕 Tab | 待开始 |
| Phase 3 | PDF 上传改用 markitdown | 待开始 |

---

## 下一步

- [ ] 用户审批本提案
- [ ] 执行 `sdd-ff` 生成实施计划
