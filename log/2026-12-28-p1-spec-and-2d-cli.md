# 2026-12-28｜P1 规范即代码与 2D 自动校验落地

- 目标：在 P0 基础上推进 `docs/planning-guide.md` P1 阶段，落地 JSON Schema、示例 YAML、`artharness` Python CLI、真实 2D PNG 提取器、`provenance.json` / `verdict.json`、参考库结构化拆分及前端本地磁盘只读/追加覆盖桥接。
- 现状：已完成 P0 并推送分支 `feat/p0-foundation` 创建 [PR #2](https://github.com/annrey/ArtHarness/pull/2)。
- 实施：
  1. JSON Schemas & YAML 规范：新增 `harness/schemas/harness-spec.schema.json`、`provenance.schema.json`、`verdict.schema.json`（Draft 2020-12）及示例规范 `harness/styles/ink-tactics.yaml`（含 CIE Lab 色板、资产契约及 10 条 2D/溯源规则）。
  2. 参考库结构化拆分：保留只读 `docs/art-reference-index.md` 不变；新增 `harness/catalog/catalog.schema.json`（强制 `aesthetic_benchmark` / `observation_only` 的 `usage_boundary` 必须为 `never_ship_asset`）、`tools.yaml`（28 项）与 `references.yaml`（16 项）。
  3. Python `artharness` 包（`pyproject.toml` + `python/artharness/`）：实现 `schemas.py`、`color_science.py`（向量化 CIEDE2000）、9 个提取器（`image_spec_check`、`color_palette_lab`、`luminance_histogram`、`silhouette_check`、`icon_readability`、`style_embedding` 本地描述子缓存、`vlm_rubric` 离线/无密钥待测与 3 票多数表决、`c2pa_inspect`、`provenance_check`）、`engine.py`（漏斗式执行、Fail-Closed 聚合、自动返修单、只追加人工覆盖）、`report.py`（md/json/html 报告与金标集回归评估）、`server.py`（FastAPI 本地 API）与 `cli.py`。
  4. 前端本地磁盘模式桥接：`vite.config.ts` 增加 `/api` 代理至 `127.0.0.1:8765`；新增 `src/utils/localApiClient.ts`（含单元测试 `localApiClient.test.ts`）与 `src/components/project-assets/LocalDiskAssetsPanel.tsx`，并在 `ProjectAssetsView.tsx` 增加「演示台账（P0）」/「本地磁盘台账（P1）」切换。
  5. 文档与忽略规则：更新 `.gitignore` 与 `README.md`。
- 验证：
  - `python3 -m pytest -v python/tests`：10/10 通过（含 Sharma et al. 2005 基准对、真实 PNG 正/负/退化样本、C2PA 块检测、本地风格向量、VLM 3 票分歧降级、CLI 端到端、FastAPI 接口与参考库边界约束）。
  - `artharness validate-spec harness/styles/ink-tactics.yaml`：`VALID: ink-tactics@0.3.0 (10 rules)`。
  - `artharness validate-catalog harness/catalog`：`VALID: references.yaml (16 items)`、`VALID: tools.yaml (28 items)`。
  - 前端 `npm run lint`（`tsc --noEmit`）0 报错；`npm test` 18/18 通过（含新增 `localApiClient.test.ts` 及原 `referenceCatalog.test.ts`）；`npm run build` 产出 `dist/`（781ms）。
- 仍待：收集个人游戏项目 50–100 张 2D 金标图进行阈值校准（目标一致率 ≥ 85%）；可选接入本地 DINOv2/CLIP 权重替代轻量 CIE Lab+边缘描述子；进入 P2 生成闭环（`compile-prompt` 与 ComfyUI/Gemini/Midjourney 适配器）。
