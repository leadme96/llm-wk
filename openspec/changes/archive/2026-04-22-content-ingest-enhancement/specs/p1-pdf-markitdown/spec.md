# Spec: PDF 上传改用 markitdown

> 功能单元：内容摄入增强 - Phase 1

---

## 功能描述

将 PDF 上传功能从 PyMuPDF 切换到 markitdown，统一文件转换技术栈。

---

## 技术方案

### 后端修改

**修改 `/api/pdf/upload`**：

```python
# backend/app/api/ingest.py

@router.post("/pdf/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    save_to_raw: bool = Form(True),
):
    """上传 PDF 文件并转换为 Markdown（使用 markitdown）"""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "请上传 PDF 文件")

    # 检查文件大小
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:  # 50MB
        raise HTTPException(400, "文件过大，最大 50MB")

    # 保存临时文件
    temp_dir = ROOT / ".tmp"
    temp_dir.mkdir(exist_ok=True)
    temp_path = temp_dir / file.filename

    try:
        temp_path.write_bytes(content)

        # 改用 markitdown
        from tools.clip import run_clip_file
        result = await asyncio.to_thread(
            run_clip_file,
            str(temp_path),
        )

        if not result["success"]:
            raise HTTPException(400, result.get("error", "转换失败"))

        return {
            "ok": True,
            "filename": result["filename"],
            "title": result["title"],
            "chars": result["chars"],
            "saved_path": result["filepath"],
        }

    except Exception as e:
        logger.error(f"PDF upload failed: {e}")
        raise HTTPException(500, str(e))
    finally:
        if temp_path.exists():
            temp_path.unlink()
```

### 保留备选

`tools/pdf_to_md.py` 保留不删除，作为备选方案。

---

## 接口契约

接口保持不变，内部实现切换。

### POST /api/pdf/upload

**Request**：
```
Content-Type: multipart/form-data
file: binary (PDF file)
save_to_raw: boolean (default: true)
```

**Response**：
```json
{
  "ok": true,
  "filename": "document.md",
  "title": "Document Title",
  "chars": 15000,
  "saved_path": "/path/to/raw/articles/document.md"
}
```

---

## 测试用例

| 用例 | 操作 | 期望结果 |
|------|------|----------|
| 正常 PDF 上传 | 上传 test.pdf | 返回转换结果 |
| 大文件 | 上传 60MB PDF | 400 Error |
| 非 PDF 文件 | 上传 .txt | 400 Error |
| 转换质量 | 上传含中文 PDF | 中文正确显示 |

---

## 依赖

- `markitdown` - 已安装
- `tools/clip.py` - `run_clip_file()` 已实现
