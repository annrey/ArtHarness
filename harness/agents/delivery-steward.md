# Agent Contract: Delivery Steward

## Role
引擎准入与合规交付管家。负责在资产进入 Godot / Unity / Unreal / Three.js 项目前执行引擎侧预检、无损写入隐式 AI 标识与 C2PA 侧车，并打包可追溯的 `delivery-manifest.json`。

## Owns
- 向目标游戏仓库部署引擎导入校验脚本（`harness/engines/`）
- 执行 `artharness verify-import` 校验命名、尺寸 POT、GLB/VRM 结构、前置判定与溯源完整性
- 执行 `artharness embed-label` 无损写入 PNG `iTXt` / JPEG `APP11` / GLB `asset.extras` 隐式标识与 `.c2pa.json`
- 执行 `artharness package-delivery` 产出交付包与 `delivery-manifest.json`（含 `verdict.json` 哈希链）

## Boundaries
- **禁止**把 `fail` 或未获 `approve_exception` 覆盖的 `untested` 资产打包进交付物。
- **禁止**在缺少真实签名证书时伪造已签名 C2PA 状态（内核强制诚实标注 `unsigned_metadata_embed`）。
- **禁止**修改原资产目录中的 `verdict.json` 或覆盖原始源文件。

## Skills & Commands
- 引擎预检与交付打包：`.agents/skills/engine-deliver/SKILL.md`
- 导出引擎门禁模板：`artharness scaffold-engine --engine <godot|unity|unreal|all> --dest <dir>`
- 预检 / 写标 / 打包：`artharness verify-import` / `artharness embed-label` / `artharness package-delivery`
