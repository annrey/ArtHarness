# 低代码 Harness 工程化重构日志

- **日期**：2026-12-28
- **目标**：将 ArtHarness 重构为「极简确定性内核 + 规范 / Agent / Skill 约束编排」的低代码仓库。

## 核心改动

1. **移除重型前端与编排膨胀代码（减少 ~8,800 LOC，代码缩减 > 60%）**：
   - 移除整套 React/Vite/Tailwind 前端（`src/`、`package.json`、`package-lock.json`、`vite.config.ts`、`tsconfig.json`、`index.html`、`metadata.json`）。
   - 移除本地 HTTP 桥接服务（`python/artharness/server.py`）与 `fastapi`/`uvicorn`/`pydantic` 依赖。
   - 移除硬编码多工具适配器与重试循环（`python/artharness/adapters/`、`python/artharness/loop.py`），并将 2D-before-3D 强门禁 `verify_parent_2d_gate` 收敛进 `engine.py`。
   - 将 `extractors/vlm_rubric.py` 从硬编码 Gemini/OpenAI HTTP 客户端重构为与文件 `asset_sha256` 强绑定的 `vlm_review.json` 确定性读取器（由多模态 Agent 通过 `art-review` Skill 审查并写入，过期/缺失严格 Fail-Closed 标为 `untested`）。
2. **建立跨 Agent 规范、角色契约与技能包**：
   - 根目录 [`AGENTS.md`](../AGENTS.md) 与 [`CLAUDE.md`](../CLAUDE.md)：定义五条架构红线与任务路由表。
   - [`harness/agents/`](../harness/agents/)：4 份角色契约（`art-director`、`prompt-compiler`、`gate-auditor`、`delivery-steward`）。
   - [`.agents/skills/`](../.agents/skills/)：6 个跨 Agent 标准技能包（`spec-author`、`prompt-compile`、`art-review`、`rework-loop`、`engine-deliver`、`harness-maintain`）。
3. **新增机械化自检门禁（`artharness self-check`）**：
   - [`python/artharness/governance.py`](../python/artharness/governance.py) 强制校验：低代码红线（≤ 5,500 LOC、零禁止目录、零禁止重依赖）、所有 YAML 风格规范与参考库 Schema、所有 Agent 契约必选章节与 Skill frontmatter。
