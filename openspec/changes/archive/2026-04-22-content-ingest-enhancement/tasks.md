# Tasks: 内容摄入增强

> 基于 proposal.md + specs/ 生成

---

## Phase 0: 网页抓取 API + 前端实现 ✅

**Spec**: [specs/p0-clip-api/spec.md](./specs/p0-clip-api/spec.md)

### T0.1: 后端 `/api/clip` 实现 ✅
- [x] 在 `backend/app/api/ingest.py` 新增 `clip_url` 路由
- [x] 添加 URL 校验逻辑
- [x] 调用 `tools/clip.run_clip()`
- [x] 错误处理和返回格式

### T0.2: 前端网页抓取实现 ✅
- [x] 修改 `IngestDrawer.vue` 的 `fetchUrls()` 函数
- [x] 调用 `/api/clip` API
- [x] 显示抓取结果（文件名、字符数）
- [x] 错误处理和提示

### T0.3: 移除视频字幕功能 ✅
- [x] 删除 `video` Tab 配置
- [x] 删除 `videoUrl`, `subtitleLang` 状态
- [x] 删除 `fetchVideo()` 函数
- [x] 清理相关模板代码

**验收标准**：✅
- [x] AC1: `POST /api/clip` 返回抓取结果
- [x] AC2: 前端可抓取网页 URL
- [x] AC3: IngestDrawer 无视频字幕 Tab

---

## Phase 1: PDF 上传改用 markitdown ✅

**Spec**: [specs/p1-pdf-markitdown/spec.md](./specs/p1-pdf-markitdown/spec.md)

### T1.1: 后端修改 ✅
- [x] 修改 `upload_pdf()` 函数
- [x] 改用 `tools/clip.run_clip_file()`
- [x] 保持接口兼容

### T1.2: 测试验证
- [ ] 测试 PDF 上传功能
- [ ] 验证中文内容转换质量
- [ ] 对比 PyMuPDF 和 markitdown 结果

**验收标准**：
- [x] AC1: PDF 上传使用 markitdown 转换
- [ ] AC2: 转换质量与原方案相当（待测试验证）

---

## 依赖关系

```
Phase 0 ──> Phase 1 (可选)
```

Phase 0 和 Phase 1 可独立执行。

---

## 下一步

- [ ] 执行 `sdd-plan` 细化实施计划
- [ ] 或直接执行 `sdd-apply` 开始 TDD 实施
