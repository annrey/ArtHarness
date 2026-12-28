# ArtHarness（画枢）

面向个人 / 独立游戏开发者的 **工具无关、本地优先** AI 美术风格约束与资产门禁工具（**开发中 · P0 与 P1 主干已落地**）。

- 完整规划与路线图：[docs/planning-guide.md](./docs/planning-guide.md)（P0 → P4）
- 美术资产与技术参考总索引（只读归档）：[docs/art-reference-index.md](./docs/art-reference-index.md)
- 结构化参考库与授权边界（P1）：[harness/catalog/tools.yaml](./harness/catalog/tools.yaml) · [harness/catalog/references.yaml](./harness/catalog/references.yaml)
- JSON Schema（P1）：[harness/schemas/](./harness/schemas/)
- 示例 YAML 风格规范：[harness/styles/ink-tactics.yaml](./harness/styles/ink-tactics.yaml)
- 金标集准备说明：[harness/gold_set/README.md](./harness/gold_set/README.md)

## 核心原则

1. **规范即代码（Spec as Code）**：风格基因、资产契约与可执行规则全部存于 YAML，配套 JSON Schema（Draft 2020-12）校验。
2. **Fail-Closed（缺数据默认待测）**：缺失实测指标、无锚点参考图、离线跳过 VLM 或已冻结通道均判为 `untested`，禁止静默跳过并放行。
3. **判定不可篡改（无一键洗白）**：`verdict.json` 记录客观证据与自动返修单；人工覆盖只能追加到 `human_overrides[]`，绝不改写 `overall_status`。
4. **感知均匀色差（CIE Lab / CIEDE2000）**：前端与 Python CLI 统一采用 sRGB → CIE Lab (D65) 与 CIEDE2000 (`ΔE00`)。
5. **来源与授权可追溯**：每件资产目录保存 `provenance.json`，记录工具、SHA-256、授权状态与 C2PA 检测结果。
6. **收敛范围至游戏 2D / 3D 主线**：暂行冻结 `SpatialAudio` 与 `FilmGrading`。

## 前端 Web UI（P0 演示 + P1 本地磁盘浏览）

环境要求：Node.js 20+（推荐 22 LTS）、npm。

```bash
npm install
npm run dev
npm run lint
npm test
npm run build
```

## Python `artharness` CLI（P1 规范校验与真实 2D 提取）

环境要求：Python 3.11+。

```bash
# 可编辑安装 CLI 与依赖
pip install -e .

# 查看帮助
artharness --help

# 初始化项目目录骨架（harness/、assets/、.artharness/）
artharness init --root .

# 校验 YAML 风格规范与结构化参考库
artharness validate-spec harness/styles/ink-tactics.yaml
artharness validate-catalog harness/catalog

# 入库资产并生成 provenance.json
artharness ingest path/to/ui_sword_v01.png --type ui_icon --harness ink-tactics@0.3.0 --tool comfyui --license-status owned

# 运行真实 2D PNG 提取器（离线模式将 VLM 规则标记为 untested）
artharness check assets/ui_icon/ui_sword_v01 --spec harness/styles/ink-tactics.yaml --offline

# 追加人工覆盖记录（不修改机器原判 overall_status）
artharness override assets/ui_icon/ui_sword_v01/verdict.json --reviewer "审校人" --decision approve_exception --reason "临时占位，下版重绘"

# 生成汇总报告（支持 md / json / html）
artharness report --assets-dir assets --format md

# 在标注金标集上执行回归评估
artharness eval-goldset harness/gold_set/manifest.json --spec harness/styles/ink-tactics.yaml --offline

# 启动本地只读/追加覆盖 API，供前端「资产台账 → 本地磁盘台账」模式连接
artharness serve --root . --port 8765

# 运行 Python 测试套件
python3 -m pytest -v python/tests
```

## 路线图概览

- **P0（已完成）**：止血与地基 — 移除洗白路径、Fail-Closed、CIEDE2000、版本绑定与锁保护、冻结非核心通道、拆分大组件。
- **P1（当前）**：规范即代码与 2D 自动校验 — JSON Schemas、示例 YAML、`artharness` CLI、真实 2D 提取器、`provenance.json` / `verdict.json`、结构化参考库拆分与本地磁盘 UI 桥接。
- **P2**：生成闭环 — `compile-prompt` 与 ComfyUI / Gemini / Midjourney 适配器。
- **P3**：3D 管线 — glTF Validator / Inspect、Blender 无头转台与 3D 合约检查。
- **P4**：引擎接入与合规交付 — UE / Godot / Unity 验证脚本、C2PA 隐式标识写入。
