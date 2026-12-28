# 美术资产与技术参考总索引
> 2026-12-28｜由历史美术制作与技术研究资料整理；不是全网新选型或完整授权审计。**实证**=历史项目实际操作或导出；**已研究**=曾查官方/源码但未做实机；**收藏**=收录链接、不视为部署；**审美**=仅观察。工具代码、权重、内置素材及输出权限分别核对；不把商业游戏模型/动作搬入工程。对话与工作区私人链接不随本索引分发。

## 0｜工作流与质量门槛
- **角色**：原画四视图→Tripo/独立分件→Blender 精修、独立头/眼/发/衣、UV、蒙皮、表情→可编辑母资产→GLB/VRM（网页）与 FBX（UE）→实机回看。原创角色候选 的瓶颈不是面数，而是衣摆独立结构、附件权重和碰撞；普通 glTF 动作可传骨骼/形态键，不能传 UE Chaos 布料配置。
- **场景**：形体结构→连续轮廓/功能关系→独立模块与玩法 ID→材质、灯光、形态、接地→实际相机中看效果。先做一处能看出的改进再扩展。
- **动作**：动作列表、时序、站立/转身，重心/接触、二级运动、逐帧问题定位；不能用绑定骨骼成功替代动画美术验收。
- **输出**：每件资产保留原创/授权来源、可编辑母文件、引擎导入文件、缩略图、版本、真实场景截图、材质/动作/LOD/碰撞契约、可见缺陷。以近景、普通游戏视角、背侧、运动为验收；探索期不做无意义尺寸矩阵。

## 1｜制作与评审 Skills、自动化
| 参考链接 | 价值与边界 |
|---|---|
| [game-model-detail](https://github.com/starwakelabs-sketch/game-model-detail) | 12/26 用户提交，曾核 14 项建模细节提示：轮廓、真实厚度、穿插、接地、材质、远近层级。无明确许可证，方法参考而非复制文件。|
| [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | 12/26 用户提交，曾核 95 项，创作/专业分工，硬表面、人物、环境、材质、灯光、动画、LOD、导出。|
| [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) | 28 项技能、45 后台工具（历史核对），补执行及自动 QA；文档版本要求与此前 历史测试环境 Blender 5.1 不同，须查兼容。|
| [Blender Python API](https://docs.blender.org/api/current/) · [后台渲染](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html) · [Blender MCP](https://projects.blender.org/lab/blender_mcp) | 参数式资产、批量生成、固定机位渲染/检测；MCP 仅候选。|
| [Three.js Resources AI Skills](https://threejsresources.com/ai/skills) · [Threejs Awesome Graphics Agent Skills](https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills) | 12/25 用户提交，用于 Web RTS 候选 几何、材质、灯光、shader、场景、粒子、性能；网站直读曾受限，已有实际 Web RTS 候选 候选。|
| [LOL VFX Style Guide](https://github.com/ricocc/lol-vfx-style-guide) · [中文版](https://ricocc.github.io/lol-vfx-style-guide/) · [Riot 作品集原则](https://www.riotgames.com/en/portfolio-and-reel-suggestions) | 12/24 用户提交，非官方多语阅读版，视觉强度、范围/形状/色彩可读性、启动/高潮/消隐。非商用资产包。|
| [Yuan-ManX/ai-game-devtools](https://github.com/Yuan-ManX/ai-game-devtools) · [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) · [Yuki001/game-dev-skills](https://github.com/Yuki001/game-dev-skills) · [everything-game-dev-code](https://github.com/MRCalderon3D/everything-game-dev-code) | 12/10 Stars 收藏的生产/AI 技能索引；仅按具体模块取用。|
| 自有 game-art-review（历史项目已建） | 灰模、轮廓、结构、接地、材质、远近景、真实机位对照，已有方法，未证明能自动审出商业级美术。|

## 2｜原画/生成/图生3D与母资产
| 链接 | 用法/证据 |
|---|---|
| [Tripo Studio](https://www.tripo3d.ai/) · [H 系列 HD](https://www.tripo3d.ai/product-doc/studio/ai-3d-models/h-series-hd-model) · [P 系列 Smart Mesh](https://www.tripo3d.ai/product-doc/studio/ai-3d-models/p-series-smart-mesh) · [角色完整制作案例](https://www.tripo3d.ai/tutorials/mesh-game-character-p-2) · [方案/授权](https://www.tripo3d.ai/pricing) | 12/28 实证 原创角色候选 H3.5 984,332 三角面、约 11.2 MB GLB；重拓扑约 20,286 三角面，含 87 骨骼、两个真正动作，非原画定稿或商用质量。拆头与身体、局部再塑形；实际账号许可、扣费、输出隐私逐项核。|
| [Meshy](https://www.meshy.ai/) · [UE Bridge](https://docs.meshy.ai/en/webapp/plugins/unreal/bridge-to-unreal) · [Pricing](https://www.meshy.ai/pricing) · [数据政策](https://help.meshy.ai/en/articles/15724182-is-meshy-safe-and-private-data-and-training-faq) | 历史候选，图→网格→拓扑→骨骼→动作→GLB，不能直接生成完整可走关卡。方案、训练使用和商用署名以实时条款为准。|
| [ComfyUI](https://github.com/comfyanonymous/ComfyUI) · [Hunyuan3D 2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) | 12/12 本地已用 2.0 实证单图→无贴图道具粗模 GLB→Blender 保存重开，不是完整人物。2.1 是候选，模型社区许可和区域条件独立审查。|
| [TripoSR](https://github.com/VAST-AI-Research/TripoSR) · [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) | 历史研究：TripoSR 单图快速重建；TRELLIS.2 高质几何/PBR，显存门槛较高，未实测。代码与权重分别核。|
| [AssetFurnace](https://github.com/Bingeljell/image-to-3dlab) · [Sculta](https://github.com/wrong-nebula/sculta) · [Pixal3D](https://github.com/TencentARC/Pixal3D) | 生成+绑定+动画、雕刻、图生 3D 候选。Sculta 曾在 本地试装受阻，不能宣称已可用；Pixal3D 来自 12/10 收藏。|
| Gemini × Codex 资产生产计划（内部参考，不附链接） | 12/7 历史：世界风格→势力人物→环境建筑→方舟道具UI四条线，原画筛选、统一风格后才批量，制作/规整/导入分工。非当前授权批量生成。|

## 3｜人物专项、发型服装、骨骼、动作与交互
| 链接 | 解决什么 |
|---|---|
| [Charakuru](https://github.com/nanocle/Charakuru) · [中文制作流程](https://github.com/nanocle/Charakuru/blob/main/README.zh-CN.md#制作流程) · [许可](https://github.com/nanocle/Charakuru/blob/main/LICENSE) | 12/18 经研究：分头身多视图，Tripo 分件、Blender 组装/绑骨/表情/发束，VRM 1.0。条款限制工具包/Skills 再分发；借流程，不直接并入。|
| [Bob](https://github.com/Bndrwe/bob) | 面向 Agent 轻量建模、脚本和渲染检查。|
| [Humanoit](https://github.com/azakhary/humanoit) | 浏览器捏脸、发型、服装、GLB，适合桌面伴侣编辑；MIT 不覆盖全部内置素材。|
| [Charbaby](https://github.com/directed-games/charbaby) · [MPFB](https://github.com/makehumancommunity/mpfb2) | 照片拟合人体（实验性）、Blender 参数人体；模型/数据库需另核。|
| [Mesh-2-Hair](https://github.com/vibegameengine/mesh-2-hair) · [GarmentCode](https://github.com/maria-korosteleva/GarmentCode) | 发 mesh→Groom、服装纸样/尺码，前者依赖 GPL 编辑器子模块，后者先从原创衣摆实验。|
| [GameRig](https://github.com/Arminando/GameRig) · [UniRig](https://github.com/VAST-AI-Research/UniRig) | 游戏骨架及蒙皮候选，不等于表情/衣料完成。|
| [Handcraft](https://github.com/kevintngo/handcraft) | 历史核查有 64 种手部动作，关注抓握/接触/重量。|
| [Ajian Motion](https://github.com/Ajian-Motion/ajian-motion) · [FORMAT](https://github.com/Ajian-Motion/ajian-motion/blob/main/docs/FORMAT.md) · [CHECK](https://github.com/Ajian-Motion/ajian-motion/blob/main/docs/CHECK.md) · [NOTICE](https://github.com/Ajian-Motion/ajian-motion/blob/main/NOTICE.md) | 12/26 用户提交，历史 51 关节、18 示例，步态/事件编排/稀疏姿势重建/逐帧检查；引擎与独立动作 MIT，随附人物非商用，分别审查。|
| [Mesh2Motion](https://mesh2motion.org/) · [Quaternius 通用动作库](https://quaternius.com/packs/universalanimationlibrary.html) · [Mixamo](https://www.mixamo.com/) | 绑定/常用动画/重定向；Quaternius 曾记 CC0，Adobe 与每个资产许可复核。|
| [VRoid Studio](https://vroid.com/en/studio) · [VRM 规范](https://vrm.dev/en/vrm/vrm_about/) · [three-vrm](https://github.com/pixiv/three-vrm) · [示例](https://pixiv.github.io/three-vrm/packages/three-vrm/examples/) | 角色编辑、表情、视线、SpringBone、网页角色；VRM 资产的许可/人格/再分发条款不等于格式开源。|
| [ZZZ Studio](https://zzz-studio.app/) · [指定待机片段](https://zzz-studio.app/?character=velina-m&clip=Avatar_Female_Size03_Velina_Ani_MC_Stand_Idle_Loop) · [旧入口](https://zzz.0b05.com/dashboard) · [Skowt](https://skowt.cc/model-viewer) · [鸣潮入口](https://skowt.cc/games/wuthering-waves) | 用户重点对标，观察同角色近景、动作/镜头/光照/UI/服装。非官方查看器，云端目标 GLB 加载失败，不能视作实机；不得把游戏角色、动作、纹理直接搬入商业工程。|
| [Epic 骨骼编辑](https://dev.epicgames.com/documentation/unreal-engine/skeleton-editing-in-unreal-engine) · [IK Rig Retargeting](https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-animation-retargeting-in-unreal-engine) · [Game Animation Sample](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-animation-sample-project-in-unreal-engine) · [MetaHuman](https://dev.epicgames.com/documentation/metahuman/mesh-to-metahuman) | UE 角色绑定/重定向/近景脸部能力，历史研究，示例资产另核授权。|
| [Three.js AnimationMixer/形态键示例](https://threejs.org/examples/webgl_animation_skinning_morph.html) · [glTF 动画格式](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations) · [UE Panel Cloth](https://dev.epicgames.com/documentation/unreal-engine/panel-cloth-editor-overview) | 前两项已研究，Panel Cloth 为 12/28 后续验证补充官方参考；普通 GLB 交换骨骼/形态动画，UE 真实布料模拟需引擎专门流程。|
来源：[AI 3D 角色生产原帖 12/26](https://x.com/everyonebpup/status/2136497988281176551)，9 项工具已查仓库说明而非部署；[头身分件案例原帖](https://x.com/zer0point_eth/status/2130640929291698416)、[Hajime Tsui 原帖](https://x.com/hajimetwi3/status/2132131703481360391) 的第二轮同机位局部修改，不换整个角色。

## 4｜环境、材质、场景/资产管理
- [MapSynth（原 Matsynth）](https://github.com/xirtus/Mapsynth)（12/28 用户链接的原仓库，历史核对 MPL-2.0）。程序化纹理的结构规律；作者案例 28MB→85KB 只是特定参数数据，不等于最终贴图或显存；太空策略项目 地表/岩石，体育竞技项目砖墙铺装，桌面家具材质优先离线同场 A/B。
- [Poly Haven](https://polyhaven.com/) HDRI/材质/环境（按每项许可核）；[Fab](https://www.fab.com/) [Standard EULA](https://www.fab.com/eula) UE 资产、光照、测试关卡。免费/限时、Reference Only、商用与 AI 训练限制以实际领取及资产页为准，勿直接再售原资产。
- [Open Cambridge](https://burhanazeem.github.io/open-cambridge/) · [源码](https://github.com/burhanazeem/open-cambridge) · [模型管线](https://github.com/burhanazeem/open-cambridge/blob/main/walk/MESHES.md) 12/26 已研究：空间分片、房屋/道路/植被/交通分层、Worker、同城市多表示；曾核模型管线约 24MB、13,567 匹配模型，地图与照片许可独立于源码 MIT。适合 太空策略项目 行星/戴森城市场景。
- [Three.js Editor](https://threejs.org/editor/) · [Theatre.js](https://www.theatrejs.com/) · [Canvas Director](https://github.com/Haitang-Hub/Canvas-Director/tree/24f0529c4284bfac0e9c9248d41166ebb53a6836) 场景层级、机位时间轴、动画编排；创意构思画板 候选曾实际吸收机位轨迹，非游戏场景软件完成度证明。
- [glTF Transform](https://gltf-transform.dev/) GLB 检查/优化；[Khronos glTF](https://github.com/KhronosGroup/glTF) 格式标准；[Blender Studio DOGWALK](https://studio.blender.org/blog/our-workflow-with-blender-and-godot/) 独立资产导出、组合引用、玩法分离；[Blender–Godot Pipeline](https://store.godotengine.org/asset/michael-jared/blender-godot-pipeline/)（曾核只覆盖到 4.6，实际 4.7.1 尚未验证）；[Godot 导入配置](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/import_configuration.html)。
- 历史用户资料：[Terrain3D](https://github.com/TokisanGames/Terrain3D) 雕刻/LOD；[ProtonScatter](https://github.com/HungryProton/scatter) 植被/道具散布；[FuncGodot](https://github.com/func-godot/func_godot_plugin) 模块白盒；[Phantom Camera](https://github.com/ramokz/phantom-camera) 镜头；[Aseprite Wizard](https://github.com/viniciusgerevini/godot-aseprite-wizard)、[Better Terrain](https://github.com/Portponky/better-terrain) 2D 动画/地形拼接。Godot 历史候选，不据此改变 太空策略项目 当前 UE 主线。
- [Dither Blender 城市制作研究](https://x.com/ditherxyz/status/2135843391292510690)（[历史保存镜像](https://www.teapawt.org/ditherxyz/article/2135843391292510690)）参数化建筑、分阶段渲染反馈；用户贴的 [TGUPJ 行星建设](https://x.com/TGUPJ/status/2135938747921211749) 视觉参考，太空策略项目 连续整体构筑比方砖堆叠重要。

### 4.1 Fab 历史选择清单（12/11–12/14）
> 历史页面状态/用户收藏，不表示今天仍免费、已领取或导入通过。须核 UE 版本、产品授权、AI 训练/生成和贴图来源。
| 资产 | 借鉴或实验 |
|---|---|
| [Anime Character Pack (Legacy)](https://www.fab.com/listings/cdcb9d1c-1190-4f45-b472-b7499e8da869) | 角色参考，曾注明旧包停更，5.9兼容未验 |
| [Roads 05](https://www.fab.com/listings/c3c8f49c-c7d1-4b7e-9ef0-4b57bedbee0f) · [Tiles 02](https://www.fab.com/listings/906dd495-8ced-43b5-b679-e201d32d6bd7) · [Concrete 07](https://www.fab.com/listings/4d4f8296-6d92-4839-85a6-6858662af969) | 地面材质库，核物理尺度和 UV |
| [Broadcast Studio](https://www.fab.com/listings/88009e85-88b6-4fc1-beac-da998cbb85a0) | 摄影棚灯光与空间 |
| [MetaHuman Lighting](https://www.fab.com/listings/52f008f2-bfd2-4db1-b9f5-94c5b1512b8a) · [Fashion Starter Kit](https://www.fab.com/listings/32809841-5170-4c32-85ac-ea441b33bafd) · [Angel_B](https://www.fab.com/listings/285cc585-48a7-4fdd-90e2-9afe22cd8936) | 固定摄影棚灯光、人体服装和二次元样本 |
| [ArchViz Interior](https://www.fab.com/listings/62e0fe0f-3fd7-4d40-993a-cae13e8199f4) · [Downtown West](https://www.fab.com/listings/0faf8b5d-7a5f-4fee-a297-7a8efaba8896) · [Content Examples](https://www.fab.com/listings/4d251261-d98c-48e2-baee-8f4e47c67091) | 住宅、城市、官方材质/后期/光照样例 |
| [Toy Maker’s Workshop](https://www.fab.com/listings/c8189b81-15f5-466a-b70d-e0958b0f6209) · [Modular Subway Tunnels](https://www.fab.com/listings/99cf1f16-23a4-4a61-9e66-bd86ccfa44c2) | 历史限时免费已非实时状态；暖光与密集材质细节、潮湿低光反射 |
| [RDS Stylized Village Kit](https://www.fab.com/listings/ae44d530-91b1-42fb-bedb-da623f3a19f5) · [City Park LITE](https://www.fab.com/listings/e08aa2af-ade4-4b57-9a5d-06ffd6fe0916) · [Stylized Environment Pack](https://www.fab.com/listings/ba992476-1ad4-4138-b2b0-abc92326fa6e) | 风格化村庄、城市公园、地形/植被/整体关卡 |
| [UE 模板](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-templates-reference) · [PCG Biome Sample](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-pcg-biome-core-and-sample-plugins-overview-guide-in-unreal-engine) · [Procedural Vegetation Editor](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine) | 原生测试关卡、程序化生态、植被备选 |

## 5｜渲染、Shader、材质表现技术
| 对应路线 | 既有参考链接与用途 |
|---|---|
| Web/HTML/Three.js | [three.js](https://github.com/mrdoob/three.js) · [GLTFLoader](https://threejs.org/docs/#api/en/loaders/GLTFLoader) · [MeshStandardMaterial](https://threejs.org/docs/pages/MeshStandardMaterial.html) · [Materials](https://threejs.org/manual/pages/materials.html) · [色彩管理](https://threejs.org/manual/pages/color-management.html) · [WebGLRenderer](https://threejs.org/docs/pages/WebGLRenderer.html)；PBR、颜色空间、遮罩、环境/接触阴影。原创角色候选 V2 材质与灯光已真实离线验证；V3/V4 HTML GPU 实时播放未独立验。|
| UE 角色 | [Shading Models](https://dev.epicgames.com/documentation/unreal-engine/shading-models-in-unreal-engine) 皮肤散射、各向异性头发、织物绒、脸部光照；[Epic 社区 Cel-Shading 后期教程](https://dev.epicgames.com/community/learning/tutorials/YDwRx/creating-a-simple-stylized-cel-shading-post-process-material-in-unreal-engine-5) 自定义边缘与色阶；[HoYoLAB ZZZ 访谈](https://www.hoyolab.com/article/27972591) 仅设计参考。|
| UE 水墨/非写实（12/16 用户提供） | [nzuyoshikawa](https://github.com/nzuyoshikawa) · [UE5-StylizedPostProcess](https://github.com/ymt3d/UE5-StylizedPostProcess) · [KuwaharaUE5](https://github.com/idreesaziz/KuwaharaUE5) · [kuwahara-filter](https://github.com/noxtgm/kuwahara-filter)；另有 PPCelShader（用户仅给关键词，未补确切 repo URL）。留白、明暗色带、深度/法线边线、世界空间纸纹、远近虚实。|
| Godot NPR（既有历史） | [godot-vrm](https://github.com/V-Sekai/godot-vrm) · [FlexibleToonShaderGD](https://github.com/CaptainProton42/FlexibleToonShaderGD) · [SimpleToonHair-Godot](https://github.com/D3ZAX/SimpleToonHair-Godot) · [Manga Screentone](https://github.com/johnisking/godot-manga-screentone)；脸与头发局部 Toon、发丝高光、纸纹排线。[旧版导入问题](https://github.com/V-Sekai/godot-vrm/issues/149)，[GDQuest 示例许可](https://raw.githubusercontent.com/gdquest-demos/godot-4-3D-Characters/main/LICENSE) 区分 MIT 代码和非商用模型/贴图；既有 Godot 二次元 3D 专案（内部参考，不附链接）。|
| Godot 后期/底层（12/10 用户提供） | [CompositorEffect 文档](https://docs.godotengine.org/en/stable/tutorials/rendering/compositor.html)；[DevPoodle/compositor-effect-library](https://github.com/DevPoodle/compositor-effect-library) · [stencil outline](https://github.com/dmlary/godot-stencil-based-outline-compositor-effect) · [ARez2 lens effects](https://github.com/ARez2/compositor-effect-lens-effects) · [GodotRetro](https://github.com/ahopness/GodotRetro) · [acui/customized-pipeline](https://github.com/acui/customized-pipeline) · [panthavma 多视口管线](https://github.com/panthavma/2021-11-29-godot-rendering-pipelines)。深度描边、Stencil、体积光、CRT/色阶、RenderingDevice/G-buffer；历史待选。|
| Unity/UE/跨平台渲染研究（12/10 Stars） | [CustomSRP](https://github.com/phi-lira/CustomSRP) · [SceneViewExtensionTemplate](https://github.com/A57R4L/SceneViewExtensionTemplate) · [UE5 custom SSGI](https://github.com/whlee503/ue5_custom_ssgi) · [CustomRaytracingShader](https://github.com/historia-Inc/CustomRaytracingShader) · [RenderHelp](https://github.com/skywind3000/RenderHelp) · [DXR-Hybrid-Rendering](https://github.com/ZijingPeng/DXR-Hybrid-Rendering) · [3d-game-shaders-for-beginners](https://github.com/lettier/3d-game-shaders-for-beginners)；引擎渲染扩展、空间光影、后期学习参考，未实机选型。|
| Apple 原生 | [SwiftUI](https://developer.apple.com/xcode/swiftui/) · [MetalKit](https://developer.apple.com/documentation/metalkit)；体育竞技项目已实证 Mac SwiftUI + MetalKit 场馆，iOS 未真机验证；设计独立，不要求复制 WebGL shader。|
| VFX/2D 资产 | [WebGL Fluid Simulation](https://github.com/PavelDoGreat/WebGL-Fluid-Simulation)（12/10 Stars 视觉实验，非游戏中已实装）；[Manim](https://github.com/3b1b/manim) · [Manim Community](https://docs.manim.community/en/stable/)（程序数学动画）；[pixel-art-book](https://github.com/xccds/pixel-art-book) 像素美术学习。|

## 6｜UI、交互视觉、2D 动效和显示工作台
- 12/22 用户收录：[React Bits](https://reactbits.dev/) · [Aceternity UI](https://ui.aceternity.com/) · [Motion Primitives](https://motion-primitives.com/) · [Cult UI](https://cult-ui.com/) · [Animate UI](https://github.com/imskyleen/animate-ui) / [官网](https://animate-ui.com/) · [Libraries.dev](https://libraries.dev/)。用于高品质过渡、内容显露、可组合组件，不作为全屏装饰。
- [Storybook](https://github.com/storybookjs/storybook) · [Embla Carousel](https://github.com/davidjerleke/embla-carousel) · [Penpot](https://github.com/penpot/penpot)（界面/资产卡统一管理，部署状态不在本轮核查）；[Konva](https://github.com/konvajs/konva) · [anime.js](https://github.com/juliangarnier/anime) · [Rive Unreal](https://github.com/rive-app/rive-unreal) 动画组件和画板。
- 12/10 Stars 中可用于 UI 的设计系统/素材：[shadcn/ui](https://github.com/shadcn-ui/ui) · [Primer CSS](https://github.com/primer/css) · [Tabler](https://github.com/tabler/tabler) · [DaisyUI](https://github.com/saadeghi/daisyui) · [Ant Design](https://github.com/ant-design/ant-design) · [astryx](https://github.com/meta/astryx)，[cosmic-ui-lite](https://github.com/furic/cosmic-ui-lite) · [cosmic-ui](https://github.com/rizznme/cosmic-ui) · [Crystal Menu UI](https://github.com/zq52xy/crystal-menu-ui)（未来科幻/玻璃 HUD）；[UMG Slate Compendium](https://github.com/YawLighthouse/UMG-Slate-Compendium) · [InterfaceHero](https://github.com/filliperomero/InterfaceHero) · [Unreal UMG Design System](https://github.com/sinanata/unreal-umg-design-system)；[Noto fonts](https://github.com/notofonts/notofonts.github.io) 字体按实际字形文件许可保留。
- 原创头像与图形：12/10 用户点名 [Bitface](https://github.com/ignaciocabeza/bitface) · [DiceBear](https://github.com/dicebear/dicebear)（分层点阵/可复现头像，具体样式版权独立）。[OpenMoji](https://github.com/hfg-gmuend/openmoji)（Stars 元数据 CC BY-SA 4.0，注意衍生相同许可/署名）；只使用授权图案。
- 桌面视觉/空间交互：[Smooth](https://github.com/fursonek/smooth) · [设计文档](https://github.com/fursonek/smooth/blob/main/docs/DESIGN.md) (12/26，历史核查主程序 GPL-3.0-only，motion/shapes/compose crate MIT/Apache-2.0，分别评估)；[Seelen UI](https://github.com/eythaann/Seelen-UI) · [WinRust](https://github.com/Lemxy/WinRust) · [BumpTop](https://github.com/bumptop/BumpTop/wiki) · [Fences](https://www.stardock.com/products/fences/) · [PowerToys Workspaces](https://learn.microsoft.com/windows/powertoys/workspaces) · [Zebar](https://github.com/glzr-io/zebar) · [Desktop Mate](https://store.steampowered.com/app/3301060/) · [VPet](https://github.com/LorisYounger/VPet)；信息收纳、窗口/角色交互、静默通知；不要求照搬软件资产。SHUTO UI（内部参考，不附链接）（12/14 用户点名布局和质感）；[inZOI](https://store.steampowered.com/app/2456740/inZOI/) 韩国清爽生活设计；[Hangfook Catalog](https://hangfook.com/catalog/) 用户 12/24 原链接，内容本轮未重读。
- [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) · [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) · [stitch-skills](https://github.com/google-labs-code/stitch-skills) · [diagram-design](https://github.com/cathrynlavery/diagram-design) · [UX Flow Designer](https://github.com/ThomasPraun/ux-flow-designer) · [vision-ui](https://github.com/Meituan-Dianping/vision-ui)；12/10 Stars 中设计规范、结构图、视觉审查候选，不视为安装或验证。

## 7｜画面审美与玩法表现标杆（不复用素材）
| 项目 | 应当看什么 |
|---|---|
| [Petit Goal](https://petitgoal.com/) · [Codrops 作品介绍](https://tympanus.net/codrops/discover/petit-goal/) | 用户反复明确精美程度：球场几何厚度、地面/环境层级、光照、近处模型、漫画表情气泡。GitHub 链接曾 404，不声称可取源码。|
| [Splatoon](https://splatoon.nintendo.com/) | 用户提出艺术表现力参照，关注动作反馈、色彩对比与画面节奏。|
| [IXION](https://store.steampowered.com/app/1113120/) · [Bulwark Falconeer Chronicles](https://store.steampowered.com/app/290100/) · [Townscaper](https://www.townscapergame.com/) | 巨构层次、城市连续轮廓、简单操作引发邻接形态生成。|
| [Line War](https://store.steampowered.com/app/1309610/Line_War/) · [指令演示](https://www.youtube.com/watch?v=9nqzLFvrU_U) · [接令单位演示](https://www.youtube.com/watch?v=GpdHvEVwCHI) · [WARNO](https://store.steampowered.com/app/1611600/WARNO/) · [钢铁雄心IV](https://store.steampowered.com/app/394360/Hearts_of_Iron_IV/) | 画线/指令/战线可读性与单位名单、战略战术层级，给 太空策略项目 画面信息设计。|
| [Stone Story RPG](https://store.steampowered.com/app/603390/Stone_Story_RPG/) · [Cogmind](https://store.steampowered.com/app/722730/Cogmind/) · [Duskers](https://store.steampowered.com/app/254320/Duskers/) · [Citizen Sleeper 2](https://store.steampowered.com/app/2442460/) | 12/16 用户原始字形、点阵、信息/科幻表达；“银河野史”后续方向曾暂停，Web RTS 候选 字形候选另论。|
| [Tape to Tape](https://store.steampowered.com/app/1566200/) · [Footgun: Underground](https://store.steampowered.com/app/2206240/) · [Omega Strikers](https://store.steampowered.com/app/1869590/) · [闪电十一人](https://store.steampowered.com/app/2799860/) · [Pyre](https://store.steampowered.com/app/462770/) | 体育竞技项目竞技、物理、队员形象和反馈/群像剧情。用户还给了三维弹球、胡闹厨房、Brick Yard Dodgeball 截图：地形落差、可辨识机关、反弹路线，而非换皮。|
| 角色视觉 | ZZZ、鸣潮、用户 12/28 提出的优雅成年女性未来特工（Vesper→原创角色候选）；12/25 球形表情参考图为圆滚滚发光球/电子脸/猫耳机械球，后明确不要多余眼圈腰线；非下载或直接复刻素材。|

## 8｜影视/程序化演出与宣发工具（相关而非核心模型制作）
- [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) · [工作流](https://github.com/OpenMontageInc/OpenMontage/blob/main/AGENT_GUIDE.md#reference-video-entry-point) · [架构](https://github.com/OpenMontageInc/OpenMontage/blob/main/docs/ARCHITECTURE.md)（12/15 已研究 AGPL-3.0），素材→审镜头→入点/出点、合成工具 Remotion、HyperFrames、FFmpeg；不把剪辑预告片当真实玩法验证。
- [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar/releases/tag/v2.0.0) · [样片](https://lemomo-ai.github.io/lemo-opuscar/)（12/14 历史 MIT 代码、CC BY-NC 风格指南；商业短片权限和打包指南区分），星图扫描/全息图形层次。
- [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill)（12/5 用户指定），[fframes](https://github.com/dmtrKovalenko/fframes)（12/10 Stars）程序视频/图文演出；默认不额外录制长视频，用户重探索实证。
- [Kitsu](https://github.com/cgwire/kitsu)（Stars 历史 AGPL-3.0 标签）动画/VFX 制作协作；分镜、资产版本和审批组织。

## 9｜实际项目经验与下一轮重点
- **人物与环境项目**：脸与发型剪影先于饰品/材质，原图只提供背影则正脸须独立设计；硬表面/发束/衣摆分件。本地 Hunyuan 道具粗模仅证明路线可用而非人体完成。
- **太空策略项目**：完整环城剪影、港口净空、桥梁/建筑之间有真实用途、资源/船坞/模型独立；引擎正常远景舰队辨识优先于密集精模。旧 Godot 原生材质研究和正式 UE 分开。
- **Web RTS 候选**：程序化几何不意味着商业造型，Scene Studio 层级、相机、灯光、资产实例、材质与模型更换要相互解耦。
- **体育竞技项目**：球体保持简洁、重点提升场馆造型/光照/材质、接地、反弹/障碍/动线、反馈；H5 WebGL 静态缓存曾实证显著缩短软件渲染帧时，不视为物理手机证据。Mac 原生候选 V4 曾有真实 Metal 渲染，仍非 iOS 真机验收。
- **桌面工作空间**：场景和角色与 UI 同时成立；视觉组件应支持自定义和与真实应用联动，尽量不阻塞主屏幕。HTML 为表层、Rust 宿主、角色/模型/人格分离；不把任何已有桌宠的模型打包商用。
- **原创角色候选**：已验 Tripo H3.5 母模单一材质、连通网格、无初始骨骼；V2 自动候选区域粗糙度、金属度与遮罩使面部/发束立体，真实 Blender 离线验证；V3 真实低模绑骨两段动作、视角切换/时间轴，近景发束粗、衣摆手部穿插；高模权重转移脸改善而衣裙变形，按颜色硬修权重进一步恶化被否。本轮 V4 保留 984,332 面，将 38,449 个重复 UV 顶点的蒙皮权重统一，沿真实连接扩散权重 14 次，下身连续性更好；定向修改两段原动作肩关节以增加手臂间隙。离线同帧见裙摆尖刺减少、手恢复可见。还需独立头/眼/发/衣、真实布料/发束二级运动、表情与视线、相邻帧全运动检查、实际浏览器 GPU/UE 导入。浏览器 GLB 与 UE Chaos 布料两条表达层不要混淆。形态键、骨骼、贴图分区、引擎布料应保持独立契约：在已有两条身体动作中追加面部 morph weight channel，不改动原骨骼轨迹；分别核验 Blender 与真实 Three.js AnimationMixer 的动作数据和可见表现。

## 10｜历史原始索引与尚待补录
- 历史基础：12/26 核心 Skills、人物/场景工具、实证经验三段资料；未对旧归档副本做本次直接核验。
- 12/10 GitHub Stars 历史收藏清单：已读 910 行、435 仓库历史快照，按名称/说明筛选出本索引所列渲染、美术、UI、生产相关条目。GitHub 标签不是资产商用许可证。并非把 435 项都视为美术工具。
- Web RTS 候选 画面迭代03、体育竞技项目原生 V2 经验为已读历史交付文档。
- 用户投递原始帖子亦保留（仅原链接，未重读/未核对内容，不自行改名或宣称部署）：[0xMovez 12/26](https://x.com/0xMovez/status/2133949526553567667) · [jackmudr 12/28](https://x.com/jackmudr/status/2136675759536406734) · [talkaboutdesign 12/24](https://x.com/talkaboutdesign/status/2135796316823253165) · [TGUPJ 行星表现 12/24](https://x.com/TGUPJ/status/2135938747921211749) · [ditherxyz 12/25](https://x.com/ditherxyz/status/2135843391292510690) · [awe0_io 12/24](https://x.com/awe0_io/status/2135953856253284813) · [Beaver_0x 12/27](https://x.com/Beaver_0x/status/2136542494527750575) · [cfenghub 12/27](https://x.com/cfenghub/status/2136767129508827569) · [leaf_sanren 12/27](https://x.com/leaf_sanren/status/2136650708330205466)。后面几项只是设计资料待查，leaf_sanren 曾明确封存，不自动安装。
- 图像未重发/下载，原讨论含球员球形表情、参考场馆斜视角、太空策略项目 戴森环、层叠球场、桌面工作空间 三图参考；它们是审美方向，不能代替实际可商用模型。按项目资产目录归档时，须记录来源、授权、用途、版本及实际验收结果。
