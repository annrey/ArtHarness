---
name: spec-author
description: Author or update a YAML game art style specification under harness/styles/ and validate it against harness-spec.schema.json. Use when creating a new project style spec, tuning palette/budgets/rules, or bumping a spec version.
---

# Spec Author Skill

遵循 [`harness/agents/art-director.md`](../../../harness/agents/art-director.md) 角色契约，创建或修订 `harness/styles/<project>.yaml`。

## 前置读取
1. 规范 Schema：[`harness/schemas/harness-spec.schema.json`](../../../harness/schemas/harness-spec.schema.json)
2. 参考范例：[`harness/styles/ink-tactics.yaml`](../../../harness/styles/ink-tactics.yaml) 或最接近目标引擎的现有规范（如 `h5game-london-godot.yaml` / `pengame-chiikawa-arena.yaml` / `gaoda-starvalley.yaml`）。

## 执行步骤
1. **定义 Style DNA**：
   - `palette.swatches`：明确主色/结构色/点缀色 HEX、角色与目标占比（60/30/10）。
   - `directives.must` / `directives.must_not`：写可被多模态审查客观验证的条目，避免空泛形容词。
   - `references`：严格区分 `usage: style_anchor`（已授权可作为锚点参考）与 `usage: observation_only`（仅审美观察，严禁喂给生图/VLM）。
2. **定义 Asset Contracts**：
   - 为每类资产（`ui_icon`、`character`、`prop`、`environment`、`material` 等）显式声明尺寸、透明通道、面数上限、贴图上限、PBR/骨骼/材质契约。
3. **声明可执行 Rules**：
   - 仅引用内核支持的提取器（`image_spec_check`、`color_palette_lab`、`luminance_histogram`、`silhouette_check`、`icon_readability`、`style_embedding`、`vlm_rubric`、`gltf_validator`、`gltf_inspect`、`pbr_channel_stats`、`rig_contract_check`、`uv_sanity_check`、`transform_check`、`blender_turntable`、`godot_material_check`、`c2pa_inspect`、`provenance_check`）。
   - 阈值优先引用 `$contract.<key>`，避免魔法数字散落。
4. **版本化约束**：
   - 若修改了既有规范的判定阈值或色板，必须递增 `version`（SemVer），保留历史判定可追溯性。
5. **确定性验证（必须通过）**：
   ```bash
   artharness validate-spec harness/styles/<project>.yaml
   artharness self-check
   ```
