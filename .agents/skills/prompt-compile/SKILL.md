---
name: prompt-compile
description: Compile a YAML Harness Spec (and optional rework ticket from verdict.json) into a schema-valid generation-brief.json and target tool inputs (ComfyUI, Midjourney, Gemini, or 3D handoff for Tripo/Meshy/Hunyuan3D). Use before generating any 2D or 3D game art asset.
---

# Prompt Compile Skill

遵循 [`harness/agents/prompt-compiler.md`](../../../harness/agents/prompt-compiler.md) 角色契约，把声明式风格规范编译为工具无关的生成 Brief 与具体工具输入。

## 前置读取
1. 目标风格规范：`harness/styles/<project>.yaml`
2. Brief Schema：[`harness/schemas/generation-brief.schema.json`](../../../harness/schemas/generation-brief.schema.json)
3. （若目标为 ComfyUI）JSON 模板：[`harness/adapters/comfyui/concept_2d_v1.json`](../../../harness/adapters/comfyui/concept_2d_v1.json)
4. （若为返修轮次）上轮的 `assets/<type>/<asset_id>/verdict.json`

## 执行步骤
1. **抽取规范约束**：
   - 提取 `style_dna.positive_description`、`negative_description`、`directives.must` / `must_not`、`palette.swatches` 与 `asset_contracts.<asset_type>`。
   - **参考图过滤**：仅收集 `usage == "style_anchor"` 的本地路径；严禁将 `observation_only` 写入生成输入。
2. **注入返修单（若存在 `verdict.json`）**：
   - 读取 `rework_ticket.prompt_adjustments` 与 `rework_ticket.suggestions`，将其转化为高优先级正向/负向纠偏条目。
3. **3D 交接前置门禁（若目标为 Tripo / Meshy / Hunyuan3D）**：
   - 必须先核验前置 2D `verdict.json` 的 `overall_status` 为 `pass`/`warn` 或含 `approve_exception` 覆盖记录；不满足则立即中止并汇报阻塞原因。
4. **写出并校验通用中间表示 `generation-brief.json`**：
   - 按 `generation-brief.schema.json` 输出结构化 JSON，并运行确定性校验：
     ```bash
     artharness validate-brief <path/to/generation-brief.json>
     ```
5. **按目标工具翻译最终载荷**：
   - **Midjourney**：输出正向提示词 + `--no` 负向项 + `--ar` 比例 + 授权 `--sref`。
   - **ComfyUI**：基于 `concept_2d_v1.json` 填充正负提示词、宽高、seed，输出可直接导入的 workflow JSON。
   - **Gemini / 通用图像模型**：输出结构化自然语言约束 + 精确色板 HEX + 禁止项清单。
   - **3D 工具**：输出前置 2D 过审主视图路径、面数/贴图/骨骼/轴向预算清单。
