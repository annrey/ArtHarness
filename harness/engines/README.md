# ArtHarness 引擎导入门禁模板（P4）

本目录提供三个主流游戏引擎的轻量级参考模板，直接读取资产旁的 `provenance.json`、`verdict.json`（及打包交付生成的 `delivery_receipt.json`），在导入引擎时执行 Fail-Closed 门禁：

- **Godot 4**：`godot/artharness_import_check.gd`（`@tool extends EditorScenePostImport`）
  - 放入项目 `res://addons/artharness/`，在 `.glb` / `.gltf` 导入设置中指定为 Post Import Script；2D 贴图可由导入插件调用 `validate_asset_metadata(source_file)`。
- **Unity**：`unity/ArtHarnessAssetPostprocessor.cs`（`AssetPostprocessor`）
  - 放入项目 `Assets/Editor/`，自动拦截缺少溯源、授权为 `unknown`/`observation_only`、`verdict.json` 未通过（且无 `approve_exception` 特批）的贴图与模型导入。
- **Unreal Engine 5**：`unreal/ue_data_validation.py`（`EditorValidatorBase` + 独立 Python 校验函数）
  - 放入项目 `Content/Python/` 并启用 Python Editor Script Plugin / Data Validation 插件；也可在 CI 中直接调用 `validate_asset_metadata(asset_path)`。

## 一键导出模板与预检命令

```bash
# 导出全部或指定引擎模板
artharness scaffold-engine --engine all --dest ./engine_gates

# 在导入引擎前执行 Fail-Closed 校验
artharness verify-import dist/delivery/files/ui_icon/ui_ok_v01 --engine godot --require-implicit-label

# 为已过审资产打包交付包（写入隐式标识 + delivery-manifest.json + delivery-checklist.md）
artharness package-delivery --assets-dir assets --output-dir dist/delivery --engine godot --spec harness/styles/ink-tactics.yaml
```
