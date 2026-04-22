# Spec: 网页抓取 API + 前端实现

> 功能单元：内容摄入增强 - Phase 0

---

## 功能描述

实现网页 URL 抓取功能，用户可通过前端输入 URL，后端抓取并转换为 Markdown 保存到 raw/articles/。

同时移除不需要的视频字幕功能。

---

## 技术方案

### 后端

**新增 API**：`POST /api/clip`

```python
# backend/app/api/ingest.py

@router.post("/clip")
async def clip_url(url: str = Form(...)):
    """抓取网页 URL 并保存到 raw/articles/"""
    # 校验 URL
    if not url.startswith(('http://', 'https://')):
        raise HTTPException(400, "Invalid URL")

    # 调用 tools/clip.py
    from tools.clip import run_clip
    result = await asyncio.to_thread(run_clip, url)

    if not result["success"]:
        raise HTTPException(500, result.get("error", "Clip failed"))

    return {
        "ok": True,
        "filename": result["filename"],
        "title": result["title"],
        "chars": result["chars"],
        "filepath": result["filepath"],
    }
```

### 前端

**IngestDrawer.vue 修改**：

1. 实现 `fetchUrls()` 调用 `/api/clip`
2. 移除 `video` Tab
3. 删除 `videoUrl`, `subtitleLang`, `fetchVideo()` 相关代码

**tabs 配置简化**：
```typescript
const tabs = [
  { id: 'url', label: '网页URL' },
  { id: 'pdf', label: '上传PDF' },
]
```

---

## 接口契约

### POST /api/clip

**Request**：
```
Content-Type: multipart/form-data
url: string (required)
```

**Response**：
```json
{
  "ok": true,
  "filename": "service_快速开始.md",
  "title": "快速开始",
  "chars": 10700,
  "filepath": "/path/to/raw/articles/service_快速开始.md"
}
```

**Error**：
```json
{
  "detail": "Invalid URL" | "Clip failed: ..."
}
```

---

## 测试用例

### 后端测试

| 用例 | 输入 | 期望输出 |
|------|------|----------|
| 正常抓取 | `url=https://example.com` | `ok: true, filename: ...` |
| 无效 URL | `url=not-a-url` | 400 Error |
| 超时 URL | `url=https://slow-site.com` | 500 Error (timeout) |

### 前端测试

| 用例 | 操作 | 期望结果 |
|------|------|----------|
| 输入 URL 并抓取 | 输入 URL → 点击抓取 | 显示 "抓取成功: xxx.md" |
| 无视频字幕 Tab | 检查 tabs | 只有 "网页URL" 和 "上传PDF" |

---

## 依赖

- `tools/clip.py` - 已实现
- `markitdown` - 已安装
