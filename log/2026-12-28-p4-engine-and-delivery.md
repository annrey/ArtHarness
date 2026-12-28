# P4｜引擎接入与合规交付落地日志

- **日期**：2026-12-28
- **分支**：`feat/p4-engine-and-delivery`（基于 `feat/p3-3d-pipeline`）
- **依据**：`docs/planning-guide.md` 第 7、10（P4）、13 节

## 主要改动

1. **交付清单 Schema（`harness/schemas/delivery-manifest.schema.json`）**
   - Draft 2020-12 Schema 定义 `delivery-manifest.json` 结构：`summary`、`deliverable_assets[]`（含 `source_sha256`、`delivered_sha256`、`implicit_label_status`、`c2pa_signing_mode`）、`blocked_assets[]`、`compliance_checklist[]`。
   - `python/artharness/schemas.py` 新增 `validate_delivery_manifest`。

2. **隐式 AI 标识与 C2PA 侧车清单（`python/artharness/credentials.py` + `c2pa_inspect.py`）**
   - `build_implicit_label_payload`：同时对齐国内《人工智能生成合成内容标识办法》（2025-09-01）`AIGC` 字段与欧盟 AI Act 第 50 条机器可读溯源摘要（`c2pa_artharness`）。
   - `embed_implicit_label`：支持 **PNG**（`iTXt`，无损保留像素）、**JPEG**（`APP11` 无损插入，不重压缩）、**GLB / glTF**（`asset.extras`，保留 BIN chunk 原样并按 4 字节对齐）；同时生成 `.c2pa.json` 侧车清单。无受信任签名证书时诚实标注 `c2pa_signing_mode: "unsigned_metadata_embed"`，绝不伪造加密签名。
   - `read_embedded_implicit_label` 与升级后的 `c2pa_inspect`：支持读取 PNG / JPEG / GLB / glTF 内嵌隐式标识并输出 `implicit_label_present`。

3. **引擎导入门禁与交付打包器（`python/artharness/delivery.py`）**
   - `evaluate_engine_import_gate`：严格执行 Fail-Closed 检查（`provenance.json`、`verdict.json`、授权状态、`SHA-256` 哈希链 / `delivery_receipt.json`、可选命名正则告警与 `--require-implicit-label`）。
   - `build_delivery_bundle`：扫描资产目录、阻断不合格/缺溯源/授权不明资产、无损写入隐式标识、复制**原始未改动** `verdict.json`、生成 `delivery_receipt.json` 衔接 `source_sha256 -> delivered_sha256`、输出 Schema 合规的 `delivery-manifest.json` 与 `delivery-checklist.md`。
   - `scaffold_engine_templates`：支持一键导出指定或全部引擎校验模板。

4. **三大游戏引擎轻量校验模板（`harness/engines/`）**
   - `godot/artharness_import_check.gd`（Godot 4 `@tool extends EditorScenePostImport`）
   - `unity/ArtHarnessAssetPostprocessor.cs`（Unity Editor `AssetPostprocessor`）
   - `unreal/ue_data_validation.py`（UE5 `EditorValidatorBase` + 可在 CI 独立运行的 `validate_asset_metadata`）
   - `README.md` 接入说明。

5. **CLI 与 FastAPI 接口**
   - CLI 新增：`verify-import`、`embed-label`、`package-delivery`、`scaffold-engine`。
   - FastAPI 新增：`POST /api/verify-import`、`GET /api/delivery-preview`。

6. **测试覆盖（`python/tests/test_delivery_p4.py`）**
   - 覆盖 PNG（像素全等校验）/ GLB（`gltf_validator` 0 错误校验）/ JPEG 无损隐式标识写入与往返读取；
   - 覆盖 Fail-Closed 导入门禁（缺溯源、缺判定、授权不明、失败、待测、哈希篡改、特批放行、`--require-implicit-label`）与 UE 独立校验函数；
   - 覆盖混合工作区打包（原始 `verdict.json` 字节级不变、阻断资产不入包、交付文件带标识并通过严格门禁、Manifest Schema 校验、`--fail-on-blocked` 退出码 `2`）；
   - 覆盖 `scaffold-engine`、`embed-label`、`verify-import` CLI 与 FastAPI 端点。
