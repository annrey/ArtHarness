# 通用 AI 编排与 Review 加固日志

- **日期**：2026-12-28
- **分支**：`fix/universal-ai-hardening`（基于 `main`）

## 主要改动

1. **标准化 Universal Generation Brief IR（解除特定工具硬编码）**
   - 新增 Draft 2020-12 Schema：[harness/schemas/generation-brief.schema.json](file:///home/antigravity/annrey/ArtHarness/harness/schemas/generation-brief.schema.json) 与 `validate_generation_brief`。
   - `compiler.py` 新增 `build_universal_brief`，`compile_prompt` 与 `artharness compile-prompt --tool` 不再受限于固定枚举（支持 `universal` 或任意自定义工具/Agent 名称），透传开放 `tool_hints` 并输出 `ai_orchestration_prompt`，同时严格排除 `observation_only` 参考图。

2. **ComfyUI / Gemini 自适应升级**
   - ComfyUI `compiler.py` 新增 `_apply_comfyui_loras`：0 LoRA 时自动裁剪 `LoraLoader` 节点 `"2"` 并重连下游引用至 `"1"`（消除真实 ComfyUI 找不到 `"none"` 报错）；多 LoRA 时动态串联 `"2" -> "2_1" -> ...`；`extra_params` 支持动态占位符透传。
   - `ComfyUiAdapter.generate` 支持 `workflow_override` 以直接提交任意 AI 编排的真实工作流并完整记录 `provenance.json`。
   - `GeminiImageAdapter` 支持从 `spec -> env -> default` 解析模型，新增 `_build_gemini_request_payload` 透传开放 `generation_config` 并自动注入 `imageConfig.aspectRatio`。

3. **AI 评审器升级与非阻断早停循环**
   - `vlm_rubric.py` 传入最多 3 张 `style_anchor` 参考图做多图视觉对照（排除 `observation_only`），并支持 OpenAI 兼容 VLM 端点（`ARTHARNESS_VLM_BASE_URL`）。
   - `style_embedding.py` 支持可插拔 `embedding_fn` 与可选 `open_clip` 后端（缺依赖时自动回退并如实记录 `evidence.backend`）。
   - `loop.py` 修复离线模式无意义重跑问题：当无 `failed_rules` 且无 `prompt_adjustments` 时立即早停（`stop_reason = "no_actionable_failures"`），同时保持 `final_status == "untested"` 的 Fail-Closed 语义。

4. **引擎模板、交付严格度、金标归因与 UI 预览**
   - `ArtHarnessAssetPostprocessor.cs` 改为 `JsonUtility` DTO 解析 + SHA-256 哈希链校验 + 读取 `G-3D-TEX` `maxTextureSize`。
   - `artharness_import_check.gd` 补齐 `FileAccess.get_sha256` 与 `delivery_receipt.json` 哈希链校验。
   - `delivery.py` 修复 `strict=False` 空操作（仅放行零失败的 `untested` 为 `warn`，绝不绕过 `fail`/缺溯源/授权不明/哈希篡改），并接入 `artharness package-delivery --strict/--no-strict`。
   - `report.py` 的 `evaluate_gold_set` 新增 `rule_attribution_accuracy`；更新 `harness/gold_set/manifest.example.json` 规则 ID。
   - FastAPI 新增 `GET /api/assets/{asset_id}/preview` 与 `preview_url`；`LocalDiskAssetsPanel.tsx` 默认选项切至 `universal`、支持复制 Universal Brief JSON、展示真实图片预览与 P4 交付就绪徽章。
