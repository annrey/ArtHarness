# 2026-12-28｜P0 止血与地基落地

- 目标：按照 `docs/planning-guide.md` 实施 P0｜止血与地基（第 14 节第 1–6 项及第 7 项金标集目录脚手架），消除“虚假合规”机制，收敛至游戏 2D / 3D 主线并跑通工程基建。
- 现状：原分支基于 `docs/planning-guide`，存在 `computeCompliantMetricsForAsset` 一键洗白、缺数据默认放行（Fail-Open）、Redmean RGB 误称 ΔE、无规范版本绑定与 `locked` 写入保护、硬编码容差阈值、未使用依赖与缺少 `test` 脚本/`README.md`、以及三个超千行视图组件过长问题。
- 实施：
  1. 基建：在 `feat/p0-foundation` 分支更新 `package.json`（包名 `art-harness@0.1.0`、补齐 `test` 脚本、移除未使用的 `@google/genai`/`express`/`dotenv`/`@types/express`、对齐 `esbuild@^0.28.0` 解决 `vite@8` peer 冲突）；更新 `tsconfig.json` 启用 `node` 类型；补齐 `README.md`。
  2. 色差科学：新增 `src/utils/colorScience.ts` 与 `colorScience.test.ts`，实现标准 sRGB → CIE Lab (D65) 与 CIEDE2000（`ΔE00`），通过 Sharma et al. (2005) 基准值校验。
  3. 引擎与类型：彻底移除 `computeCompliantMetricsForAsset` 与 Redmean `computeColorDeltaE`；`evaluateAssetCompliance` 改为严格 Fail-Closed（缺数据返回 `untested`）；`SpatialAudio` 与 `FilmGrading` 冻结并返回 `untested`；新增可配置 `tolerances`、版本引用 `harnessRef`（`id@version`）、`bumpMinorVersion`、`normalizeWorkspaceState`、只读 `buildReworkChecklist` / `formatReworkChecklistMarkdown`；同步更新 `seedWorkspace.ts`（追加 1 个缺明度的 `ast-13` 演示待测资产）与 `harnessEngine.test.ts`。
  4. 状态存储：`useWorkspaceStore.ts` 升级至 `art_harness_workspace_v2` 并支持 v1 缓存平滑迁移；对 `status === 'locked'` 的规范强制只读保护，新增 `setHarnessStatus` 与 `bumpHarnessVersionToDraft`（升版不自动改写资产 `harnessRef`，显式暴露版本漂移）。
  5. UI 拆分与更新：将 `HarnessEditorView.tsx`（1642 行）拆分为 `src/components/harness-editor/` 下 7 个子组件；将 `ProjectAssetsView.tsx`（1175 行）拆分为 `src/components/project-assets/` 下 4 个子组件，移除一键校准按钮并替换为只读返修清单、版本漂移重绑与清空待测按钮；同步更新 `App.tsx`、`CreateHarnessModal.tsx`、`ColorPaletteView.tsx`（显示 CIE Lab `L*/a*/b*` 与冻结锁提示）与 `InspirationBoardView.tsx`（展示 `untested` 状态、冻结声景试听按钮与只读参考图锁提示）。
  6. 金标集脚手架：新增 `harness/gold_set/README.md` 与 `manifest.example.json`（仅模板，不含虚构图片）。
- 验证：`npm run lint`（`tsc --noEmit`）0 报错；`npm test`（`node --import tsx --test src/utils/*.test.ts`）16/16 通过（含 Sharma et al. 2005 CIEDE2000 基准对、Fail-Closed、冻结通道、容差阈值、版本漂移、返修清单无副作用、v1 包迁移、全部 13 个种子资产及参考库校验）；`npm run build` 正常产出 `dist/`（822ms，存在 `vite.config.ts` 中 `__dirname` 的非阻塞提示）；`rg "computeCompliantMetricsForAsset|computeColorDeltaE" src/` 返回 0 匹配。
- 说明：真实 CIEDE2000 下种子资产 `ast-04`（`sh-brutalist-scifi` 贴图预算为 `4K`）为 `compliant`，`ast-05`（`#25D9F8` 距 `#B8C2C8` 的 `ΔE00 = 19.7`，介于容差 `15` 与违规阈值 `20.25` 之间）为 `warning`，从而默认示例库完整呈现 `compliant` / `warning` / `violation` / `untested` 四态。
- 仍待：收集个人游戏项目首批 20 张种子金标图放入 `harness/gold_set/`；推进 P1（YAML + JSON Schema、`artharness` Python CLI、真实 PNG 自动提取器、`provenance.json` / `verdict.json` 与参考库结构化拆分）。
