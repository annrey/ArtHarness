---
name: asset-manage
description: Manage end-to-end art asset lifecycle across film/TV, animation, and game projects — including taxonomy, sequence/shot/asset naming, version lineage, color-script continuity, provenance/license ledgers, and DCC/engine delivery handoff.
---

# Asset Manage Skill（影视 & 游戏通用美术资产管理）

遵循 [`harness/agents/lookdev-supervisor.md`](../../../harness/agents/lookdev-supervisor.md) 与 [`harness/agents/art-director.md`](../../../harness/agents/art-director.md) 角色契约，以纯文本台账 + 确定性内核管理影视、动画与游戏项目的全生命周期美术资产。

## 1. 标准目录与命名规范
- **游戏项目**：`assets/<asset_type>/<prefix>_<name>_v<NN>/`
  - 示例：`assets/ui_icon/ui_jade_seal_v01/`、`assets/character/chr_hero_v02/`、`assets/material/mat_wet_asphalt_v01/`
- **影视 / 动画项目**：`assets/<asset_type>/sq<NN>_sh<NNN>_<stage>_v<NN>/` 或 `assets/<asset_type>/<prefix>_<name>_v<NN>/`
  - 示例：`assets/concept_keyframe/sq01_sh010_kf_v01/`、`assets/storyboard_panel/sq01_sh010_sb_v01/`、`assets/environment_matte/env_rain_alley_matte_v02/`、`assets/character_lookdev/chr_detective_lookdev_v01/`
- 每个资产目录内保持严格一致的最小文件结构：
  - `export/<file>` — 唯一被校验的导出源文件（PNG/JPG/GLB/VRM/TRES）
  - `provenance.json` — 来源、工具、提示词、父级 2D 资产、版权许可状态
  - `vlm_review.json` — 与 `export/<file>` SHA-256 强绑定的四维视觉审查记录
  - `verdict.json` — 内核签发的不可篡改判定与返修单（仅可追加 `human_overrides[]`）

## 2. 影视 / 动画场次与色板连贯性管理
1. 新建场次或系列时，从 [`harness/templates/film-shot-manifest.yaml`](../../../harness/templates/film-shot-manifest.yaml) 派生项目级镜头/资产清单，绑定唯一的 `spec`（如 `noir-rain-film@0.1.0`）与 `color_pipeline`。
2. 若项目使用 ACEScg / Linear 工作流，先按 `color_pipeline.display_transform`（如 `ACES 1.3 Rec.709`）输出显示预览 PNG/JPG 再执行 `artharness ingest` 与 `artharness check`。
3. 每次更新资产必须递增版本号（`v01 -> v02`），保留前序版本目录以追踪返修收敛曲线。

## 3. 批次连贯性与版权台账巡检
1. 批量入库并完成 `.agents/skills/art-review/SKILL.md` 后，运行：
   ```bash
   artharness report --assets-dir assets --format md
   ```
2. 重点核查报告中的三项治理指标：
   - **溯源覆盖率**必须为 `100%`（无 `unknown` 或 `observation_only` 混入交付）；
   - **批次横向一致性（`batch_consistency`）**：若出现 `high_style_variance` 告警，说明同场次或同批次资产的色差/明度离散度过大，需定位离群镜头/资产并退回返修；
   - **2D → 3D 血缘链**：所有 3D LookDev / 角色 / 道具必须绑定过审前置 2D `parent_asset_id`。

## 4. 交付到游戏引擎或影视 DCC
- 游戏引擎：`--engine godot | unity | unreal | threejs`
- 影视 / 动画 DCC：`--engine blender | film_dcc`
- 按 `.agents/skills/engine-deliver/SKILL.md` 执行 `verify-import` → `package-delivery`，输出带隐式 AI 标识与 `verdict.json` 哈希链的交付包。
