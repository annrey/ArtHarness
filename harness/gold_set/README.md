# 种子金标集（Gold Set）准备说明

本目录用于存放 P1 阶段 2D 自动校验器校准与回归测试所需的**金标资产集**（参考 [docs/planning-guide.md](../../docs/planning-guide.md) 第 11.1 节与第 14 节第 7 项）。

## 启动步骤（建议本周完成）

1. 从你正在制作的游戏项目中挑选首批 **20 张** 2D 图片（后续逐步扩充至 **50–100 张**）：
   - **10 张 `pass`**：你明确满意、风格与质量达标的参考图或成品。
   - **10 张 `reject`**：重点收集**容易混淆的边界负例**（例如色彩对但笔触不对、造型不错但含禁用现代元素、分辨率高但 64×64 缩略图糊成一团）。
2. 将图片放到本目录的子文件夹中（例如 `images/`），**不要上传未确认商用或仅限审美观察的他人版权素材到公开仓库**。
3. 复制 `manifest.example.json` 为 `manifest.json`，逐条填写：
   - `file`：相对本目录的图片路径。
   - `asset_type`：`character` | `prop` | `environment` | `ui_icon` | `vfx_sprite`。
   - `human_label`：`pass` | `reject`。
   - `failed_reasons`：`reject` 样本必填对应的规则 ID 或自由描述（如 `["R-COLOR-01", "手部结构畸变"]`）。
4. 后续在 P1 阶段运行 `artharness` 回归评估时，将对比自动判定与 `human_label` 的一致率（目标 ≥ 85%）、误杀率与漏检率。

> 注意：仓库当前仅提供空目录与标注模板，不包含任何虚构的测试图片。
