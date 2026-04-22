# SDD Change Template

每个变更放在 `openspec/changes/<change-id>/` 目录下：

```
openspec/changes/<change-id>/
├── brainstorm.md    # 设计探索（可选）
├── proposal.md      # 变更提案
├── spec.md          # 详细规范
├── tasks.md         # 实施计划
└── tasks.json       # 任务状态
```

## 变更流程

1. **brainstorm** — 深度探索设计（`sdd-brainstorm`）
2. **propose** — 固化变更提案（`sdd-propose`）
3. **plan** — 生成实施计划（`sdd-ff` / `sdd-plan`）
4. **apply** — TDD 实施（`sdd-apply`）
5. **review** — 代码审查（`sdd-review-code`）
6. **verify** — 综合验证（`sdd-verify`）
7. **ship** — 归档合并（`sdd-ship`）
