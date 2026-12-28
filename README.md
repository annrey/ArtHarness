# ArtHarness（画枢）

面向个人 / 独立游戏开发者的 **工具无关、本地优先** AI 美术风格约束与资产门禁工具（**P0–P4 核心主干已全部落地**）。

- 完整规划与路线图：[docs/planning-guide.md](./docs/planning-guide.md)（P0 → P4）
- 美术资产与技术参考总索引（只读归档）：[docs/art-reference-index.md](./docs/art-reference-index.md)
- 结构化参考库与授权边界（P1）：[harness/catalog/tools.yaml](./harness/catalog/tools.yaml) · [harness/catalog/references.yaml](./harness/catalog/references.yaml)
- JSON Schema（P1 / P4）：[harness/schemas/](./harness/schemas/)（含 `delivery-manifest.schema.json`）
- 示例 YAML 风格规范、ComfyUI 模板、Blender 转台脚本与引擎门禁模板：[harness/styles/ink-tactics.yaml](./harness/styles/ink-tactics.yaml) · [harness/adapters/comfyui/concept_2d_v1.json](./harness/adapters/comfyui/concept_2d_v1.json) · [harness/scripts/blender_turntable.py](./harness/scripts/blender_turntable.py) · [harness/engines/](./harness/engines/)
- 金标集准备说明：[harness/gold_set/README.md](./harness/gold_set/README.md)

## 核心原则

1. **规范即代码（Spec as Code）**：风格基因、资产契约与可执行规则全部存于 YAML，配套 JSON Schema（Draft 2020-12）校验。
2. **生成前约束编译（P2）**：同一份 YAML 编译为 ComfyUI、Gemini、Midjourney 输入；适配器仅负责**翻译与记录 `provenance.json`**，绝不内置判定逻辑。
3. **2D 过审后才做 3D（P3）**：Tripo / Meshy / Hunyuan3D 入库与交接严格校验前置 2D `verdict.json`（`pass`/`warn` 或具备审计记录的 `approve_exception`），否则硬拦截。
4. **Fail-Closed（缺数据默认待测）**：缺失实测指标、无锚点参考图、离线跳过 VLM、未安装 Blender 且无转台缓存或已冻结通道均判为 `untested`，禁止静默跳过并放行。
5. **判定不可篡改（无一键洗白）**：`verdict.json` 记录客观证据与自动返修单；人工覆盖只能追加到 `human_overrides[]`，绝不改写 `overall_status`。
6. **感知均匀色差（CIE Lab / CIEDE2000）**：前端与 Python CLI 统一采用 sRGB → CIE Lab (D65) 与 CIEDE2000 (`ΔE00`)。
7. **来源、授权与隐式标识可追溯（P1 / P4）**：每件资产保存 `provenance.json`，交付阶段无损写入隐式 AI 标识（PNG `iTXt` / JPEG `APP11` / GLB `asset.extras`）与 `.c2pa.json` 侧车清单（无签名证书时诚实标注 `unsigned_metadata_embed`），并通过 `delivery_receipt.json` 保持与不可篡改 `verdict.json` 的哈希链。

## 前端 Web UI（P0 演示 + P1–P4 本地磁盘桥接）

环境要求：Node.js 20+（推荐 22 LTS）、npm。

```bash
npm install
npm run dev
npm run lint
npm test
npm run build
```

## Python `artharness` CLI（P1 / P2 / P3 / P4）

环境要求：Python 3.11+（3D 解析内置纯 Python GLB/glTF 2.0 解析器，无需强依赖外部二进制；若已安装 Khronos `gltf_validator` / `blender` / `c2patool` 则自动协同调用）。

```bash
pip install -e .

# 校验规范与参考库
artharness validate-spec harness/styles/ink-tactics.yaml
artharness validate-catalog harness/catalog

# P2：编译生成约束提示词 / ComfyUI workflow JSON（支持 --from-verdict 注入返修建议）
artharness compile-prompt harness/styles/ink-tactics.yaml --tool midjourney --type ui_icon --subject "jade seal icon"
artharness compile-prompt harness/styles/ink-tactics.yaml --tool comfyui --type ui_icon --subject "jade seal icon" --seed 42 --format json

# P2：自动闭环（生成 -> 校验 -> 返修单 -> 重生成；前序 verdict.json 不可篡改）
artharness generate harness/styles/ink-tactics.yaml --tool comfyui --type ui_icon --asset-id ui_seal --subject "jade seal icon" --max-attempts 3 --offline

# P2：Midjourney 手动导出入库 + 自动校验（不爬取或模拟登录）
artharness ingest-midjourney path/to/export.png --spec harness/styles/ink-tactics.yaml --type ui_icon --asset-id ui_seal_mj --prompt "jade seal icon" --sref "123456" --check --offline

# P3：生成 3D 交接清单与入库校验（强制校验前置 2D 门禁，支持 --rules 局部重跑）
artharness compile-3d-handoff harness/styles/ink-tactics.yaml --tool tripo --type character --parent-2d assets/character/chr_2d_v01 --subject "ink swordsman"
artharness ingest-3d path/to/chr_hero_v01.glb --spec harness/styles/ink-tactics.yaml --tool tripo --type character --asset-id chr_hero_v01 --parent-2d assets/character/chr_2d_v01 --check --offline
artharness check assets/character/chr_hero_v01 --spec harness/styles/ink-tactics.yaml --rules G-3D-VALID,G-3D-TRI,G-3D-TEX,G-3D-PBR --offline

# P4：导出引擎校验模板 / 导入门禁预检 / 写入隐式标识 / 打包交付 Manifest
artharness scaffold-engine --engine all --dest ./engine_gates
artharness verify-import assets/ui_icon/ui_sword_v01 --engine godot --spec harness/styles/ink-tactics.yaml
artharness embed-label assets/ui_icon/ui_sword_v01 --output dist/ui_sword_v01.labeled.png --producer "ArtHarness"
artharness package-delivery --assets-dir assets --output-dir dist/delivery --engine godot --spec harness/styles/ink-tactics.yaml

# P1：通用入库 / 检查 / 追加覆盖 / 汇总报告（含 P2 一次通过率统计） / 金标集回归
artharness ingest path/to/ui_sword_v01.png --type ui_icon --harness ink-tactics@0.3.0 --tool comfyui --license-status owned
artharness check assets/ui_icon/ui_sword_v01 --spec harness/styles/ink-tactics.yaml --offline
artharness override assets/ui_icon/ui_sword_v01/verdict.json --reviewer "审校人" --decision approve_exception --reason "临时占位，下版重绘"
artharness report --assets-dir assets --format md
artharness eval-goldset harness/gold_set/manifest.json --spec harness/styles/ink-tactics.yaml --offline

# 启动本地 API（含 /api/report、/api/compile-prompt、/api/compile-3d-handoff、/api/verify-import 与 /api/delivery-preview）
artharness serve --root . --port 8765

# 运行 Python 测试套件
python3 -m pytest -v python/tests
```

## 路线图概览

- **P0（已完成）**：止血与地基（[PR #2](https://github.com/annrey/ArtHarness/pull/2)）。
- **P1（已完成）**：规范即代码与 2D 自动校验（[PR #3](https://github.com/annrey/ArtHarness/pull/3)）。
- **P2（已完成）**：生成闭环（[PR #4](https://github.com/annrey/ArtHarness/pull/4)）。
- **P3（已完成）**：3D 管线（[PR #5](https://github.com/annrey/ArtHarness/pull/5)）。
- **P4（当前）**：引擎接入与合规交付 — Godot / Unity / UE 校验模板、C2PA 隐式标识无损写入、交付 Manifest 与合规自查清单。
