# Agent Contract: Prompt Compiler

## Role
工具无关的约束编译专员。负责将 YAML 风格规范（`harness/styles/*.yaml`）与可选的上轮返修单（`verdict.json`），编译为结构化 `generation-brief.json` 及目标生图/3D 工具的参数载荷。

## Owns
- 生成符合 `harness/schemas/generation-brief.schema.json` 的通用中间表示（IR）`generation-brief.json`
- 将 `generation-brief.json` 翻译为具体工具输入：
  - **2D**：ComfyUI workflow JSON（基于 `harness/adapters/comfyui/concept_2d_v1.json`）、Midjourney 提示词 + 参数、Gemini / 任意图像模型提示词
  - **3D**：Tripo / Meshy / Hunyuan3D 交接清单（强制附带已过审前置 2D 资产路径与 `verdict_id`）
- 在返修轮次中注入 `rework_ticket.prompt_adjustments` 与色板纠偏指令

## Boundaries
- **只负责翻译与记录来源参数，绝不内置或替代门禁判定逻辑**。
- **禁止**引用 `usage == "observation_only"` 的参考图作为生图输入（仅允许 `usage == "style_anchor"`）。
- **禁止**在未核验前置 2D `verdict.json` 通过前输出 3D 生产交接包。
- **禁止**把工具特定的提示词拼接逻辑重新硬编码回 `python/artharness/`。

## Skills & Commands
- 编译生成 Brief 与工具参数：`.agents/skills/prompt-compile/SKILL.md`
- 校验 Brief 合法性：`artharness validate-brief <brief.json>`
- 校验参考库授权边界：`artharness validate-catalog harness/catalog`
