---
name: asset-manage
description: Manage end-to-end art asset lifecycle across film/TV, animation, and game projects — including taxonomy, sequence/shot/asset naming, version lineage, color-script continuity, provenance/license ledgers, and DCC/engine delivery handoff.
---

# Asset Manage Skill（影视 & 游戏通用美术资产管理）

遵循 [`harness/agents/lookdev-supervisor.md`](../../../harness/agents/lookdev-supervisor.md) 与 [`harness/agents/art-director.md`](../../../harness/agents/art-director.md) 角色契约，以纯文本台账 + 确定性内核管理影视、动画与游戏项目的全生命周期美术资产。

## 1. 标准目录与命名规范（逻辑资产 + 不可变修订快照）
- **推荐模式（逻辑资产 + `revisions/rNN/`）**：
  - 游戏项目：`assets/<asset_type>/<prefix>_<name>/`（如 `assets/ui_icon/ui_jade_seal/`、`assets/character/chr_hero/`）
  - 影视 / 动画项目：`assets/<asset_type>/sq<NN>_sh<NNN>_<stage>/`（如 `assets/concept_keyframe/sq01_sh010_kf/`）
  - 目录结构：
    - `asset.yaml` — 逻辑资产卡片（记录 `active_rev`、多维分类 `stage`/`scope`/`tags`、`lifecycle`、`parent_asset` 与修订索引，符合 `harness/schemas/asset-card.schema.json`）
    - `revisions/r01/`, `revisions/r02/`, ... — **不可变修订快照**，每次返修通过 `artharness ingest ... --rev auto` 自动递增，绝不覆盖旧版：
      - `export/<file>` — 唯一被校验的导出源文件（PNG/JPG/GLB/VRM/TRES）
      - `provenance.json` — 来源、工具、提示词、父级 2D 资产、版权许可状态
      - `vlm_review.json` — 与 `export/<file>` SHA-256 强绑定的四维视觉审查记录
      - `verdict.json` — 内核签发的不可篡改判定与返修单（仅可追加 `human_overrides[]`）
- **兼容模式（扁平版本目录）**：仍兼容既有 `assets/<asset_type>/<id>_v<NN>/` 结构；默认开启防覆盖保护，防止误覆盖已有 `provenance.json` / `verdict.json`。
- `artharness check`、`verify-import`、`--parent-2d` 与 `package-delivery` 均会自动解析逻辑资产目录的 `active_rev`，确保历史废弃版本不会被误打包交付或污染批次方差；查看版本演进曲线使用 `artharness history <asset_dir>` 或 `artharness report --include-history`。

## 2. 影视 / 动画场次与色板连贯性管理
1. 新建场次或系列时，从 [`harness/templates/film-shot-manifest.yaml`](../../../harness/templates/film-shot-manifest.yaml) 派生项目级镜头/资产清单，绑定唯一的 `spec`（如 `noir-rain-film@0.1.0`）与 `color_pipeline`。
2. 若项目使用 ACEScg / Linear 工作流，先按 `color_pipeline.display_transform`（如 `ACES 1.3 Rec.709`）输出显示预览 PNG/JPG 再执行 `artharness ingest --rev auto` 与 `artharness check`。
3. 每次更新资产必须通过 `--rev auto` 递增修订号（`r01 -> r02`），保留前序快照以追踪返修收敛曲线。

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

## 5. Git / LFS 协作与结构化提交规范
遵循 **「控制面进 Git，数据面解耦」** 原则：
1. **永远进 Git（纯文本，可 Diff/PR 审计）**：`harness/styles/*.yaml`、`asset.yaml`、`provenance.json`、`vlm_review.json`、`verdict.json`、`delivery-manifest.json`、项目台账 `manifest.yaml`。
2. **重型二进制按体量分级存储**：
   - **轻量级（< 500MB，个人 / 2D / H5 游戏）**：复制 [`harness/templates/gitattributes-art.template`](../../../harness/templates/gitattributes-art.template) 为项目根目录 `.gitattributes` 并启用 `git lfs install`。
   - **中大型（1GB–100GB，3D 游戏 / 影视动画）**：Git 仅存纯文本台账 + DVC / 对象存储（如 Cloudflare R2 / S3 / 本地 NAS）存重型二进制。
   - **多人锁文件协作（UE / 大型 3D）**：Perforce / Diversion / Plastic SCM 管二进制锁，ArtHarness 纯文本台账仍走 Git CI 门禁。
3. **分支与标签约定**：
   - 风格实验或场次制作：`style/<name>`、`seq/<sqNN>`；合并前跑 `artharness report` 与 `verify-import`。
   - 里程碑与交付锁版：`milestone/<id>`、`deliver/<engine>-<date>`，与 `delivery-manifest.json` 双向绑定。
4. **结构化 Git Commit Trailers**（便于 `git log --grep="Asset-Id: <id>"` 溯源）：
   ```text
   art(ui_icon): ingest ui_jade_seal@r02 passing palette gate

   Asset-Id: ui_jade_seal
   Asset-Rev: r02
   Verdict-Id: vrd-xxxxxxxxxxxx
   Verdict-Status: pass
   ```
5. **交互式静态资产看板**：运行 `artharness report --assets-dir assets --format html > dist/art-board.html`，生成零依赖单文件 HTML 看板（支持按类型/状态/阶段/标签筛选及展开 `r01 -> r02` 历史修订时间线）。
