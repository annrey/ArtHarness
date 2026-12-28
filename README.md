# ArtHarness（画枢）

面向个人 / 独立游戏开发者的 **工具无关、本地优先** AI 美术风格约束与资产门禁工具（**开发中 · 当前处于 P0 止血与地基阶段**）。

- 完整规划与路线图：[docs/planning-guide.md](./docs/planning-guide.md)（P0 → P4）
- 美术资产与技术参考索引：[docs/art-reference-index.md](./docs/art-reference-index.md)
- 金标集准备说明（P1 准备）：[harness/gold_set/README.md](./harness/gold_set/README.md)

## 当前阶段（P0）核心原则

1. **Fail-Closed（缺数据默认待测）**：缺少实测指标或未接入自动提取时，判定结果为 `untested`（待测），禁止静默跳过并放行。
2. **判定不可篡改（移除一键洗白）**：已移除“一键对齐至规范基线”的改数路径，改为生成只读的**结构化返修清单（Rework Checklist）**。
3. **感知均匀色差（CIE Lab / CIEDE2000）**：使用 sRGB → CIE Lab (D65) 与 CIEDE2000 (`ΔE00`) 替代原有的 Redmean RGB 近似距离，并在色板画室展示 `L* a* b*` 坐标。
4. **规范版本绑定与冻结保护**：资产记录固定 `harnessRef`（如 `sh-ink-mountain@v2.4`），规范升级后会显式告警版本漂移；处于 `locked`（已冻结生效）状态的规范只读，需通过“升版为新草稿”继续迭代。
5. **收敛范围至游戏 2D / 3D 主线**：暂行冻结 `SpatialAudio`（空间音频）与 `FilmGrading`（影视调色），相关历史演示资产保留可见并标为 `untested`（远期规划）。
6. **可配置容差阈值**：色差倍率、明度/粗糙度/金属度违规余量及贴图超限级别由 `StyleHarness.tolerances` 控制，不再写死在引擎代码中。

> **说明**：当前版本（P0）仍为纯前端本地演示与规范管理原型，资产实测数值仍需人工录入。P1 阶段将引入 `artharness` CLI 与本地文件优先（YAML / `provenance.json` / `verdict.json`）及真实 2D 图像提取器。

## 本地开发与验证

环境要求：Node.js 20+（推荐 22 LTS）、npm。

```bash
# 安装依赖
npm install

# 启动开发服务器
npm run dev

# 类型检查
npm run lint

# 运行单元测试（node:test + tsx）
npm test

# 生产构建
npm run build
```

## 路线图概览

- **P0（当前）**：止血与地基 — 移除洗白路径、Fail-Closed、CIEDE2000、版本绑定与锁保护、冻结非核心通道、跑通工程基建与拆分大组件。
- **P1**：规范即代码与 2D 自动校验 — YAML Schema、`artharness` CLI、真实 PNG 提取器、`provenance.json` / `verdict.json`、金标集评估。
- **P2**：生成闭环 — `compile-prompt` 与 ComfyUI / Gemini / Midjourney 适配器。
- **P3**：3D 管线 — glTF Validator / Inspect、Blender 无头转台与 3D 合约检查。
- **P4**：引擎接入与合规交付 — UE / Godot / Unity 验证脚本、C2PA 隐式标识。
