---
name: rework-loop
description: Orchestrate the closed-loop art production workflow (compile brief -> generate/obtain asset -> ingest & art-review -> inspect rework_ticket -> recompile and retry) without mutating prior verdicts.
---

# Rework Loop Skill

遵循 [`harness/agents/art-director.md`](../../../harness/agents/art-director.md) 角色契约，以 Agent 编排替代硬编码循环脚本，驱动多轮资产生成与收敛。

## 循环规则
- 默认最大尝试轮数：`max_attempts = 3`（每轮使用独立版本化 `asset_id`，如 `<id>_v01`、`<id>_v02`、`<id>_v03`）。
- **前序 `verdict.json` 严禁覆盖或洗白**，保留完整演化链供后续统计一次通过率。

## 执行步骤（每轮 `attempt = 1 .. max_attempts`）
1. **编译约束**：
   - 执行 `.agents/skills/prompt-compile/SKILL.md`；第 2 轮起必须传入上一轮的 `verdict.json`，把 `rework_ticket` 中的色板纠偏与违规原因注入新 Brief。
2. **产出或导入候选资产**：
   - 通过用户指定工具（或已配置的 MCP / 外部生图工具 / 手动导出文件）生成候选图或 3D 模型。
3. **入库与门禁审查**：
   - 执行 `.agents/skills/art-review/SKILL.md`（`ingest` → 写入 `vlm_review.json` → `check`）。
4. **分支决策**：
   - `overall_status == "pass"`（或可接受的 `warn`）：结束循环，转交 Delivery Steward（`.agents/skills/engine-deliver/SKILL.md`）。
   - `overall_status == "fail"` 且 `attempt < max_attempts`：读取 `verdict.json` 的 `rework_ticket`，进入下一轮。
   - 达到 `max_attempts` 仍未通过：停止自动重试，向用户汇报所有轮次的客观失败证据，由用户决定：手动修图、升级规范版本、或调用 `artharness override` 记录特批。
5. **汇总报告**：
   ```bash
   artharness report --assets-dir assets --format md
   ```
