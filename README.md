# ArtHarness（画枢）

面向个人与独立团队的 **低代码、规范驱动、Agent + Skill 编排** **影视、动画与游戏**通用美术风格约束与资产管理框架。

> **架构哲学（Harness Engineering）**：把「风格规范、影视色彩管线、镜头/资产台账、提示词编译、四维审美审查与多轮返修」全部上收为纯文本 **YAML Spec + Agent Contracts + Cross-Agent Skills**；Python 代码仅保留 LLM 算不准的**极简确定性内核**（≤ 5,500 LOC，零前端、零 HTTP 服务、仅 5 个轻量依赖），并由 `artharness self-check` 机械守卫低代码红线。

- **框架蓝图与 5 分钟接入清单**：[`docs/framework-blueprint.md`](./docs/framework-blueprint.md)
- **跨 Agent 入口与五条硬约束**：[`AGENTS.md`](./AGENTS.md)（兼 [`CLAUDE.md`](./CLAUDE.md)）
- **Agent 角色契约**：[`harness/agents/`](./harness/agents/)（`art-director` / `lookdev-supervisor` / `prompt-compiler` / `gate-auditor` / `delivery-steward`）
- **标准跨 Agent 技能包**：[`.agents/skills/`](./.agents/skills/)（`spec-author` / `asset-manage` / `prompt-compile` / `art-review` / `rework-loop` / `engine-deliver` / `harness-maintain`）
- **风格规范（Spec as Code）**：[`harness/styles/`](./harness/styles/)（影视 `noir-rain-film`；游戏 `ink-tactics`、`gaoda-starvalley`、`pengame-chiikawa-arena`、`h5game-london-godot`）
- **开箱即用模板**：[`harness/templates/`](./harness/templates/)（`style-spec-starter.yaml`、`film-shot-manifest.yaml`、`game-asset-manifest.yaml`、`vlm-review-example.json`、`gitattributes-art.template`、`report-board.html`）
- **JSON Schema 与 CI 门禁**：[`harness/schemas/`](./harness/schemas/)（含 `vlm-review.schema.json`、`asset-card.schema.json`） · [`.github/workflows/harness-gate.yml`](./.github/workflows/harness-gate.yml)
- **引擎与 DCC 交付目标**：`godot`、`unity`、`unreal`、`threejs`、`blender`、`film_dcc`（[`harness/engines/`](./harness/engines/) · [`harness/scripts/blender_turntable.py`](./harness/scripts/blender_turntable.py)）
- **工具与参考图授权边界库**：[`harness/catalog/tools.yaml`](./harness/catalog/tools.yaml) · [`harness/catalog/references.yaml`](./harness/catalog/references.yaml)
- **规划与参考归档**：[`docs/planning-guide.md`](./docs/planning-guide.md) · [`docs/art-reference-index.md`](./docs/art-reference-index.md)

## 核心原则

1. **低代码内核（Low-Code Deterministic Kernel）**：移除重型 React 前端、本地 FastAPI 服务与硬编码厂商 API 适配器；仅保留客观数学、二进制解析、Schema 校验、无损元数据写入与哈希链。
2. **规范 + Agent + Skill 约束**：提示词编译、多模态视觉审查（写出与文件 SHA-256 强绑定的 `vlm_review.json`）与返修循环全部通过 `.agents/skills/*/SKILL.md` 与 `harness/agents/*.md` 约束执行。
3. **2D 过审后才做 3D**：3D 资产入库（`.glb` / `.vrm`）强制校验前置 2D `verdict.json`（`pass`/`warn` 或含 `approve_exception`），否则硬拦截。
4. **Fail-Closed 与判定不可篡改**：缺失实测指标、缺失锚点参考图、缺失或哈希过期的 `vlm_review.json` 一律判为 `untested`；人工特批只能通过 `artharness override` 追加到 `human_overrides[]`，绝不改写 `overall_status`。
5. **感知均匀色差与合规交付**：统一采用 CIE Lab (D65) / CIEDE2000（`ΔE00`）；交付阶段无损写入 PNG `iTXt` / JPEG `APP11` / GLB `asset.extras` 隐式 AI 标识与 `.c2pa.json` 侧车清单。

## 极简确定性 CLI（Python 3.11+）

仅需 5 个轻量依赖：`pyyaml`、`jsonschema`、`numpy`、`pillow`、`click`。

```bash
pip install -e .

# 0. 仓库低代码与 Spec/Agent/Skill 自检门禁
artharness self-check

# 1. 校验规范、参考库与 Agent 编译的 Generation Brief
artharness validate-spec harness/styles/ink-tactics.yaml
artharness validate-catalog harness/catalog
artharness validate-brief path/to/generation-brief.json

# 2. 2D / Godot .tres / 3D 资产入库与确定性校验（推荐 --rev auto 不可变修订；3D 强制校验 --parent-2d）
artharness ingest path/to/ui_sword.png --spec harness/styles/ink-tactics.yaml --type ui_icon --asset-id ui_sword --rev auto --tool comfyui --stage concept --tag ch01 --license-status owned --check
artharness ingest path/to/chr_hero.glb --spec harness/styles/ink-tactics.yaml --type character --asset-id chr_hero --rev auto --tool tripo --parent-2d assets/character/chr_2d --license-status owned --check
artharness check assets/ui_icon/ui_sword --spec harness/styles/ink-tactics.yaml
artharness history assets/ui_icon/ui_sword
artharness override assets/ui_icon/ui_sword/revisions/r01/verdict.json --reviewer "审校人" --decision approve_exception --reason "临时占位，下版重绘"

# 3. 引擎导入预检、隐式 AI 标识写入与合规打包交付
artharness scaffold-engine --engine all --dest ./engine_gates
artharness verify-import assets/ui_icon/ui_sword --engine godot --spec harness/styles/ink-tactics.yaml
artharness embed-label assets/ui_icon/ui_sword --output dist/ui_sword.labeled.png --producer "ArtHarness"
artharness package-delivery --assets-dir assets --output-dir dist/delivery --engine godot --spec harness/styles/ink-tactics.yaml

# 4. 汇总报告（Markdown / JSON / 零依赖交互式静态 HTML 看板）与金标集回归
artharness report --assets-dir assets --format md
artharness report --assets-dir assets --format html > dist/art-board.html
artharness eval-goldset harness/gold_set/manifest.json --spec harness/styles/ink-tactics.yaml --offline

# 5. 运行完整测试套件
python3 -m pytest -q python/tests
```

## 开源许可（MIT + No Capture License / MITNC-1.1 · 明确排除 Claude）

本项目采用 [**MIT + No Capture License (MITNC-1.1)**](./LICENSE)（`SPDX-License-Identifier: LicenseRef-MITNC-1.1`，Source-Available）：
- 对所有非排除方（个人、独立团队、商业公司）完全免费开放使用、修改、分发与商用（`NC` 指 **No Capture**，而非 Non-Commercial）。
- **明确排除声明**：依据本许可第 2 条，版权方**明确将 Anthropic, PBC、其关联方及 Claude 模型/工具/爬虫/管线列为排除方（Excluded Party）**，禁止其抓取、摄取、训练、微调、蒸馏、评估或使用本仓库及其衍生制品（保留欧盟指令 2019/790 第 4(3) 条文本与数据挖掘权利）；同时不限制其他符合条件的非排除方正常使用与商用。

