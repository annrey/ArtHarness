# ArtHarness — Agent & Harness Governance Map

ArtHarness（画枢）是一个**低代码、规范驱动、Agent + Skill 编排**的**影视、动画与游戏**通用美术风格约束与资产管理仓库。

核心分层只有两层：
1. **声明与编排层（Spec + Agent + Skill）**：风格基因、影视色彩管线（ACES/Rec.709）、镜头/资产契约、多工具提示词编译、四维视觉审美审查、返修闭环与仓库演进，全部以纯文本 Markdown / YAML / JSON Schema 表达，由 Agent 按需执行。
2. **极简确定性内核（`python/artharness/`）**：仅保留 LLM 无法可靠计算的客观数学与二进制能力（CIE Lab / CIEDE2000 色差与 60/30/10 角色占比、像素/剪影/明度提取、GLB/glTF 2.0/VRM 1.0 二进制解析、Godot `.tres` 解析、批次横向离散度统计、JSON Schema 校验、Fail-Closed 不可篡改判定、C2PA/隐式标识无损写入、自检门禁）。

---

## 五条不可违背的硬约束（由 `artharness self-check` 机械执行）

1. **低代码红线（Low-Code Budget）**
   - 确定性内核仅存在于 `python/artharness/`，总代码量严格控制在 **≤ 5,500 LOC**。
   - **禁止**引入前端框架（`src/`、`package.json`、`vite.config.ts`）、本地 HTTP 服务（`server.py`、`fastapi`、`uvicorn`）或硬编码的厂商 LLM/生图 SDK（`openai`、`anthropic`、`google-genai`、`torch`、`diffusers`）。
   - **禁止**在 Python 中重新写死提示词模板拼接器（`adapters/`）或硬编码重试循环（`loop.py`）。这类编排必须落在 `.agents/skills/`。
2. **规范即代码（Spec as Code）**
   - 所有色板、镜头语言、色彩管线、禁用元素、资产技术预算与门禁规则必须声明在 `harness/styles/<project>.yaml`，并通过 `harness/schemas/harness-spec.schema.json` 校验。
3. **Fail-Closed 与判定不可篡改（Immutable Verdict）**
   - 缺失实测指标、缺失 `style_anchor` 参考图、缺失或哈希过期的 `vlm_review.json` 一律判为 `untested`，绝不静默放行。
   - `verdict.json` 不可篡改 `overall_status`；人工特批只能通过 `artharness override` 追加到 `human_overrides[]`。
4. **2D 过审后才做 3D（2D-Before-3D Pre-Gate）**
   - 3D 资产入库（`artharness ingest *.glb/*.vrm`）必须提供已通过（`pass`/`warn` 或含 `approve_exception`）的前置 2D 资产目录 `--parent-2d`，否则硬拦截。
5. **Agent 编排，内核验真（Agents Orchestrate, Kernel Verifies）**
   - Agent 负责编译 `generation-brief.json`、调用外部工具、执行四维多模态视觉审查并写入 `vlm_review.json`、管理影视镜头/游戏资产台账与返修循环；内核负责校验 Schema、核对文件 SHA-256 与客观指标，并签发不可篡改的 `verdict.json` 与 `delivery-manifest.json`。

---

## 任务路由表（去哪读、用什么 Skill）

| 你要做的事 | 负责 Agent 契约 | 执行 Skill | 确定性内核命令 |
| --- | --- | --- | --- |
| 新增或修订影视/动画/游戏美术风格规范 YAML | [`harness/agents/art-director.md`](harness/agents/art-director.md) | [`.agents/skills/spec-author/SKILL.md`](.agents/skills/spec-author/SKILL.md) | `artharness validate-spec <spec.yaml>` |
| 管理影视场次/镜头清单、游戏资产目录与批次连贯性 | [`harness/agents/lookdev-supervisor.md`](harness/agents/lookdev-supervisor.md) | [`.agents/skills/asset-manage/SKILL.md`](.agents/skills/asset-manage/SKILL.md) | `artharness report --assets-dir assets` |
| 把规范 + 返修单编译为生成提示词 / Brief / 3D 交接包 | [`harness/agents/prompt-compiler.md`](harness/agents/prompt-compiler.md) | [`.agents/skills/prompt-compile/SKILL.md`](.agents/skills/prompt-compile/SKILL.md) | `artharness validate-brief <brief.json>` |
| 资产入库 + 四维多模态视觉审查 + 客观门禁校验 | [`harness/agents/gate-auditor.md`](harness/agents/gate-auditor.md) | [`.agents/skills/art-review/SKILL.md`](.agents/skills/art-review/SKILL.md) | `artharness ingest` / `artharness check` / `artharness override` |
| 驱动「生成 → 校验 → 返修 → 重生成」闭环 | [`harness/agents/art-director.md`](harness/agents/art-director.md) | [`.agents/skills/rework-loop/SKILL.md`](.agents/skills/rework-loop/SKILL.md) | `artharness check` / `artharness report` |
| 游戏引擎 / 影视 DCC 导入预检 + 隐式标识 + 合规交付 | [`harness/agents/delivery-steward.md`](harness/agents/delivery-steward.md) | [`.agents/skills/engine-deliver/SKILL.md`](.agents/skills/engine-deliver/SKILL.md) | `artharness verify-import` / `embed-label` / `package-delivery` |
| 迭代、重构或扩展 ArtHarness 仓库本身 | [`harness/agents/art-director.md`](harness/agents/art-director.md) | [`.agents/skills/harness-maintain/SKILL.md`](.agents/skills/harness-maintain/SKILL.md) | `artharness self-check` + `pytest` |

---

## 仓库最小目录地图

- `AGENTS.md` / `CLAUDE.md` — 跨 Agent 入口与五条硬约束
- `.agents/skills/` — 7 个标准跨 Agent 技能包（兼容 Antigravity / Codex / Claude Code / Cursor）
- `harness/agents/` — 5 个角色契约（Art Director / LookDev Supervisor / Prompt Compiler / Gate Auditor / Delivery Steward）
- `harness/styles/` — 影视与游戏项目风格规范 YAML（唯一事实源，含 `noir-rain-film`、`ink-tactics`、`gaoda-starvalley`、`pengame-chiikawa-arena`、`h5game-london-godot`）
- `harness/templates/` — 影视场次/镜头资产清单模板（`film-shot-manifest.yaml`）
- `harness/schemas/` — Draft 2020-12 JSON Schemas（含 `vlm-review.schema.json`）
- `harness/catalog/` — 工具与参考图授权边界清单
- `harness/engines/` — Godot / Unity / Unreal 导入门禁脚本模板
- `harness/adapters/comfyui/` — ComfyUI 纯 JSON workflow 模板（数据而非 Python 代码）
- `harness/scripts/blender_turntable.py` — Blender 无头转台渲染脚本
- `python/artharness/` — 极简确定性 Python 内核（仅 5 个轻量依赖）
- `python/tests/` — 内核与自检门禁测试套件

---

## 每次提交前必跑门禁

```bash
artharness self-check
python3 -m pytest -q python/tests
```
