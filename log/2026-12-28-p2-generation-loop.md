# 2026-12-28｜P2 生成闭环落地（compile-prompt 与三工具适配器）

- 目标：在 P1 基础上按 `docs/planning-guide.md` 第 8 节与 P2 路线图落地生成前约束编译、ComfyUI / Gemini / Midjourney 适配器、自动返修闭环与批次一次通过率统计。
- 现状：已完成 P0（[PR #2](https://github.com/annrey/ArtHarness/pull/2)）与 P1（[PR #3](https://github.com/annrey/ArtHarness/pull/3)）。
- 实施：
  1. 模板与 Schema：新增 `harness/adapters/comfyui/concept_2d_v1.json` 占位符 workflow 模板；在 `harness/schemas/provenance.schema.json` 补充可选字段（`batch_id`、`attempt_index`、`sref`、`workflow_path`、`rework_adjustments`），完全向后兼容 P1。
  2. 约束编译器与三大适配器（`python/artharness/adapters/`）：
     - `base.py`：`resolve_style_anchors` 仅读取 `usage == "style_anchor"` 参考图并计算 SHA-256，严格排除 `observation_only` 与 `negative_anchor`。
     - `compiler.py`：`compile_prompt` 将 YAML 风格基因、CIE Lab 色板、契约分辨率/透明要求及可选 `rework_adjustments` 编译为 ComfyUI（含 runnable workflow JSON）、Gemini（系统指令 + 参考图）与 Midjourney（可复制提示词 + 手动入库命令）。
     - `comfyui.py`：`ComfyUiAdapter` 提交本地 API、轮询历史、下载 PNG、保存 `source/workflow.json` 与 `provenance.json`（支持注入 mock client）。
     - `gemini.py`：`GeminiImageAdapter` 调用官方 `generateContent` 接口并保存 PNG 与 `provenance.json`（支持注入 mock caller）。
     - `midjourney.py`：`MidjourneyManualAdapter` 仅提供提示词编译与手动导出入库补录溯源（严禁爬取或模拟登录）。
  3. 闭环与统计：`loop.py` 实现“生成 → 校验 → 返修单 → 带修正提示重生成”循环且绝不篡改前序 `verdict.json`；`report.py` 新增 `first_pass_stats`、`by_tool`、`by_batch` 统计并在 Markdown/HTML 中展示一次通过率。
  4. CLI / FastAPI / UI：`cli.py` 新增 `compile-prompt`、`generate`、`ingest-midjourney`；`server.py` 新增 `POST /api/compile-prompt` 与 `GET /api/report`；`localApiClient.ts` 与 `LocalDiskAssetsPanel.tsx` 接入一次通过率显示与可折叠约束编译面板。
- 验证：`python3 -m pytest -v python/tests` 13/13 通过（2.15s）；`artharness validate-spec` 与 `validate-catalog` 全过；`artharness compile-prompt --tool midjourney` 正常输出正向/负面词、`--ar 1:1` 与手动入库命令；`npm run lint` 0 报错；`npm test` 19/19 通过；`npm run build` 正常产出 `dist/`（801ms）。
- 仍待：真实本地 ComfyUI 服务与 Gemini 图像 API key 实机联调；批量生成对照组实验量化一次通过率提升；推进 P3（3D glTF Validator/Inspect 与 Blender 无头转台）。
