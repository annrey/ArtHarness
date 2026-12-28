# 真实三项目实践验证日志（gaoda / PENGAME / H5GAME）

- **日期**：2026-12-28
- **分支**：`feat/real-project-practice`（基于 `fix/universal-ai-hardening`）
- **实践仓库**（仅在临时 scratch 目录只读克隆，**未修改原仓库、未提交任何私有二进制资产**）：
  - `annrey/gaoda`（星谷浮光 · 7 张真实 2D AI 图）
  - `annrey/PENGAME`（喷射萌战 · 程序化导出真实 1.6 MB `lulu.vrm`）
  - `annrey/H5GAME`（伦敦城建切片 · 54 份真实 Godot 4.7 `.tres` 材质）

## 本轮因真实实践触发的 ArtHarness 增强与缺陷修复

1. **一等 `.vrm` 3D 支持**：
   - `gltf_utils.py`、`engine.py`、`credentials.py`、`c2pa_inspect.py`、`delivery.py` 全链路识别 `.vrm`（按 GLB 二进制解析、校验、无损写入隐式标识）。
   - `rig_contract_check.py` 支持 VRM 1.0 `VRMC_vrm` 与 VRM 0.x `VRM` `humanoid.humanBones` 扩展识别。
2. **修复真实 VRM 暴露的骨骼别名误匹配 bug**：
   - 实测 `lulu.vrm` 时发现旧 `_matches_group` 的子串 `endswith` 把 `leftUpperArm` 误匹配为 `right_arm`（`rarm`）、把 `leftUpperLeg` 误匹配为 `right_leg`（`rleg`）。已改为精确/分隔符前缀匹配，重测确认 7 组核心骨骼一一正确映射。
3. **新增 Godot `.tres` 材质提取器 `godot_material_check`**：
   - 解析 `StandardMaterial3D`（`albedo_color`、`roughness`、`metallic`、`diffuse_mode`、`specular_mode`、`emission_enabled`）计算 CIEDE2000 色板偏离与 PBR 异常；`ShaderMaterial` 无 `albedo_color` 时严格 Fail-Closed 标 `untested`。
4. **新增三份真实项目 Harness Spec（纯文本 YAML）**：
   - `harness/styles/gaoda-starvalley.yaml`（14 rules）
   - `harness/styles/pengame-chiikawa-arena.yaml`（11 rules）
   - `harness/styles/h5game-london-godot.yaml`（5 rules）
