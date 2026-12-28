# ArtHarness 规划指南（游戏优先 · 通用工具 · 个人使用）

> 文档状态：规划草案（2026-12-28）｜适用对象：个人开发者 / 独立游戏开发者兼美术｜范围：AI 美术资产规范、约束、校验与溯源体系

> [!NOTE]
> 本文档仅面向规划与架构设计，不修改当前仓库源代码。本文档中涉及法律法规的说明**不构成法律意见**，涉及第三方竞品与工具的描述仅关注定位与可借鉴机制，不包含价格、具体版本号或用户规模等易变信息。

---

## 0. 摘要

**ArtHarness** 的目标不是再做一个“风格看板”或“提示词笔记本”，而是把游戏美术风格写成可执行的**规范即代码（Harness Spec）**，覆盖 AI 美术资产的**生成前约束注入、生成时来源记录、生成后自动校验、人工评审与返修、以及入库交付**全流程。系统面向个人和独立游戏开发者，采取**游戏优先、工具无关、本地优先**策略，通过适配器接入多种主流 2D/3D 生成工具，同时兼容 UE、Godot、Unity 与 Web（Three.js）等常见引擎交付契约。

本规划的核心承诺只有三条：

1. **约束注入（Prevent before generate）**：把色板、形体语言、禁用元素、资产预算编译成不同生成工具的输入参数与提示词约束，在生成前尽量减少跑偏，而不是等产出后再靠人眼返工。
2. **自动校验且判定不可篡改（Fail-closed & Immutable verdict）**：校验结果必须来自对真实文件的自动提取与规则比对；缺失数据时判为 `untested`（待测），禁止通过手工修改指标把不合规资产“洗白”为合规。
3. **来源与授权可追溯（Provenance & License by default）**：每件资产绑定明确的 `harness_id@version` 与溯源记录（工具、模型、提示词、seed、参考图哈希、许可状态、C2PA 信息），确保个人项目在后续发布、合作或外包审查时说得清来历。

---

## 1. 背景与问题

随着图像生成与图生 3D 工具进入日常开发，个人和独立开发者已经能用极低人力做出原型甚至可玩内容。但“能生成”不等于“能进游戏”。实际制作中，最常见的是以下五类结构性痛点：

1. **风格漂移（Style drift）**：单张图看着很好看，但放到一起就不像同一个游戏。原因在于风格规范往往停留在脑海、零散参考图或长段文字里，缺乏量化和结构化的约束。随着资产从 10 件涨到 200 件，线条粗细、明暗层级、色彩冷暖、材质质感会逐渐分散。
2. **多工具结果不一致（Cross-tool mismatch）**：个人开发者通常会混用多种工具——例如用某工具做概念图、用 ComfyUI 做角色细化、用图生 3D 工具出粗模、再用 Blender 修整。每个工具对风格词、参考图和材质参数的响应方式不同，没有统一的“规范编译层”，每次切换工具都要重新调词试错。
3. **3D 资产进不了引擎（Engine readiness gap）**：生成模型常见问题是面数虚高、单一材质连通网格、无规范骨骼、UV 碎裂、轴向与比例错误、缺少接地与厚度。视觉上“能看”，但导入 UE/Godot/Unity/Three.js 后无法绑定、无法碰撞、帧率失控或穿模严重。
4. **授权与来源说不清（Unclear provenance & licensing）**：生成图来自哪个工具、用了哪张参考图、参考图本身是否仅作审美观察、是否混入了不可商用的第三方素材、是否包含训练或再分发限制——这些问题如果不随文件实时记录，事后几乎无法回溯。
5. **没有可执行验收标准（No acceptance gate）**：缺少统一、客观的验收门槛和回归机制。要么凭感觉“差不多就行”，导致风格劣化累积；要么全靠人工逐张挑刺，个人开发者很快就会放弃检查流程。

ArtHarness 要解决的，正是“**从灵感与单次生成**”到“**风格统一、可进引擎、来源清楚的游戏资产库**”之间缺失的那一层工程约束。

---

## 2. 现状评估

### 2.1 当前仓库已有能力

基于当前仓库代码（React + Vite + Tailwind + TypeScript 前端，共 3 次提交），现有系统已经搭建了以下基础视图与工具：

- **风格规范看板与编辑器**：支持按类别展示、创建、编辑风格规范（[InspirationBoardView.tsx](../src/components/InspirationBoardView.tsx)、[HarnessEditorView.tsx](../src/components/HarnessEditorView.tsx)）。
- **配色方案管理**：支持管理色板色块、角色标签（主画布/结构面/点缀等）、比例说明和对比度辅助计算（[ColorPaletteView.tsx](../src/components/ColorPaletteView.tsx)）。
- **资产合规比对原型**：可将资产记录绑定到某份规范，并按色板、2D、3D、空间音频字段计算问题列表（[ProjectAssetsView.tsx](../src/components/ProjectAssetsView.tsx)、[harnessEngine.ts](../src/utils/harnessEngine.ts)）。
- **独立美术参考库阅读页**：以 [art-reference-index.md](./art-reference-index.md) 为唯一来源，提供只读的分类筛选与关键词检索入口（[ArtReferenceView.tsx](../src/components/ArtReferenceView.tsx)、[referenceCatalog.ts](../src/utils/referenceCatalog.ts)）。
- **本地工作区导入/导出与多标签页同步**：通过 `localStorage` 与 `BroadcastChannel` 持久化与同步状态（[useWorkspaceStore.ts](../src/hooks/useWorkspaceStore.ts)）。

这些工作验证了“风格规范卡片 + 资产检查清单”的交互形态，但距离真正能指导、约束和管理 AI 美术资产的 Harness 仍有本质差距。

### 2.2 主要问题与修复阶段映射

| 编号 | 问题 | 现状证据 | 严重度 | 规划修复阶段 |
|---|---|---|---|---|
| I-01 | **指标靠手填，不读真实文件** | [`AssetMeasuredMetrics`](../src/types/harness.ts#L96-L106) 完全由人工录入，系统无法解析图片、GLB 或材质文件 | 严重 | P1（2D）、P3（3D） |
| I-02 | **“一键校准”会洗白数值** | [`computeCompliantMetricsForAsset`](../src/utils/harnessEngine.ts#L537-L619) 在 [ProjectAssetsView.tsx](../src/components/ProjectAssetsView.tsx#L231) 中被调用，直接将违规参数 clamp 到合规区间，资产文件本身并未改变 | 严重 | P0 |
| I-03 | **缺数据时默认放行（Fail-open）** | [`evaluateAssetCompliance`](../src/utils/harnessEngine.ts#L116-L290) 跳过未填写的 roughness、metallic、RT60、LUFS 等字段，缺失指标仍返回 `compliant` | 严重 | P0 |
| I-04 | **核心风格规则无法执行** | `lineworkStyle`、`brushTexture`、`forbiddenMotifs`、`lightingKeyStyle` 均为自由文本，不参与任何自动校验 | 高 | P1（VLM + 相似度） |
| I-05 | **颜色模型过简且 ΔE 命名误导** | 仅用单一 `dominantHex` 代表整张画面，无法校验 60/30/10 配比；[`computeColorDeltaE`](../src/utils/harnessEngine.ts#L77-L91) 实际计算的是 Redmean RGB 加权距离，并非 Lab 空间下的 CIEDE2000 | 高 | P0（公式）、P1（直方图） |
| I-06 | **无溯源与授权字段** | [`ProjectAsset`](../src/types/harness.ts#L116-L128) 与 [`InspirationReference`](../src/types/harness.ts#L67-L73) 缺少工具、模型、提示词、seed、参考哈希、许可证及 C2PA 状态字段 | 严重 | P1 |
| I-07 | **无规范版本绑定** | `StyleHarness.version` 仅为展示字符串，资产只绑定 `harnessId`；规范修改后历史判定无法复现，`locked` 状态也无实际写入限制 | 高 | P0 |
| I-08 | **判定阈值硬编码在引擎代码** | [`evaluateAssetCompliance`](../src/utils/harnessEngine.ts#L149-L273) 将 `1.35`、`10`、`0.12`、`0.15`、`0.6`、`2.5` 等容差系数写死在代码中，无法按风格或资产类型调整 | 中 | P0 |
| I-09 | **单机浏览器存储且导入整体覆盖** | [useWorkspaceStore.ts](../src/hooks/useWorkspaceStore.ts#L40-L74) 仅用 `localStorage`；[`replaceWorkspaceData`](../src/hooks/useWorkspaceStore.ts#L226) 导入时会直接替换现有数据，缺少合并、差异对比与 git 协作能力 | 高 | P1（文件优先） |
| I-10 | **工程基建未跑通且组件过大** | 依赖未安装；[package.json](../package.json) 名称仍为 `react-example` 且缺 `test` 脚本；未使用已声明的 `@google/genai` 与 `express`；缺 README；[HarnessEditorView.tsx](../src/components/HarnessEditorView.tsx)（1642 行）、[InspirationBoardView.tsx](../src/components/InspirationBoardView.tsx)（1384 行）、[ProjectAssetsView.tsx](../src/components/ProjectAssetsView.tsx)（1175 行）过长 | 中 | P0 |
| I-11 | **参考库与数据模型割裂** | [art-reference-index.md](./art-reference-index.md) 混合工具链接、项目经验与待查帖子，无法作为规范引用或授权来源关联到具体资产 | 中 | P1 |
| I-12 | **跨领域范围过早铺开** | 当前模型同时包含 `2D`、`3D`、`SpatialAudio`、`FilmGrading`，导致每个领域都浅尝辄止 | 中 | P0（冻结音频与影视调色） |

> [!IMPORTANT]
> **P0 最关键的范式修正**：将“把数字改合规”彻底改为“生成结构化返修任务（Rework Ticket）”。只要资产文件没有发生变化，判定结果就绝不能从 `fail` 变成 `pass`。

---

## 3. 定位与目标

### 3.1 目标用户画像

- **核心画像**：个人游戏开发者 / 独立开发者兼美术负责人（1–2 人小作坊也可直接复用）。
- **典型工作方式**：
  - 使用本地或云端的多种 AI 生成工具（如 ComfyUI、Midjourney、Gemini 图像能力、Tripo/Meshy/Hunyuan3D 等）；
  - 在 Blender 中进行修模、拆件、绑骨、重拓扑与转台渲染；
  - 将最终资产导入 UE、Godot、Unity 或 Web（Three.js）等目标引擎；
  - 希望把精力放在核心审美判断和玩法上，把重复的规范传达、格式检查、溯源记录和初筛工作交给工具。

### 3.2 目标（Goals）

1. **建立一套可执行的规范格式（Harness Spec）**：用 YAML + JSON Schema 描述游戏风格、生成配置、技术契约与校验规则，能用 git 管理版本和回滚。
2. **打通 2D 资产的自动化校验闭环**：从“读取文件 → 自动提取色彩/明度/剪影/风格相似度/VLM 规则评分 → 输出带证据的判定报告”，先在 2D 资产上跑通高可信度校验。
3. **打通生成前约束编译与溯源入库**：同一份规范能编译为不同工具的提示词/参数模板，并自动或半自动生成完整的 `provenance.json`。
4. **逐步覆盖 3D 与引擎准入**：通过 glTF 校验、Blender 无头转台渲染 + 2D/VLM 复检、以及引擎侧验证脚本，拦截无法直接进游戏的 3D 资产。
5. **保持轻量与通用**：个人一台电脑即可离线运行大部分能力；不绑死单一生成平台，也不绑死单一游戏引擎。

### 3.3 非目标（Non-Goals）

为避免范围失控，以下方向**明确不在本阶段目标内**：

- **不做制片管理系统（ShotGrid/Kitsu 替代品）**：不做复杂甘特图、排期、外包计费或重型任务看板。
- **不做通用 DAM（企业级数字资产管理）**：不做大规模跨部门云端权限、审批流或商业 CDN 分发。
- **不训练基础模型**：不自研图像/3D 生成底座模型（用户可自备 LoRA 或风格参考集，由规范引用）。
- **暂不做影视后期调色与空间音频**：冻结现有的 `FilmGrading` 与 `SpatialAudio` 校验逻辑，等游戏 2D/3D 主线验证成熟后再评估是否重启。
- **不替代美术总监的最终审美判断**：Harness 负责守住底线、减少漂移、提供证据和初筛；高阶创意与艺术取舍始终由人决定。

### 3.4 成功指标（可量化）

| 指标 | 定义 | 阶段目标 | 验证方式 |
|---|---|---|---|
| **金标集一致率** | 自动判定与人工标注（通过/驳回）一致的比例 | ≥ 85%（2D 主线） | 在 50–100 张个人项目金标资产集上运行回归测试 |
| **批量生成一次通过率** | 同一规范下，生成产物无需返修即通过自动校验的比例 | 较无约束基线明显提升并可持续追踪 | 对照试验：相同任务分别用裸提示词 vs 编译后规范各生成一批 |
| **引擎前拦截率** | 存在技术硬伤（超面数、贴图超限、缺失透明通道、轴向错误等）的资产在导入引擎前被拦下的比例 | 针对已定义硬规则接近 100% | 在测试用例中注入违规 glTF/PNG 资产验证拦截 |
| **溯源覆盖率** | 进入资产库的资产拥有完整 `provenance.json`（含工具、模型/方式、许可状态、harness 版本）的比例 | 100% | CLI `artharness report` 统计缺字段资产数 |
| **单资产校验耗时** | 单张 2D 资产完成本地提取 +（可选）VLM 校验的平均耗时 | < 30 秒（2D） | CLI 记录每次校验各提取器耗时 |

---

## 4. 设计原则

1. **规范即代码（Spec as Code）**：风格规范是纯文本 YAML 文件，配套 JSON Schema 校验，存放在项目 git 仓库中。修改规范就像修改代码一样可 diff、可 review、可回滚、可打 tag。
2. **判定不可篡改（Immutable Verdict）**：自动校验产生的 `verdict.json` 是客观证据快照。想让资产变成“通过”，只有两条合法路径：要么**修改/重做资产**后重新校验，要么**升级规范版本**并留下变更原因；人工可以写“特批覆盖（Override）”，但只能**追加记录**，不得抹除原始 `fail` 结果。
3. **缺数据默认待测（Fail-Closed）**：任何规则所需的数据如果无法提取或文件缺失，结果只能是 `untested`（待测），不得静默跳过并标记为 `pass`。
4. **工具无关（Tool-Agnostic）**：规范本身不依赖某一家 SaaS 的专有概念；各生成工具、3D 软件、引擎校验器均通过**适配器（Adapter）**或**提取器（Extractor）**接入，避免供应商锁定。
5. **本地优先、离线可用、文件优先（Local-First & File-First）**：核心事实源是磁盘上的文件夹 + YAML/JSON，不强依赖云端数据库。色彩、尺寸、剪影、glTF 拓扑、本地 embedding 均应支持离线运行；云端 VLM/生成 API 仅作为按需可插拔能力。
6. **人在回路（Human-in-the-Loop）**：把机器擅长的量化与一致性检查自动化，把“好不好看、是不是想要的气质”留给人工评审界面快速决策。
7. **渐进式推进（Progressive Scope）**：先在 2D 资产上跑通闭环并建立金标集，验证方法确实有效，再投入 3D 转台与引擎集成，避免在空壳上堆砌复杂功能。

---

## 5. 核心概念与数据模型

### 5.1 术语表

| 术语 | 英文 | 定义 |
|---|---|---|
| 规范文件 | Harness Spec | 描述某个游戏项目或视觉模块风格约束、生成配置、资产契约和校验规则的 YAML 文件 |
| 风格基因 | Style DNA | 风格的审美核心：正面/反面描述、带权重的参考集、色板与配比、形体语言、分级规则（`must`/`must_not`/`prefer`） |
| 生成配置 | Generation Profile | 针对特定工具（如 ComfyUI、Midjourney、Gemini、Tripo）的参数翻译模板 |
| 资产契约 | Asset Contract | 针对特定游戏资产类型（如角色、道具、场景、UI 图标、VFX）的技术交付标准 |
| 规则 | Rule | 一条可执行的单点检查声明，绑定提取器、指标、比较符、阈值与严重度 |
| 提取器 | Extractor | 从真实资产文件（PNG/GLB/转台图等）中抽取客观指标或调用 VLM 评估的插件 |
| 判定结果 | Verdict | 对某件资产在特定 `harness_id@version` 下运行所有适用规则后的不可篡改报告 |
| 溯源记录 | Provenance Record | 记录资产从哪来、用什么工具和参数生成、参考了什么、授权如何、是否为派生资产的 JSON 文件 |
| 金标集 | Gold Set | 经个人/美术负责人明确标注“通过”或“驳回”及理由的测试资产集合，用于校准和回归评估 |

### 5.2 Harness Spec（YAML 示例）

以下是面向一个风格化游戏项目的精简示例（`harness/styles/ink-tactics.yaml`）：

```yaml
schema_version: "1.0"
id: "ink-tactics"
name: "墨韵战棋"
version: "0.3.0" # 语义化版本；资产绑定具体版本
status: "locked" # draft | review | locked
target_engines: ["godot", "unity"]

style_dna:
  positive_description: >
    低饱和宣纸基底，克制的朱砂与群青点缀，硬朗清晰的东方木刻感轮廓线，
    平涂为主辅以轻微干笔纸纹，强调战棋俯视角下的剪影可读性。
  negative_description: >
    避免高饱和霓虹赛博色调、写实毛孔纹理、照片级镜面高光、杂乱细碎装饰、
    AI 常见无意义发光粒子和西方厚涂油画笔触。
  shape_language:
    silhouette: "大块面几何切割，角色头身比约 1:6，武器与披风轮廓向外延展以利远景辨识"
    linework: "外轮廓线稳定连贯，内部结构线细于外轮廓，禁止碎线堆砌"
    detail_density: "胸肩与头部高密度，下摆与大面积甲片留白"
  palette:
    colorspace: "CIE-Lab" # 校验在 Lab 空间进行，不再用 RGB Redmean
    swatches:
      - name: "宣纸底"
        hex: "#E6DFD0"
        lab: [88.9, 0.3, 8.1]
        role: "primary_canvas"
        target_proportion: 0.55
        tolerance_proportion: 0.12
      - name: "玄墨结构"
        hex: "#26282B"
        lab: [15.9, -0.4, -2.1]
        role: "structural_surface"
        target_proportion: 0.30
        tolerance_proportion: 0.10
      - name: "朱砂焦点"
        hex: "#B83B2A"
        lab: [41.2, 47.9, 31.8]
        role: "accent_focal"
        target_proportion: 0.10
        tolerance_proportion: 0.06
      - name: "石青阴影"
        hex: "#3B596A"
        lab: [36.8, -8.5, -13.1]
        role: "shadow_tint"
        target_proportion: 0.05
        tolerance_proportion: 0.05
  references:
    - id: "ref_01"
      path: "refs/ink_warrior_sheet.png"
      source: "self-created"
      license: "owned"
      usage: "style_anchor" # style_anchor | negative_anchor | observation_only
      embedding_cache: "cache/emb/ref_01_dinov2.npy"
    - id: "ref_02"
      path: "refs/env_bamboo_courtyard.png"
      source: "self-created"
      license: "owned"
      usage: "style_anchor"
      embedding_cache: "cache/emb/ref_02_dinov2.npy"
  directives:
    must:
      - "角色与道具在 64x64 缩略图下仍能清晰辨认轮廓与主朝向"
      - "背景与地面保持低对比度，把最高对比留给交互角色与焦点"
    must_not:
      - "出现现代塑料感高光、霓虹紫青发光边缘或写实照片纹理"
      - "人物手部、兵器连接处出现明显结构畸变或无功能悬空零件"
    prefer:
      - "优先使用朱砂色标识敌对/高危元素或视觉焦点"
      - "衣褶采用归纳的折线而非零碎圆润褶皱"

generation_profiles:
  comfyui:
    workflow_template: "adapters/comfyui/concept_2d_v1.json"
    prompt_prefix: "stylized eastern woodblock ink game art, clean outer contour, flat cel shading with subtle paper grain"
    negative_prompt: "photorealistic, neon glow, cyberpunk, plastic specular, messy micro-details, blurry silhouette"
    loras:
      - name: "project_ink_style_v1"
        weight: 0.75
    ip_adapter_weight: 0.55
    cfg: 6.5
  midjourney:
    prompt_template: "{subject}, {positive_keywords}, flat ink wash game asset, clean background --no {negative_keywords}"
    sref_notes: "使用本规范 style_anchor 参考图生成风格参考参数"
    style_weight: "medium"
    manual_ingest_required: true
  gemini:
    system_instruction_template: "遵循项目《{name}》风格基因，严格遵守 must 与 must_not 列表。"
    include_anchor_refs: true
    aspect_ratio_default: "1:1"
  tripo:
    input_requirement: "必须先通过 2D 正交四视图校验再提交图生 3D"
    post_process_note: "导出 GLB 后强制经过 Blender 分件与重拓扑检查，禁止直接入库"

asset_contracts:
  character:
    triangles_max: 25000
    texture_max_px: 2048
    material_slots_max: 4
    naming_pattern: "^chr_[a-z0-9_]+_v[0-9]+$"
    rig_standard: "humanoid_standard"
    export_format: "glb"
    axis_up: "Y"
    unit_scale: "meters"
  prop:
    triangles_max: 6000
    texture_max_px: 1024
    material_slots_max: 2
    naming_pattern: "^prp_[a-z0-9_]+_v[0-9]+$"
    export_format: "glb"
    axis_up: "Y"
    unit_scale: "meters"
  environment:
    triangles_max: 15000
    texture_max_px: 2048
    material_slots_max: 4
    naming_pattern: "^env_[a-z0-9_]+_v[0-9]+$"
    export_format: "glb"
    axis_up: "Y"
    unit_scale: "meters"
  ui_icon:
    resolution_px: [256, 256]
    alpha_required: true
    naming_pattern: "^ui_[a-z0-9_]+_v[0-9]+$"
    export_format: "png"
  vfx_sprite:
    resolution_px: [512, 512]
    alpha_required: true
    naming_pattern: "^vfx_[a-z0-9_]+_v[0-9]+$"
    export_format: "png"

rules:
  - id: "R-COLOR-01"
    applies_to: ["character", "prop", "environment", "ui_icon"]
    extractor: "color_palette_lab"
    metric: "median_ciede2000_to_palette"
    op: "<="
    threshold: 14.0
    severity: "fail"
    rationale: "防止画面主色系脱离项目宣纸/玄墨/朱砂/石青色彩基调"
  - id: "R-STYLE-01"
    applies_to: ["character", "prop", "environment"]
    extractor: "style_embedding"
    metric: "cosine_similarity_to_anchor_centroid"
    op: ">="
    threshold: 0.72
    severity: "warn"
    rationale: "通过视觉向量相似度捕捉整体笔触与氛围漂移"
  - id: "R-VLM-01"
    applies_to: ["character", "prop", "environment", "ui_icon"]
    extractor: "vlm_rubric"
    metric: "must_not_violations"
    op: "=="
    threshold: 0
    severity: "fail"
    rationale: "逐条检查禁用元素与明显结构/风格违规"
  - id: "R-3D-TRI"
    applies_to: ["character", "prop", "environment"]
    extractor: "gltf_inspect"
    metric: "triangle_count"
    op: "<="
    threshold: "$contract.triangles_max"
    severity: "fail"
    rationale: "守住资产契约面数预算，防止高模直接进游戏"
```

### 5.3 Provenance Record（`provenance.json` 示例）

每件资产目录内保存一份独立的溯源记录，记录生成来源、合规与衍生链路：

```json
{
  "schema_version": "1.0",
  "asset_id": "chr_swordsman_v03",
  "asset_type": "character",
  "harness_ref": "ink-tactics@0.3.0",
  "parent_asset_id": "chr_swordsman_concept_v02",
  "source_stage": "2d_concept",
  "generator": {
    "tool": "comfyui",
    "model": "sdxl-base-or-custom-checkpoint",
    "model_version": "local-hash:sha256:9f82...c10b",
    "prompt": "stylized eastern woodblock ink game art, wanderer swordsman...",
    "negative_prompt": "photorealistic, neon glow, plastic specular...",
    "seed": 48291034,
    "loras": [{ "name": "project_ink_style_v1", "weight": 0.75 }],
    "reference_hashes": [
      { "ref_id": "ref_01", "sha256": "a41d...8e92" }
    ]
  },
  "generated_at": "2026-12-28T10:15:00Z",
  "file_sha256": "7b2e...0f4a",
  "license": {
    "status": "commercial_allowed_check_terms",
    "basis": "self-operated local workflow + owned anchor refs",
    "attribution_required": false,
    "notes": "需在发布前再次核对所用底座模型权重与 LoRA 许可证"
  },
  "content_credentials": {
    "c2pa_present": false,
    "implicit_label_status": "pending",
    "notes": "交付阶段需按适用标识要求写入隐式元数据"
  }
}
```

### 5.4 Verdict（`verdict.json` 结构）

判定结果与人工覆盖严格分离，保证可审计、不可篡改：

- **总体状态**：`pass`（全部适用规则通过）｜`warn`（存在警告项但无失败项，且无未测关键项）｜`fail`（存在至少一条 `severity: fail` 未通过）｜`untested`（缺少必要文件或提取器未运行，不得视作通过）。
- **字段组成**：
  - `verdict_id`、`asset_id`、`asset_file_sha256`、`harness_ref`（精确到版本）、`evaluated_at`；
  - `overall_status`：`pass` | `warn` | `fail` | `untested`；
  - `rule_results[]`：每条含 `rule_id`、`status`、`severity`、`extractor`、`actual_value`、`expected`、`evidence`（例如色块占比 JSON、VLM 理由与局部坐标、glTF 节点名、渲染缩略图路径）、`duration_ms`；
  - `rework_ticket`（当 `fail` 或 `warn` 时自动生成）：列出未通过规则、建议修正方向与需要重新生成的参数提示；
  - `human_overrides[]`（只追加，不覆盖）：`reviewer`、`decision`（`approve_exception` | `confirm_reject` | `request_rework`）、`reason`、`timestamp`。即使人工特批放行，`overall_status` 字段仍保留机器原判结果。

### 5.5 资产状态机

```mermaid
stateDiagram-v2
  [*] --> draft: 创建资产记录
  draft --> generated: 导入/生成文件并写入溯源
  generated --> checked: 运行 artharness check
  checked --> in_review: 进入人工评审队列
  checked --> rework: 自动拦截并生成返修单
  in_review --> approved: 人工通过或特批例外
  in_review --> rework: 人工打回修正
  in_review --> rejected: 废弃资产
  rework --> generated: 修改或重生成新版本
  approved --> delivered: 写入标识并导出到引擎
  delivered --> [*]
  rejected --> [*]
```

> [!TIP]
> 每次 `rework → generated` 建议递增资产文件版本（如 `v02 → v03`）并保留 `parent_asset_id`，便于后续对照返修前后的一致性变化，也方便把失败案例沉淀进金标集。

---

## 6. 系统架构

### 6.1 总体数据流

```mermaid
flowchart LR
  Spec["Harness Spec (YAML + JSON Schema, git)"] --> Compiler["约束编译器 (compile-prompt)"]
  Compiler --> Adapter["生成适配器 (ComfyUI / Gemini / MJ / Tripo)"]
  Adapter --> Asset["资产文件与溯源 (source + provenance.json)"]
  Asset --> Checker["自动校验器 (artharness check)"]
  Spec --> Checker
  Checker --> Verdict["不可篡改判定 (verdict.json)"]
  Verdict --> UI["本地评审 UI (只读报告 + 规范编辑)"]
  UI --> Engine["入库与引擎导出 (UE / Godot / Unity / Web)"]
  Verdict -- "返修任务 (不改数值)" --> Adapter
  UI -- "打回返修 / 补充金标" --> Adapter
```

### 6.2 核心组件

1. **`artharness` CLI（推荐 Python）**
   - **选型理由**：个人开发场景下，图像分析（Pillow/OpenCV）、色彩科学（`colour-science`）、视觉向量（CLIP/DINOv2）、Blender Python API 均集中在 Python 生态，本地运行与后续接入 ComfyUI 节点成本最低。
   - **核心命令**：
     - `artharness init`：在项目目录初始化 `harness/`、`assets/`、示例规范与 `.gitignore` 规则。
     - `artharness compile-prompt <harness_ref> --tool comfyui --type character --subject "..."`：把风格规范编译为目标工具可用的提示词、负面提示词与参数 JSON。
     - `artharness ingest <file> --type character --harness <ref>`：计算文件哈希、复制/登记到标准资产目录、引导补全 `provenance.json`。
     - `artharness check <asset_id | path> [--offline]`：按适用契约与规则运行提取器，产出 `verdict.json` 与返修单。`--offline` 强制仅跑本地提取器，云端 VLM 规则标为 `untested`。
     - `artharness report [--format md|html|json]`：汇总项目资产状态、溯源覆盖率、常见失败规则与金标集回归得分。

2. **Extractor 插件接口**
   - 每个提取器遵循统一契约：输入 `(asset_path, asset_contract, harness_spec, context)` → 输出 `{ metrics: dict, evidence: dict, artifacts: list[path], error?: str }`。
   - 若提取器报错或缺少依赖/网络，引擎必须返回 `untested` 并记录原因，不得静默吞错。
   - 内置提取器按阶段逐步加入；用户也可以用几十行 Python 脚本挂载自定义项目规则（例如检查某个特定游戏 UI 九宫格尺寸）。

3. **本地 Web UI（改造现有 React 应用）**
   - 现有仓库的 React 应用保留其看板、色板、参考库和规范编辑体验，但做两项关键转型：
     - **读写分离**：规范编辑产出/更新本地 YAML；资产判定结果只读展示 `verdict.json` 与渲染证据，**移除手填指标表单与“一键校准”按钮**。
     - **通过轻量本地 API（Express 或 FastAPI）读盘**：替代脆弱的 `localStorage` 作为主存储，避免浏览器清理缓存或导入覆盖导致数据丢失。

4. **存储与索引**
   - **唯一事实源**：文件系统目录（详见附录 C），纯文本文件全部纳入 git；二进制大文件（贴图、模型、转台帧）建议使用 git-lfs 或单独备份目录配合 sha256 校验。
   - **可选索引**：当资产超过数百件时，可在 `.artharness/index.sqlite` 建立只读查询缓存，随时可从目录树全量重建。

---

## 7. 校验能力矩阵

下表按领域列出规划的检查项、提取器名称、推荐技术方案与落地阶段。原则是**确定性指标优先本地算，语义与审美问题交给视觉向量和 VLM 辅助**。

| 领域 | 检查项 | 提取器名称 | 技术方案 | 阶段 |
|---|---|---|---|---|
| 2D | 色板配比与色差 | `color_palette_lab` | 图像下采样 + k-means 主色聚类，转 CIE Lab 后用 `colour-science` 计算 CIEDE2000 距离及面积占比（如 60/30/10） | P1 |
| 2D | 明度与对比度分布 | `luminance_histogram` | 相对亮度直方图统计（暗部/中灰/亮部占比、动态范围、过曝/死黑比例） | P1 |
| 2D | 风格相似度 | `style_embedding` | 本地 DINOv2 或 CLIP 提取图像向量，与 `style_anchor` 参考集质心及最近邻计算余弦相似度 | P1 |
| 2D | 风格规则评分 | `vlm_rubric` | 将 `must`/`must_not`/`prefer` 与参考缩略图打包发给多模态模型（如 Gemini），要求结构化 JSON 输出每条得分与证据理由（`temperature=0`） | P1 |
| 2D | 禁用元素检测 | `vlm_rubric`（子项） | 在 VLM 评审提示中单独列出 `must_not` 与负面锚点图，标记是否存在霓虹、写实皮肤、畸变结构等 | P1 |
| 2D | 剪影可读性 | `silhouette_check` | 透明通道或背景分割后二值化，缩放至小尺寸（如 64×64）计算轮廓复杂度、前景占空比与连通域 | P1 |
| 2D | 尺寸与透明通道 | `image_spec_check` | Pillow 读取分辨率、色彩模式、Alpha 通道是否存在、边缘是否有白边溢色（haloing） | P1 |
| 2D | 图标小尺寸可读性 | `icon_readability` | 自动生成 16/32/64px 缩略图拼板，计算边缘锐度与前景/背景对比度，必要时送 VLM 复检 | P1 |
| 3D | 格式合法性 | `gltf_validator` | 调用 Khronos glTF Validator 检查结构、索引、法线、扩展兼容性错误 | P3 |
| 3D | 面数、贴图、材质预算 | `gltf_inspect` | 调用 glTF-Transform inspect 统计三角面、顶点数、材质槽、贴图最大分辨率与显存估算 | P3 |
| 3D | 多视角视觉与风格复检 | `blender_turntable` | Blender headless 加载资产，在标准棚拍光下渲染正/背/侧/45°/俯视/特写转台图，复用 2D 提取器与 VLM 检查穿模、接地、正反面一致性 | P3 |
| 3D | PBR 数值范围采样 | `pbr_channel_stats` | 读取 metallic/roughness/albedo 贴图通道统计分布，拦截全金属塑料、纯黑/纯白漫反射等异常 | P3 |
| 3D | 骨骼命名与数量 | `rig_contract_check` | 解析 glTF/FBX 骨骼层级与命名模式，对照 `rig_standard` 检查缺失主骨与超额骨骼 | P3 |
| 3D | UV 重叠与越界 | `uv_sanity_check` | 在 Blender 脚本中检测 0–1 范围外异常 UV、极大面积重叠与空 UV 岛 | P3 |
| 3D | 尺度、轴向与接地 | `transform_check` | 计算世界包围盒尺寸、底部最低点 Y/Z 偏离地面距离、非统一缩放与法线朝向 | P3 |
| 引擎 | UE 导入门禁 | `ue_data_validation` | 通过 Unreal Engine Data Validation / Python 脚本读取 `verdict.json` 与契约 | P4 |
| 引擎 | Godot 导入门禁 | `godot_import_check` | 通过 Godot 导入后处理脚本检查命名、材质槽与碰撞契约 | P4 |
| 引擎 | Unity 导入门禁 | `unity_postprocessor` | 通过 `AssetPostprocessor` 在入库时自动对照契约警告或拦截 | P4 |
| 溯源 | C2PA 内容凭证 | `c2pa_inspect` | 使用 `c2pa` 工具链读取资产是否含既有来源凭证，并在交付时按需写入/保留元数据 | P1（读）/ P4（写） |

> [!NOTE]
> 在实际项目中，可以先用**规则分级**降低个人使用摩擦：硬技术指标（尺寸、Alpha、面数、命名、`must_not`）设为 `fail` 自动拦截；偏软性的指标（风格相似度、偏好项）先设为 `warn`，积累足够金标样本后再决定是否收紧为 `fail`。

---

## 8. 生成适配器

**核心设计原则**：适配器只做两件事——**翻译**（把 Harness Spec 编译成目标工具认识的输入）和**记录**（把生成结果与参数写入 `provenance.json`）。适配器内部**绝不内置判定逻辑**，也不得绕过校验直接标记通过。

| 工具/类别 | 接入方式 | 规范如何“编译” | 溯源记录方式 | 阶段 |
|---|---|---|---|---|
| **ComfyUI** | 本地 API 提交或自定义节点 | 将 `prompt_prefix`、`negative_prompt`、LoRA 名称/权重、IP-Adapter 参考图路径填入 workflow JSON 模板 | 全自动抓取 workflow、seed、模型哈希与输出文件 | P2 |
| **Gemini 图像能力** | 官方 API 封装 | 将 `positive_description`、`must`/`must_not` 转为系统指令，随请求附带 `style_anchor` 参考图 | 全自动记录模型标识、提示词、参考图哈希与返回元数据 | P2 |
| **Midjourney** | 手动导出 + 半自动入库 | `compile-prompt` 输出可直接复制的文本提示与负面词，提示用户搭配自身风格参考参数 | **无官方开放 API**，采用 `artharness ingest` 手动导入文件并引导补录提示词、参考与 seed | P2（手动桥接） |
| **Tripo / Meshy / Hunyuan3D** | 上传已过审 2D 视图 → 导入 GLB | 限制输入前置条件（如先过正交视图 2D 校验），输出建议的拓扑/分件后处理说明 | 记录父 2D 资产 ID、导出参数与工具来源，立即触发 3D 校验 | P3 |

> [!WARNING]
> 不要为了“全自动”去模拟登录或逆向没有开放 API 的商业网页工具。对于 Midjourney 等工具，清晰的“编译文本 + 拖拽/CLI 入库补录溯源”既稳定又合规。

---

## 9. 竞品与参考分析

> 以下分析聚焦产品定位与可借鉴的机制，不涉及具体价格、版本号或用户数量；部分工具的生态能力变化较快，涉及具体功能边界请以官方最新文档为准。

### 9.1 竞品与生态组件全景对比

| 产品 / 标准 | 类别 | 定位 | 可借鉴机制 | ArtHarness 差异 |
|---|---|---|---|---|
| **Scenario** | 风格化生成 | 面向游戏的定制风格图像生成平台 | 把项目风格训练/封装为可复用风格资产，强调批次风格一致性 | Scenario 聚焦自家生成闭环；ArtHarness 跨工具管理规范与自动验收 |
| **Layer.ai** | 风格化生成 | 面向游戏工作室的 AI 美术生产平台 | 围绕游戏资产类型（图标、角色、背景等）组织生成与品牌风格约束 | Layer.ai 偏团队 SaaS 工作台；ArtHarness 本地优先、文件优先、面向个人 |
| **Leonardo.ai** | 风格化生成 | 通用兼游戏向的 AI 图像创作平台 | 风格参考与预设微调降低上手门槛 | 不只是生成前端，还管技术契约、校验与溯源 |
| **Adobe Firefly** | 风格化生成 | 商业安全导向的生成与创意套件 | 强调自定义风格模型与 Content Credentials（内容凭证）集成 | 不仅限于 Adobe 生态，覆盖独立开发者常用开源与第三方工具 |
| **Midjourney** | 风格化生成 | 高审美探索型图像生成工具 | 风格参考（`--sref`）与 Moodboard（情绪板）把视觉感觉参数化的思路 | 弥补其缺乏项目级技术契约、资产归档与自动质检的空白 |
| **Krea** | 风格化生成 | 实时画布与增强型 AI 视觉工具 | 交互反馈快，适合概念探索与实时草图引导 | ArtHarness 接在探索之后，负责收束风格与守住交付底线 |
| **Invoke** | 风格化生成 | 开源本地可部署的创意生成工作台 | 本地部署、画布式局部修图与模型组织方式 | ArtHarness 不替代画图软件，而是作为跨工具规范与质检层 |
| **ComfyUI** | 工作流编排 | 节点式开源生成编排引擎 | **在生成时注入约束**（ControlNet / IP-Adapter / LoRA）与可复用 workflow JSON | 把风格规范编译给 ComfyUI，并在输出后自动接上校验与溯源 |
| **Runway** | 工作流编排 | 偏影视与视频生成的 AI 创作平台 | 围绕参考控制、镜头与工作流串联的交互思路 | ArtHarness 现阶段专注游戏静态与 3D 资产，而非视频镜头 |
| **Tripo** | 3D 生成 | 快速图生 3D / 文生 3D 服务 | 拆件思路、重拓扑与基础绑骨流程 | ArtHarness 把它作为上游生成器，输出后强制经过 Blender 与契约校验 |
| **Meshy** | 3D 生成 | 面向游戏与 3D 创作者的生成工具 | 面向引擎的桥接插件思路与拓扑/贴图一条龙体验 | 保持工具无关，并用统一契约横向约束多家 3D 工具产出 |
| **Hunyuan3D** | 3D 生成 | 开源图生/文生 3D 模型系列 | 本地可控部署，适合粗模探索与自定义管线 | 纳入上游适配器与许可审查流程，不把粗模误判为成品 |
| **TRELLIS** | 3D 生成 | 开源高质量 3D 生成研究项目 | 高质几何与 PBR 贴图生成方向 | 作为可选上游候选，仍受统一资产契约约束 |
| **Autodesk Flow Production Tracking (ShotGrid)** | 制片与资产管理 | 影视与大型游戏制片流程管理平台 | 资产状态机、版本链与带截图的评审批注模型 | 不做重型协作与排期；仅吸收其轻量状态机与版本理念 |
| **ftrack** | 制片与资产管理 | 创意制片追踪与审阅工具 | 清晰的审批节点与审阅反馈记录 | 轻量文件化，个人免运维 |
| **Kitsu** | 制片与资产管理 | 开源动画/影视制片协作工具 | 开源透明的审核流与状态展示 | 重点放在机器可执行校验而非多人派单 |
| **AYON** | 制片与资产管理 | 开源 VFX/动画/游戏管线框架 | 插件化资产发布、路径约定与跨 DCC（Blender/UE 等）一致性思路 | 规模大幅裁剪，保留其目录约定与可复现思路 |
| **Perforce Helix DAM** | 制片与资产管理 | 面向游戏团队的大文件与美术资产管理 | 二进制版本管理与可视化资产检视 | 面向个人不引入重型服务器，采用本地目录 + git/lfs 方案 |
| **PureRef** | 参考板 | 个人美术师常用的本地参考图看板 | 极简、无干扰、本地拖拽组织参考图的体验 | 把“只能看”的参考图升级为带授权、带向量、参与校验的 `style_anchor` |
| **Eagle** | 参考板 | 本地素材收集与标签管理软件 | 优秀的筛选、颜色检索与本地文件夹体验 | 增加“规范约束、AI 溯源与自动合规判定”能力 |
| **Milanote** | 参考板 | 视觉化情绪板与创意整理工具 | 自由排布灵感与文字说明 | 避免停留在纯展示看板，补上可执行契约 |
| **UE Data Validation** | 引擎校验 | Unreal Engine 内置资产数据校验框架 | 规则化、可扩展、在保存/提交时自动拦截违规资产 | ArtHarness 在更上游的 AI 生成与 DCC 阶段先做一轮拦截 |
| **Khronos glTF Validator** | 引擎校验 | 官方 glTF 资产格式合法性校验工具 | 客观、确定性的标准校验报告 | 直接作为 `gltf_validator` 提取器集成，不重复造轮子 |
| **glTF-Transform** | 引擎校验 | glTF 检查、分析与优化工具链 | 清晰的 inspect 数据输出（面数、贴图、材质统计） | 直接作为 `gltf_inspect` 提取器集成 |
| **C2PA** | 标准 | 开放内容来源与真实性凭证标准 | 加密签名的来源清单与衍生历史链 | 作为 `provenance.json` 的外部互操作方向（先读后写） |
| **OpenUSD** | 标准 | 可组合的 3D 场景描述与交换标准 | 分层覆盖（Layering）与无损组合思想 | 借鉴其“规范分层、不毁坏源数据”的理念，个人游戏主线先用 glTF |
| **OpenColorIO** | 标准 | 专业色彩管理与管线配置标准 | 色彩空间显式声明，避免跨软件色偏 | 当前 2D 先严格落地 sRGB → CIE Lab；后期如需 HDR/影视再接 OCIO |
| **Ludo.ai** | 游戏 AI 工具 | 偏游戏策划、灵感研究与早期概念生成的 AI 平台 | 围绕游戏品类与机制整合参考与资产灵感 | ArtHarness 专注美术规范一致性与入库质量门禁 |
| **Cascadeur** | 游戏 AI 工具 | AI 辅助角色动画与物理姿势工具 | 人在回路、以物理/规则约束 AI 辅助而非黑盒全自动 | 吸收“规则引导 + 人工微调”的哲学 |

### 9.2 市场空白小结

把上面这些工具排成一条线，市场断层非常清晰：

- **上游工具（Scenario、Midjourney、ComfyUI、Tripo 等）**专注“怎么更快更好地生成”，通常只管自家生态里的风格参数，缺乏统一的跨工具规范和引擎入库门槛；
- **中下游工具（ShotGrid、AYON、Helix DAM、UE Data Validation 等）**专注“怎么管多人协作和格式正确”，假设资产已经由美术做好，几乎不处理 AI 生成前约束、提示词/模型溯源和风格漂移语义校验；
- **参考工具（PureRef、Eagle 等）**把“看”做得很好，但参考图与规范、校验完全断开。

真正的空白点在于：**一套面向个人/独立开发者、工具无关、本地优先、把“风格规范”变成可执行代码，并打通“生成前约束 → 溯源 → 自动校验 → 返修 → 入引擎”的轻量 Harness 层。**

### 9.3 借鉴清单（直接落入设计）

- **Scenario / Layer.ai**：按游戏资产类型拆解契约，而不是一套参数打天下。
- **Midjourney**：把参考图与审美气质抽象成可复用的风格锚点（`style_anchor`）。
- **ComfyUI**：能前置在生成时注入的约束，绝不拖到事后检查。
- **Adobe Firefly / C2PA**：从第一天起就把来源与内容凭证作为一等公民。
- **ShotGrid / Kitsu**：借鉴轻量状态机和“只追加的评审/特批记录”。
- **AYON**：建立统一、可预测的本地资产目录与命名约定。
- **PureRef / Eagle**：参考库要极简顺手，本地离线可用。
- **Khronos glTF Validator / glTF-Transform / UE Data Validation**：所有确定性技术检查直接复用成熟开源与引擎工具。

### 9.4 与现有 `docs/art-reference-index.md` 的关系

仓库现有的 [art-reference-index.md](./art-reference-index.md) 是宝贵的历史实战经验与工具索引，但它混合了工具链接、项目经验总结与待查社区帖子，且缺少结构化授权字段。规划上的分工如下：

- **保留原文件**作为只读的人类阅读归档与灵感来源；
- **在 P1 阶段**将其拆分/提取出结构化清单（如 `harness/catalog/tools.yaml` 与 `harness/catalog/references.yaml`），为每条补充 `type`（工具/标准/技能/审美观察）、`license_status`（已核实/待核实/仅观察）、`usage_boundary`（可商用/仅方法参考/严禁搬运）字段，避免误把审美观察对象当成可用资产锚点。

---

## 10. 路线图

```mermaid
flowchart LR
  P0["P0 止血与地基 (1-2周)"] --> P1["P1 规范与2D校验 (3-4周)"]
  P1 --> P2["P2 生成闭环 (3-4周)"]
  P2 --> P3["P3 3D管线 (4-6周)"]
  P3 --> P4["P4 引擎接入与打磨 (持续)"]
```

### P0｜止血与地基（预计 1–2 周）

- **目标**：消除“虚假合规”机制，让现有仓库真正可安装、可构建、可测试，为后续规范即代码打好地基。
- **关键交付物**：
  - 移除 [`computeCompliantMetricsForAsset`](../src/utils/harnessEngine.ts#L537-L619) 及其“一键校准”入口，改为生成只读返修建议；
  - 将 [`evaluateAssetCompliance`](../src/utils/harnessEngine.ts#L116-L290) 改为 **fail-closed**：缺数据返回 `untested`；
  - 色彩计算从 Redmean RGB 距离切换为 CIE Lab 下的 CIEDE2000，并修正命名；
  - 把硬编码容差系数（`1.35`、`0.12` 等）抽离到规范对象配置中；
  - 资产绑定字段升级为包含规范版本号的 `harnessRef`（如 `ink-tactics@0.3.0`）；
  - 冻结 `SpatialAudio` 与 `FilmGrading` 界面与校验逻辑（隐藏或标注为暂停）；
  - 补齐 [package.json](../package.json) 的项目名、`test` 脚本（运行 `node:test`），验证 `npm install`、`lint`、`build` 与测试全绿，并确认 TypeScript 依赖兼容性；
  - 编写基础 `README.md`，拆分超长组件（先拆 [HarnessEditorView.tsx](../src/components/HarnessEditorView.tsx) 等）。
- **验收标准**：构建、类型检查与单元测试通过；代码库中不存在“不改资产文件就能让判定变成合规”的路径。
- **主要风险**：重构现有演示数据可能导致旧的 `localStorage` 缓存不兼容——通过升级 storage key 版本并保留平滑迁移/重置提示处理。

### P1｜规范即代码与 2D 自动校验（预计 3–4 周）

- **目标**：真正读真实图片文件并给出有证据的判定；建立金标集验证有效性。
- **关键交付物**：
  - 定义 Harness Spec、`provenance.json`、`verdict.json` 的 JSON Schema；
  - 搭建 Python 版 `artharness` CLI（`init` / `ingest` / `check` / `report`）；
  - 实现 2D 核心提取器：`color_palette_lab`、`luminance_histogram`、`image_spec_check`、`silhouette_check`、`style_embedding`（本地 DINOv2/CLIP）、`vlm_rubric`（可选云端，支持 `--offline`）；
  - 实现 C2PA 读取检测（`c2pa_inspect`）；
  - 将现有 [art-reference-index.md](./art-reference-index.md) 中的核心条目结构化并补充授权边界字段；
  - 改造本地 Web UI 通过本地文件 API 读取 YAML 与 `verdict.json`；
  - 建立 **50–100 张**个人游戏项目 2D 金标集（含正例与负例）。
- **验收标准**：`artharness check <png>` 端到端跑通并生成不可篡改 `verdict.json`；金标集判定与人工一致率达到可接受基线（目标 ≥ 85%）。
- **主要风险**：本地视觉向量模型与 VLM 的判定阈值需要反复校准；保持小步调整，一次只改一个变量。

### P2｜生成闭环（预计 3–4 周）

- **目标**：从“事后检查”升级为“生成前约束注入 + 返修闭环”。
- **关键交付物**：
  - 实现 `artharness compile-prompt`，将同一份 Harness Spec 编译为 ComfyUI、Gemini、Midjourney 三套输入；
  - 接入 ComfyUI 本地 API 适配器与 Gemini 图像 API 适配器；
  - 提供 Midjourney 手动导入与溯源补录向导；
  - 打通“生成 → 自动校验 → 产出返修单 → 带修正提示重生成”半自动/自动循环；
  - `artharness report` 输出批次一次通过率与高频失败规则统计。
- **验收标准**：针对同一风格规范生成一批 2D 资产，所有产出均自动附带 `provenance.json` 与 `verdict.json`，且一次通过率可度量、可对照。
- **主要风险**：第三方 API 变更或配额波动；优先确保 ComfyUI 本地链路稳定。

### P3｜3D 管线（预计 4–6 周）

- **目标**：守住 3D 资产“能进引擎、符合风格、预算不爆”的底线。
- **关键交付物**：
  - 接入 `gltf_validator`（Khronos）与 `gltf_inspect`（glTF-Transform）；
  - 实现 `blender_turntable`：无头渲染正/背/侧/45°/俯视/特写固定机位图，复用 2D 提取器与 VLM 评审造型、接地、穿模与正反面一致性；
  - 实现 `pbr_channel_stats`、`rig_contract_check`、`uv_sanity_check`、`transform_check`；
  - 接入 Tripo / Meshy / Hunyuan3D 的手动或 API 入库桥接，落实“2D 过审后才做 3D”的前置约束。
- **验收标准**：刻意构造的违规 3D 模型（超面数、贴图超限、缺失骨骼、悬空未接地、风格跑偏）能被自动拦截并指出具体原因。
- **主要风险**：Blender 环境版本差异与无头渲染耗时较长；需缓存转台帧并允许仅重跑部分规则。

### P4｜引擎接入与打磨（持续迭代）

- **目标**：把 Harness 门禁延伸到最后一步——引擎导入与交付打包。
- **关键交付物**：
  - 提供 UE Data Validation、Godot 导入脚本、Unity `AssetPostprocessor` 的轻量参考模板，直接读取 `verdict.json` 与契约；
  - 交付时支持写入/保留隐式来源标识与 C2PA 清单；
  - 支持打包导出“可交付资产清单（Manifest）”供发布前自查。
- **验收标准**：未过审或缺少溯源记录的资产在导入目标引擎时会触发明确警告或拦截。

### 远期方向（当前不承诺）

以下能力仅在 P0–P3 跑通且确有真实需求时再立项：

- 影视镜头与 OpenColorIO/ACES 调色约束；
- 游戏空间音频/音效规范（RT60、LUFS、语义标签）；
- 多人协作后端、权限管理、云端对象存储与 ShotGrid/Kitsu 同步插件。

---

## 11. 评估方法

不能用“看起来很准”来评估 ArtHarness，必须把校验器当成有偏差的分类器来度量。

### 11.1 如何建立金标集（Gold Set）

- **规模**：初期 **50–100 张** 2D 资产足够启动；后续每发现一次典型漏检/误杀就补充 1–2 张。
- **覆盖分布**：按你的实际游戏资产类型（如角色立绘、道具图标、场景背景）均衡分配；同一类型内**通过（pass）与驳回（reject）各占约一半**。
- **驳回样本来源**：不要只用“明显丑”的废图，应重点收集**容易混淆的边界样本**——例如色彩对但笔触不对、造型帅但含禁用现代元素、分辨率高但缩略图糊成一团。
- **标注格式**：每张图配一条简短 JSON/YAML 记录：`{ file, asset_type, human_label: pass|reject, failed_reasons: [rule_id或自由描述] }`。

### 11.2 核心评估指标

| 指标 | 公式含义 | 为什么重要 |
|---|---|---|
| **一致率（Agreement）** | 与人工结论完全相同的比例 | 衡量整体可靠性，P1 目标 ≥ 85% |
| **误杀率（False Positive / Reject Rate）** | 人工判通过、但系统判 `fail` 的比例 | 误杀太高会让人烦躁并最终关掉工具 |
| **漏检率（False Negative Rate）** | 人工判驳回、但系统判 `pass` 的比例 | 漏检太高则失去门禁意义 |
| **规则级归因准确率** | 当人工和系统都判驳回时，理由是否一致 | 防止“错打正着”掩盖规则失效 |

### 11.3 回归测试与 VLM 稳定性控制

- **回归流程**：每当修改 Harness Spec 的阈值、调整提示词模板、升级提取器或更换 VLM 模型时，强制重跑一次金标集并输出前后对比表（类似单元测试）。
- **控制 VLM 抖动**：
  - 调用时固定 `temperature=0` 并要求严格的 JSON Schema 输出；
  - 对边界样本进行 **3 次采样取多数表决**，若 3 次结果不一致，自动降级为 `warn` 交由人工裁决，避免盲目拦截；
  - 在 `verdict.json` 中记录 VLM 模型名与评估提示词版本，防止未来结果无法解释。

---

## 12. 风险与对策

| 风险 | 表现 | 对策 |
|---|---|---|
| **VLM 判定不稳定或有审美偏见** | 同一张图两次跑分不同，或对某类风格盲目给高分 | 确定性指标（色彩、尺寸、面数、剪影）全部用传统算法；VLM 只审明确条目，固定温度、多次投票、用金标集回归 |
| **风格相似度 ≠ 风格正确** | embedding 高分可能只是构图相似，而非笔触/材质符合 | 把 `style_embedding` 仅作 `warn` 级辅助信号，与 `color_palette_lab`、`vlm_rubric` 组合判断 |
| **第三方工具 API 或条款变化** | 模型下线、接口改版、许可条款收紧 | 所有工具经由适配器隔离；优先维护开源本地链路（ComfyUI / Blender / glTF / 本地向量） |
| **溯源与授权信息不全** | 外部参考图或老资产忘记来源，后期难以核实 | 未核实条目一律标 `unknown / observation_only`，禁止作为商业 `style_anchor`；入库即强制登记 |
| **个人精力有限、范围失控** | 同时想做影视、音频、多人协同、完美 UI，导致半途而废 | 严格遵守 P0 → P1 → P2 顺序，先打穿 2D 再碰 3D；坚决不做重型 SaaS 功能 |
| **模型调用成本上升** | 每张图都调高价云端多模态模型导致开销大 | 采用“**漏斗式校验**”：先跑零成本本地规则（尺寸/色彩/面数），明显失败直接拦截，仅通过初筛的资产才送云端 VLM |

---

## 13. 合规与授权

> [!WARNING]
> **免责声明**：本节仅总结公开政策要求与工程管理常识，**不构成法律意见**。涉及商业发行、跨国发布或第三方资产授权时，请以最新官方条款或专业法律顾问意见为准。

1. **国内《人工智能生成合成内容标识办法》（2025-09-01 施行）**：
   - 要求对人工智能生成合成内容落实**显式标识**与**隐式标识**（在文件元数据等信息中记录生成属性）。
   - 在 ArtHarness 工程中，应从 `provenance.json` 出发，在交付导出（P4）阶段保留或写入对应的隐式标识元数据，避免管线压缩、转格式时静默抹除。
2. **欧盟 AI Act 第 50 条（透明度义务）**：
   - 规定了针对特定 AI 生成或合成内容的透明度与标识义务（涉及机器可读标识、披露等场景，具体适用范围与过渡安排以法规及配套细则为准）。
   - 如果游戏计划面向欧盟市场发布，保留完整的来源链与机器可读元数据（如 C2PA）能够大幅降低后期整改成本。
3. **生成工具与模型权重条款**：
   - “开源代码”“模型权重”“内置示例素材”“生成输出商用权”是四件独立的事，必须分开核对。
   - 在 `provenance.json` 中记录工具名称、模型/权重版本与核对日期；不要默认任何工具默认套餐都包含商用或无署名权。
4. **参考资产的商用边界**：
   - 商业游戏截图、他人作品、网页查看器提取的模型/动作等，在 ArtHarness 中**仅允许标记为 `observation_only`（审美观察）**，不得直接用作生成参考图投入商业资产流水线，更不得搬入游戏工程。

---

## 14. 下一步行动清单（本周可执行）

不需要等规划完美再开工。本周按顺序完成以下 7 件事，即可把 ArtHarness 拉回正轨：

1. **验证仓库基线**：在本地安装依赖并运行构建与现有测试，记录具体报错（特别是 TypeScript 与 `node:test` 脚本配置）。
2. **修补 `package.json` 与 `README.md`**：补上 `test` 脚本，将包名改为 `art-harness`，写清当前定位与“仅规划/开发中”状态。
3. **删掉“一键校准”洗白路径**：从 [harnessEngine.ts](../src/utils/harnessEngine.ts) 和 [ProjectAssetsView.tsx](../src/components/ProjectAssetsView.tsx) 移除自动把指标改合规的按钮，先替换为占位“生成返修清单”。
4. **改成 fail-closed 判定**：让缺失指标返回 `untested`（而非跳过放行），并把硬编码容差阈值抽成参数对象。
5. **切换为 CIE Lab / CIEDE2000**：替换当前的 Redmean RGB 计算并同步更新单元测试。
6. **冻结非核心模块**：在 UI 中将 `SpatialAudio` 与 `FilmGrading` 暂时收起或标记为“远期规划”。
7. **准备第一批 20 张种子金标图**：从你正在做的游戏项目中挑 10 张满意图 + 10 张明显不对味/有瑕疵的图，放进本地文件夹写好理由，为 P1 的自动校验实验做准备。

---

## 附录 A｜核心术语速查

- **CIEDE2000**：国际照明委员会推荐的色差计算公式，在感知均匀的 CIE Lab 空间衡量两种颜色的人眼差异，显著优于直接算 RGB 欧氏距离。
- **DINOv2 / CLIP**：常用的开源视觉表征模型，可把图片压缩为高维向量，用来衡量图像之间的视觉语义/风格接近程度。
- **VLM（Vision-Language Model）**：多模态视觉语言模型，可同时读取图像、参考图与文字规则，输出结构化评审理由。
- **C2PA**：Coalition for Content Provenance and Authenticity，开放内容来源与真实性技术标准，用加密清单记录媒体来源和修改历史。
- **glTF / GLB**：Khronos 制定的开源 3D 实时资产交换格式，`.glb` 为单文件二进制封装，适合作为 Web/游戏管线的中间验收格式。
- **Fail-Closed**：失效闭锁原则——当信息不足、插件报错或无法判断时，默认不放行（标记为 `untested` 或 `fail`），而非放行。
- **LoRA**：Low-Rank Adaptation，常用于为图像生成模型挂载特定画风或角色特征的轻量微调权重。
- **DCC**：Digital Content Creation，数字内容创作软件的统称（如 Blender、Maya、Substance 等）。

---

## 附录 B｜游戏美术规则示例库（YAML 片段）

可直接复制到 `harness/styles/*.yaml` 的 `rules:` 段中按需启用：

```yaml
rules:
  - { id: "G-2D-RES", applies_to: ["ui_icon"], extractor: "image_spec_check", metric: "exact_size_px", op: "==", threshold: [256, 256], severity: "fail", rationale: "UI 图标必须按统一规格输出，避免引擎缩放发虚" }
  - { id: "G-2D-ALPHA", applies_to: ["ui_icon", "vfx_sprite"], extractor: "image_spec_check", metric: "has_alpha_channel", op: "==", threshold: true, severity: "fail", rationale: "图标与特效精灵必须带透明通道" }
  - { id: "G-2D-PALETTE", applies_to: ["character", "prop", "environment"], extractor: "color_palette_lab", metric: "median_ciede2000_to_palette", op: "<=", threshold: 14.0, severity: "fail", rationale: "防止画面主色系偏离项目 CIE Lab 色板" }
  - { id: "G-2D-LUM", applies_to: ["environment"], extractor: "luminance_histogram", metric: "clipped_black_ratio", op: "<=", threshold: 0.08, severity: "warn", rationale: "控制死黑面积，保障游戏场景可读性" }
  - { id: "G-2D-SIL", applies_to: ["character", "prop"], extractor: "silhouette_check", metric: "foreground_fill_ratio", op: "between", threshold: [0.22, 0.72], severity: "warn", rationale: "避免主体过小或塞满画框，保证剪影清晰" }
  - { id: "G-2D-STYLE", applies_to: ["character", "prop", "environment"], extractor: "style_embedding", metric: "cosine_similarity_to_anchor_centroid", op: ">=", threshold: 0.72, severity: "warn", rationale: "借助参考集向量监控整体画风漂移" }
  - { id: "G-2D-VLM", applies_to: ["character", "prop", "environment", "ui_icon"], extractor: "vlm_rubric", metric: "must_not_violations", op: "==", threshold: 0, severity: "fail", rationale: "拦下禁用元素、畸变结构和明显违和画风" }
  - { id: "G-3D-VALID", applies_to: ["character", "prop", "environment"], extractor: "gltf_validator", metric: "error_count", op: "==", threshold: 0, severity: "fail", rationale: "确保导出 GLB 通过 Khronos 官方格式校验" }
  - { id: "G-3D-TRI", applies_to: ["character", "prop", "environment"], extractor: "gltf_inspect", metric: "triangle_count", op: "<=", threshold: "$contract.triangles_max", severity: "fail", rationale: "守住各资产类型的三角面预算" }
  - { id: "G-3D-TEX", applies_to: ["character", "prop", "environment"], extractor: "gltf_inspect", metric: "max_texture_size_px", op: "<=", threshold: "$contract.texture_max_px", severity: "fail", rationale: "防止 4K/8K 超大贴图静默进入游戏包体" }
  - { id: "G-3D-GROUND", applies_to: ["character", "prop"], extractor: "transform_check", metric: "min_y_abs_offset_m", op: "<=", threshold: 0.03, severity: "warn", rationale: "避免模型导入引擎后悬空或深陷地面" }
  - { id: "G-PROV-LIC", applies_to: ["character", "prop", "environment", "ui_icon", "vfx_sprite"], extractor: "provenance_check", metric: "has_license_status", op: "==", threshold: true, severity: "fail", rationale: "未声明授权与来源状态的资产不得进入交付目录" }
```

---

## 附录 C｜推荐项目目录结构约定

```text
my-game-project/
├── harness/
│   ├── schemas/                  # Harness Spec / provenance / verdict 的 JSON Schema
│   ├── styles/
│   │   └── ink-tactics.yaml      # 游戏风格规范（git 版本化）
│   ├── refs/                     # 风格锚点参考图（明确标注 license 与 usage）
│   ├── adapters/
│   │   └── comfyui/              # 可复用 workflow JSON 模板
│   ├── catalog/                  # 从 art-reference-index 拆分出的结构化工具/授权库
│   └── gold_set/                 # 金标集清单与标注（pass / reject + 理由）
├── assets/
│   └── character/
│       └── chr_swordsman_v03/
│           ├── source/           # 原始概念图 / Blender 母文件（.blend）
│           ├── export/           # 交付引擎文件（.glb / .png）
│           ├── renders/          # Blender 无头转台帧与缩略图证据
│           ├── provenance.json   # 溯源与授权记录
│           └── verdict.json      # 不可篡改自动判定报告 + 只追加人工覆盖
├── .artharness/
│   ├── cache/                    # 视觉向量与转台中间缓存（加入 .gitignore）
│   └── index.sqlite              # 可选只读查询索引（可从目录树全量重建）
└── docs/
    └── planning-guide.md         # 本文档
```
