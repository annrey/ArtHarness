---
name: engine-deliver
description: Run engine import-gate preflight checks (Godot, Unity, Unreal, Three.js), embed lossless implicit AI disclosure labels and .c2pa.json sidecars, and package compliant assets with delivery-manifest.json.
---

# Engine Deliver Skill

遵循 [`harness/agents/delivery-steward.md`](../../../harness/agents/delivery-steward.md) 角色契约，执行引擎准入校验、隐式标识写入与合规交付打包。

## 执行步骤
1. **（首次接入游戏仓库时）导出引擎门禁模板**：
   ```bash
   artharness scaffold-engine --engine <godot|unity|unreal|all> --dest <target_game_repo>/tools/artharness
   ```
2. **逐资产执行引擎导入预检**：
   ```bash
   artharness verify-import assets/<type>/<id> --engine <godot|unity|unreal|threejs> --spec harness/styles/<project>.yaml
   ```
   - 若存在 `[BLOCK]` 问题（如未通过 `verdict.json`、缺 `provenance.json`、贴图非 POT、GLB/VRM 校验失败），立即拦截并退回 Gate Auditor / Art Director。
3. **单资产无损写入隐式 AI 标识（可选单独测试）**：
   ```bash
   artharness embed-label assets/<type>/<id> --output dist/<file> --producer "<StudioName>"
   ```
   - 核验写入结果：`artharness embed-label dist/<file> --inspect-only`。
4. **打包合规交付包与 `delivery-manifest.json`**：
   ```bash
   artharness package-delivery \
     --assets-dir assets \
     --output-dir dist/delivery \
     --engine <godot|unity|unreal|threejs> \
     --spec harness/styles/<project>.yaml \
     --producer "<StudioName>"
   ```
5. **交付验收**：
   - 确认输出中 `blocked == 0`，且 `dist/delivery/delivery-manifest.json` 记录了完整的 `verdict.json` 哈希链与诚实的 C2PA 状态。
