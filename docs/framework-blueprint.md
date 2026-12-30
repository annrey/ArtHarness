# ArtHarness 框架蓝图（影视 · 动画 · 游戏通用美术治理）

本文档定义 ArtHarness 作为**低代码、规范驱动、Agent + Skill 编排**美术风格与资产管理框架的完整运行闭环。

## 1. 两层极简架构

```
┌────────────────────────────────────────────────────────────────────┐
│  声明与编排层（纯文本 · 零代码膨胀 · 跨 Agent 通用）                  │
│  • 规范：harness/styles/*.yaml + harness/schemas/*.json             │
│  • 台账模板：harness/templates/{film-shot,game-asset}-manifest.yaml │
│  • 角色契约：harness/agents/*.md（5 个职责边界清晰的 Agent）          │
│  • 技能包：.agents/skills/*/SKILL.md（7 个标准跨 Agent Skills）      │
└───────────────────────────────┬────────────────────────────────────┘
                                │ 调用 & 验真
┌───────────────────────────────▼────────────────────────────────────┐
│  极简确定性内核（python/artharness/ · ≤ 5,500 LOC · 5 轻量依赖）      │
│  • 色彩与像素：CIE Lab / CIEDE2000、60/30/10 角色占比、明度、剪影     │
│  • 3D 与材质：纯 Python GLB/glTF 2.0/VRM 1.0、Godot .tres、转台缓存   │
│  • 门禁与溯源：Fail-Closed、不可篡改 verdict.json、2D→3D 前置门禁     │
│  • 合规与交付：批次横向方差、无损 AI 隐式标识、C2PA 侧车、CI 自检     │
└────────────────────────────────────────────────────────────────────┘
```

## 2. 六阶段端到端生产闭环（影视 & 游戏统一）

| 阶段 | 核心产出 | 负责 Agent | 执行 Skill / 命令 | 机械化拦截条件 |
| --- | --- | --- | --- | --- |
| **0. 建标（Spec）** | `harness/styles/<proj>.yaml` + 授权 `style_anchor` 锚点集 | `art-director` | `spec-author` → `artharness validate-spec` | Schema 校验失败或混入 `observation_only` 锚点 |
| **1. 编译（Compile）** | `generation-brief.json` + 目标工具参数（ComfyUI/MJ/Gemini/3D） | `prompt-compiler` | `prompt-compile` → `artharness validate-brief` | Brief Schema 非法或 3D 交接缺少过审 2D `verdict.json` |
| **2. 入库（Ingest）** | `assets/<type>/<id>/export/*` + `provenance.json` + 场次/资产清单 | `lookdev-supervisor` / `gate-auditor` | `asset-manage` → `artharness ingest` | 3D 资产缺过审 `--parent-2d` 硬拦截；缺溯源/授权字段 |
| **3. 双层验真（Verify）** | 哈希绑定四维 `vlm_review.json` + 不可篡改 `verdict.json` | `gate-auditor` | `art-review` → `artharness check` | ΔE00/60-30-10/明度/面数/骨骼/UV 超标，或 `vlm_review.json` 缺失/哈希过期（Fail-Closed） |
| **4. 返修与校准（Rework）** | `v01 → v02 → v03` 演化链 + 批次离散度报告 + 金标集回归 | `art-director` / `lookdev-supervisor` | `rework-loop` → `artharness report` / `eval-goldset` | 禁止改写旧 `verdict.json`；同批色差 `std > 6.0` 触发 `high_style_variance` |
| **5. 交付（Deliver）** | 带隐式 AI 标识与 `.c2pa.json` 的交付包 + `delivery-manifest.json` | `delivery-steward` | `engine-deliver` → `verify-import` / `package-delivery` | 阻断 `fail` / 未覆盖 `untested` / `unknown` 许可资产进入游戏引擎或影视 DCC |

## 3. 新项目 5 分钟接入清单

1. 复制模板创建风格规范：`cp harness/templates/style-spec-starter.yaml harness/styles/<my_project>.yaml`，填入项目色板（60/30/10）、`color_pipeline`、`asset_contracts` 与 `rules`。
2. 校验规范：`artharness validate-spec harness/styles/<my_project>.yaml`。
3. 准备 3–5 张已授权的 `style_anchor` 锚点图，登记到 `style_dna.references`（严禁混入 `observation_only`）。
4. 复制项目台账模板：
   - 影视 / 动画项目：`harness/templates/film-shot-manifest.yaml`
   - 游戏项目：`harness/templates/game-asset-manifest.yaml`
5. 在目标仓库启用 `.github/workflows/harness-gate.yml` 门禁，确保每次改动自动通过 `artharness self-check` 与 `pytest`。
