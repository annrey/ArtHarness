---
name: art-review
description: Ingest a 2D/3D/Godot-material art asset, perform multimodal visual rubric inspection against style_anchor references to produce hash-bound vlm_review.json, and run deterministic artharness check to issue an immutable verdict.json.
---

# Art Review Skill

遵循 [`harness/agents/gate-auditor.md`](../../../harness/agents/gate-auditor.md) 角色契约，完成资产入库、视觉风格审查与确定性门禁签发。

## 执行步骤
1. **标准入库（建立 `provenance.json`）**：
   - 2D / Godot `.tres` 资产：
     ```bash
     artharness ingest <file_path> --spec harness/styles/<project>.yaml --type <asset_type> --asset-id <id> --tool <tool> --license-status <status>
     ```
   - 3D 资产（`.glb` / `.vrm`，强制校验前置 2D 门禁）：
     ```bash
     artharness ingest <model.glb> --spec harness/styles/<project>.yaml --type <asset_type> --asset-id <id> --tool <tool> --parent-2d assets/<type>/<parent_2d_id> --license-status <status>
     ```
2. **多模态四维视觉审查（针对含 `vlm_rubric` 规则的 2D 资产）**：
   - 读取 `harness/styles/<project>.yaml` 的 `style_dna.directives`（`must` / `must_not`）与所有 `usage == "style_anchor"` 参考图（严禁混入 `observation_only`）。
   - 直接查看候选图（`assets/<type>/<id>/export/<file>`）与锚点图，按 [`harness/schemas/vlm-review.schema.json`](../../../harness/schemas/vlm-review.schema.json) 对以下 4 个维度逐项打分（1–5 分）：
     1. `linework_brush`：线稿粗细、笔触质感与表面渲染腔调是否贴合锚点；
     2. `shape_proportion`：形体语言、剪影张力与头身/结构比例是否一致；
     3. `lighting_mood`：主光方向、色温、明暗层级与情绪氛围是否一致；
     4. `forbidden_motifs`：是否出现 `must_not` 禁忌元素（5 分 = 零违规）。
   - 计算候选文件的精确 SHA-256（与 `provenance.json` 中 `file_sha256` 一致），写出 `assets/<type>/<id>/vlm_review.json`：
     ```json
     {
       "asset_sha256": "<exact sha256 of exported asset file>",
       "harness_ref": "<spec.id>@<spec.version>",
       "reviewer_agent": "gate-auditor",
       "style_anchors_used": ["anchor_id_1"],
       "must_not_violations": 0,
       "overall_style_score": 4.5,
       "dimensions": {
         "linework_brush": { "score": 5, "notes": "笔触与锚点一致" },
         "shape_proportion": { "score": 4, "notes": "主体剪影清晰" },
         "lighting_mood": { "score": 4, "notes": "暖光漫反射自然" },
         "forbidden_motifs": { "score": 5, "notes": "无霓虹/死黑违规" }
       },
       "reasons": [],
       "rework_actions": [],
       "pass": true
     }
     ```
   - 若无法查看图像（如纯离线环境），**不要伪造 `vlm_review.json`**，让内核按 Fail-Closed 标为 `untested`。
3. **运行确定性内核校验（签发不可篡改 `verdict.json`）**：
   ```bash
   artharness check assets/<type>/<id> --spec harness/styles/<project>.yaml
   ```
   - 若需局部重跑特定规则（如仅重测 3D 拓扑与骨骼）：附加 `--rules G-3D-VALID,G-3D-TRI,G-3D-RIG`。
4. **人工特批（仅当确有业务例外时）**：
   - 绝不手工改写 `verdict.json`；必须使用追加命令：
     ```bash
     artharness override assets/<type>/<id>/verdict.json --reviewer "<name>" --decision approve_exception --reason "<audit reason>"
     ```
