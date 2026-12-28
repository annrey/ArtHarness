import { X } from 'lucide-react';
import { useState } from 'react';
import { STUDIO_PRESET_IMAGES } from '../data/seedWorkspace';
import type {
  DisciplineType,
  StyleCategory,
  StyleHarness,
} from '../types/harness';
import {
  DEFAULT_COMPLIANCE_TOLERANCES,
  isDisciplineFrozen,
  isValidHex,
  normalizeHex,
} from '../utils/harnessEngine';

interface CreateHarnessModalProps {
  existingCount: number;
  onClose: () => void;
  onCreate: (harness: StyleHarness) => void;
}

const CATEGORIES: StyleCategory[] = [
  '东方美学',
  '科幻概念',
  '风格化2D',
  '影视动画',
  '写实游戏',
];

const ALL_DISCIPLINES: { value: DisciplineType; label: string }[] = [
  { value: '2D', label: '2D 视觉' },
  { value: '3D', label: '3D 渲染' },
  { value: 'SpatialAudio', label: '空间音频（已冻结 · 远期规划）' },
  { value: 'FilmGrading', label: '影视调色（已冻结 · 远期规划）' },
];

export function CreateHarnessModal({
  existingCount,
  onClose,
  onCreate,
}: CreateHarnessModalProps) {
  const [name, setName] = useState('');
  const [subtitle, setSubtitle] = useState('');
  const [category, setCategory] = useState<StyleCategory>('科幻概念');
  const [owner, setOwner] = useState('');
  const [projectScope, setProjectScope] = useState('');
  const [disciplines, setDisciplines] = useState<DisciplineType[]>([
    '2D',
    '3D',
  ]);
  const [coverImage, setCoverImage] = useState(STUDIO_PRESET_IMAGES[0].url);
  const [primaryHex, setPrimaryHex] = useState('#2D3640');
  const [structuralHex, setStructuralHex] = useState('#586573');
  const [accentHex, setAccentHex] = useState('#D97736');
  const [error, setError] = useState('');

  const toggleDiscipline = (d: DisciplineType) => {
    if (isDisciplineFrozen(d)) return;
    setDisciplines((prev) =>
      prev.includes(d)
        ? prev.length > 1
          ? prev.filter((item) => item !== d)
          : prev
        : [...prev, d]
    );
  };

  const handleUploadCover = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setCoverImage(String(reader.result ?? STUDIO_PRESET_IMAGES[0].url));
    };
    reader.readAsDataURL(file);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('请填写风格规范名称。');
      return;
    }
    if (!projectScope.trim()) {
      setError('请填写适用的游戏项目范围。');
      return;
    }
    if (
      !isValidHex(primaryHex) ||
      !isValidHex(structuralHex) ||
      !isValidHex(accentHex)
    ) {
      setError('请确认三个基础色板的 HEX 格式正确（如 #2D3640）。');
      return;
    }

    const nextNumber = String(existingCount + 1).padStart(2, '0');
    const created: StyleHarness = {
      id: `sh-${Date.now()}`,
      code: `SH-${nextNumber}`,
      name: name.trim(),
      subtitle:
        subtitle.trim() || '自定义游戏风格规范与 2D/3D 约束基准',
      category,
      status: 'draft',
      version: 'v1.0',
      updatedAt: new Date().toISOString().slice(0, 10),
      owner: owner.trim() || '美术负责人',
      projectScope: projectScope.trim(),
      coverImage,
      disciplines,
      artDirectionNote:
        subtitle.trim() ||
        '围绕 60-30-10 配色比例与统一明暗对比约束游戏 2D / 3D 资产表现。',
      palette: [
        {
          id: `sw-p-${Date.now()}`,
          name: '主环境基调',
          hex: normalizeHex(primaryHex),
          role: 'primary_canvas',
          proportion: 60,
          usageNote: '场景大面积环境与背景基色',
        },
        {
          id: `sw-s-${Date.now() + 1}`,
          name: '结构材质色',
          hex: normalizeHex(structuralHex),
          role: 'structural_surface',
          proportion: 30,
          usageNote: '建筑、道具与角色主体结构色',
        },
        {
          id: `sw-a-${Date.now() + 2}`,
          name: '焦点引导色',
          hex: normalizeHex(accentHex),
          role: 'accent_focal',
          proportion: 10,
          usageNote: '关键交互点、视觉焦点与光源点缀',
        },
      ],
      rules2D: {
        lineworkStyle: '依据参考帧统一线条粗细与边缘锐度',
        brushTexture: '保持统一表面笔触与细微颗粒质感',
        luminanceMin: 12,
        luminanceMax: 84,
        grainIntensity: 24,
        maxColorDriftDeltaE: 14,
        forbiddenMotifs: ['未授权高饱和霓虹色', '无层次死黑阴影'],
      },
      rules3D: {
        shaderPipeline: 'ACEScg 物理 PBR 标准管线',
        roughnessMin: 0.4,
        roughnessMax: 0.88,
        metallicMax: 0.35,
        textureBudget: '2K',
        lightingKeyStyle: '主次明确的方向光与受控环境补光',
        fogDensity: 0.35,
      },
      rulesAudio: {
        spatializer: '（P0 已冻结 · 远期规划）',
        rt60Min: 0.8,
        rt60Max: 2.2,
        targetLufs: -18,
        lufsTolerance: 2.0,
        eqProfile: '平衡全频',
        attenuationCurve: '对数自然衰减',
        foleyPalette: [],
        forbiddenAudioCues: [],
      },
      tolerances: { ...DEFAULT_COMPLIANCE_TOLERANCES },
      references: [
        {
          id: `ref-init-${Date.now()}`,
          title: `${name.trim()} · 初始定调帧`,
          imageUrl: coverImage,
          sourceNote: '新建规范初始主图',
          focusArea: '整体光影与色彩比例基准',
        },
      ],
    };

    onCreate(created);
    onClose();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-harness-title"
      className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="bg-[#111114] border border-[#28272D] rounded-lg w-full max-w-2xl overflow-hidden">
        <div className="px-6 py-4 border-b border-[#222126] flex items-center justify-between">
          <div>
            <h2
              id="create-harness-title"
              className="font-editorial text-xl font-semibold text-[#F4F1EA]"
            >
              新建美术风格约束规范（Style Harness）
            </h2>
            <p className="text-xs text-[#8E8A84] mt-0.5">
              建立画风分类、60-30-10 配色与 2D/3D/空间音频约束基线
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭新建弹窗"
            className="w-9 h-9 inline-flex items-center justify-center rounded-md border border-[#26252B] text-[#8E8A84] hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label
                htmlFor="create-harness-name"
                className="block text-xs text-[#9E9992] mb-1.5"
              >
                风格规范名称 *
              </label>
              <input
                id="create-harness-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="例如：版画木刻 · 暗黑童话 2D"
                className="w-full h-10 px-3 text-sm bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>

            <div>
              <label
                htmlFor="create-harness-category"
                className="block text-xs text-[#9E9992] mb-1.5"
              >
                画风分类
              </label>
              <select
                id="create-harness-category"
                value={category}
                onChange={(e) => setCategory(e.target.value as StyleCategory)}
                className="w-full h-10 px-3 text-sm bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="create-harness-scope"
                className="block text-xs text-[#9E9992] mb-1.5"
              >
                适用项目范围 *
              </label>
              <input
                id="create-harness-scope"
                type="text"
                value={projectScope}
                onChange={(e) => setProjectScope(e.target.value)}
                placeholder="例如：横版解谜游戏《林间灯》"
                className="w-full h-10 px-3 text-sm bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>

            <div>
              <label
                htmlFor="create-harness-owner"
                className="block text-xs text-[#9E9992] mb-1.5"
              >
                责任美术指导
              </label>
              <input
                id="create-harness-owner"
                type="text"
                value={owner}
                onChange={(e) => setOwner(e.target.value)}
                placeholder="例如：陈主美"
                className="w-full h-10 px-3 text-sm bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="create-harness-subtitle"
              className="block text-xs text-[#9E9992] mb-1.5"
            >
              核心视觉与听觉特征摘要
            </label>
            <input
              id="create-harness-subtitle"
              type="text"
              value={subtitle}
              onChange={(e) => setSubtitle(e.target.value)}
              placeholder="例如：粗犷刀刻纹理、高对比暖烛光与干脆木质近场拟音"
              className="w-full h-10 px-3 text-sm bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
            />
          </div>

          {/* Target Disciplines */}
          <div className="space-y-2">
            <span className="block text-xs text-[#9E9992]">约束覆盖管线</span>
            <div className="flex flex-wrap gap-2">
              {ALL_DISCIPLINES.map((d) => {
                const frozen = isDisciplineFrozen(d.value);
                const selected = disciplines.includes(d.value);
                return (
                  <button
                    key={d.value}
                    type="button"
                    disabled={frozen}
                    aria-pressed={selected}
                    onClick={() => toggleDiscipline(d.value)}
                    className={`px-3 py-1.5 text-xs font-medium rounded-sm border transition-colors ${
                      frozen
                        ? 'bg-[#0B0B0D] border-[#1F1E24] text-[#5C5A56] cursor-not-allowed'
                        : selected
                        ? 'bg-[#F4F1EA] border-[#F4F1EA] text-[#0A0A0B]'
                        : 'bg-[#0C0C0E] border-[#26252B] text-[#8E8A84] hover:text-[#F4F1EA]'
                    }`}
                  >
                    {d.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* 60-30-10 Live Ribbon + Swatch Pickers */}
          <div className="space-y-2.5">
            <span className="block text-xs text-[#9E9992]">
              初始 60-30-10 配色基线
            </span>
            <div className="flex h-4 w-full gap-0.5 rounded-[2px] overflow-hidden">
              <span
                style={{
                  backgroundColor: isValidHex(primaryHex)
                    ? normalizeHex(primaryHex)
                    : '#2D3640',
                  flexGrow: 60,
                }}
              />
              <span
                style={{
                  backgroundColor: isValidHex(structuralHex)
                    ? normalizeHex(structuralHex)
                    : '#586573',
                  flexGrow: 30,
                }}
              />
              <span
                style={{
                  backgroundColor: isValidHex(accentHex)
                    ? normalizeHex(accentHex)
                    : '#D97736',
                  flexGrow: 10,
                }}
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              {[
                {
                  id: 'create-hex-60',
                  label: '60% 主环境',
                  val: primaryHex,
                  set: setPrimaryHex,
                },
                {
                  id: 'create-hex-30',
                  label: '30% 结构色',
                  val: structuralHex,
                  set: setStructuralHex,
                },
                {
                  id: 'create-hex-10',
                  label: '10% 点缀色',
                  val: accentHex,
                  set: setAccentHex,
                },
              ].map((item) => (
                <div key={item.id} className="space-y-1">
                  <label
                    htmlFor={item.id}
                    className="block text-[11px] text-[#8E8A84]"
                  >
                    {item.label}
                  </label>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="color"
                      aria-label={`${item.label} 取色`}
                      value={
                        isValidHex(item.val) ? normalizeHex(item.val) : '#2D3640'
                      }
                      onChange={(e) => item.set(e.target.value.toUpperCase())}
                      className="w-8 h-8 rounded-sm border border-[#26252B] bg-transparent cursor-pointer shrink-0"
                    />
                    <input
                      id={item.id}
                      type="text"
                      value={item.val}
                      onChange={(e) => item.set(e.target.value.toUpperCase())}
                      className="w-full h-8 px-2 text-xs font-mono bg-[#0C0C0E] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Cover Artwork Picker */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs text-[#9E9992]">主定调参考图</span>
              <label className="text-xs text-[#F4F1EA] hover:underline underline-offset-4 cursor-pointer">
                上传自定义本地图
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleUploadCover}
                  className="hidden"
                />
              </label>
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
              {STUDIO_PRESET_IMAGES.map((preset) => {
                const selected = coverImage === preset.url;
                return (
                  <button
                    key={preset.url}
                    type="button"
                    onClick={() => setCoverImage(preset.url)}
                    title={preset.label}
                    aria-label={`选用参考图 ${preset.label}`}
                    className={`aspect-[4/3] rounded-sm overflow-hidden border-2 transition-colors ${
                      selected
                        ? 'border-[#F4F1EA]'
                        : 'border-transparent hover:border-[#46444E]'
                    }`}
                  >
                    <img
                      src={preset.url}
                      alt={preset.label}
                      className="w-full h-full object-cover"
                    />
                  </button>
                );
              })}
            </div>
          </div>

          {error && (
            <p role="alert" className="text-xs text-[#E57373]">
              {error}
            </p>
          )}

          <div className="pt-3 border-t border-[#222126] flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs text-[#C6C1B9] border border-[#28272D] hover:border-[#46444E] rounded-md transition-colors"
            >
              取消
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors"
            >
              创建风格规范
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
