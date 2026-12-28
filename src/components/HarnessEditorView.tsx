import {
  ArrowUpRight,
  Check,
  Copy,
  FileCode2,
  Plus,
  Square,
  Trash2,
  Volume2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type {
  HarnessStatus,
  ProjectAsset,
  SpatialEQProfile,
  StyleHarness,
} from '../types/harness';
import {
  computeHarnessStats,
  evaluateAssetCompliance,
  formatDisciplineLabel,
  formatHarnessAsMarkdown,
  formatStatusLabel,
  getHarnessSignatureHex,
} from '../utils/harnessEngine';
import {
  playSpatialPreview,
  stopSpatialPreview,
} from '../utils/spatialAudioPreview';
import { ResilientImage } from './ResilientImage';

interface HarnessEditorViewProps {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  activeHarnessId: string;
  onSelectHarness: (id: string) => void;
  onUpdateHarness: (
    harnessId: string,
    updater: (h: StyleHarness) => StyleHarness
  ) => void;
  onDeleteHarness: (harnessId: string) => void;
  onJumpToAssets: (harnessId: string) => void;
}

type ChannelTab = '2D' | '3D' | 'SpatialAudio';

const EQ_PROFILES: SpatialEQProfile[] = [
  '温暖中频',
  '低频滚降',
  '空气感高频',
  '暗沉电影低切',
  '平衡全频',
];

const ATTENUATION_CURVES = [
  '对数自然衰减',
  '线性近场聚焦',
  '自定义环境遮蔽',
] as const;

const TEXTURE_BUDGETS = ['512px', '1K', '2K', '4K'] as const;

export function HarnessEditorView({
  harnesses,
  assets,
  activeHarnessId,
  onSelectHarness,
  onUpdateHarness,
  onDeleteHarness,
  onJumpToAssets,
}: HarnessEditorViewProps) {
  const [channel, setChannel] = useState<ChannelTab>('2D');
  const [newForbidden2D, setNewForbidden2D] = useState('');
  const [newFoleyCue, setNewFoleyCue] = useState('');
  const [newForbiddenAudio, setNewForbiddenAudio] = useState('');
  const [copiedSpec, setCopiedSpec] = useState(false);
  const [isAuditioning, setIsAuditioning] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const activeHarness = useMemo(
    () =>
      harnesses.find((h) => h.id === activeHarnessId) ?? harnesses[0] ?? null,
    [harnesses, activeHarnessId]
  );

  useEffect(() => {
    setConfirmDelete(false);
    stopSpatialPreview();
    setIsAuditioning(false);
  }, [activeHarness?.id]);

  useEffect(() => {
    return () => {
      stopSpatialPreview();
    };
  }, []);

  if (!activeHarness) {
    return (
      <div className="py-16 text-center border border-[#222126] rounded-md text-sm text-[#9E9992]">
        请先创建一套风格规范以配置 2D / 3D / 空间音频约束。
      </div>
    );
  }

  const linkedAssets = assets.filter((a) => a.harnessId === activeHarness.id);
  const stats = computeHarnessStats(activeHarness, assets);
  const sigHex = getHarnessSignatureHex(activeHarness);

  const handleCopyMarkdown = () => {
    const md = formatHarnessAsMarkdown(activeHarness, linkedAssets);
    navigator.clipboard?.writeText(md).catch(() => {});
    setCopiedSpec(true);
    window.setTimeout(() => setCopiedSpec(false), 1800);
  };

  const handleDownloadHarnessJson = () => {
    const payload = JSON.stringify(
      {
        schema: 'style-harness-contract/v1',
        harness: activeHarness,
        linkedAssetIds: linkedAssets.map((a) => a.assetCode),
      },
      null,
      2
    );
    const blob = new Blob([payload], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${activeHarness.code.toLowerCase()}-harness.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleToggleAudioPreview = () => {
    if (isAuditioning) {
      stopSpatialPreview();
      setIsAuditioning(false);
      return;
    }
    setIsAuditioning(true);
    playSpatialPreview(activeHarness.rulesAudio, () => {
      setIsAuditioning(false);
    });
  };

  // Real-time 2D monitor grading filter derived from user sliders
  const lumSpan = Math.max(
    15,
    activeHarness.rules2D.luminanceMax - activeHarness.rules2D.luminanceMin
  );
  const liveContrast = Number((0.72 + (lumSpan / 100) * 0.52).toFixed(2));
  const liveBrightness = Number(
    (
      0.78 +
      ((activeHarness.rules2D.luminanceMin + activeHarness.rules2D.luminanceMax) /
        200) *
        0.44
    ).toFixed(2)
  );

  // Compute SVG decay polyline for RT60 visualization
  const rt60Avg =
    (activeHarness.rulesAudio.rt60Min + activeHarness.rulesAudio.rt60Max) / 2;
  const decayPoints = Array.from({ length: 24 }, (_, idx) => {
    const t = (idx / 23) * 5;
    const amp = Math.exp((-3 * t) / Math.max(0.25, rt60Avg));
    const x = 16 + (t / 5) * 268;
    const y = 78 - amp * 62;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

  return (
    <div className="space-y-10">
      {/* Top Cinema Filmstrip Plate Selector */}
      <section aria-label="风格规范胶片选择器" className="space-y-3">
        <div className="flex items-center justify-between text-xs text-[#8E8A84]">
          <span>多模态约束工坊 · 选择胶片定调规范</span>
          <span className="font-mono tabular-nums">
            共 {harnesses.length} 套规范 · 参数修改即时作用于绑定资产
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {harnesses.map((h) => {
            const isSelected = h.id === activeHarness.id;
            const hStats = computeHarnessStats(h, assets);
            const hSig = getHarnessSignatureHex(h);
            return (
              <button
                key={h.id}
                type="button"
                onClick={() => onSelectHarness(h.id)}
                aria-current={isSelected ? 'true' : undefined}
                style={isSelected ? { borderColor: hSig } : undefined}
                className={`group text-left rounded-sm overflow-hidden border transition-colors ${
                  isSelected
                    ? 'bg-[#16151A]'
                    : 'bg-[#101013] border-[#222126] hover:border-[#3A3842]'
                }`}
              >
                <div className="relative aspect-[16/10] w-full overflow-hidden">
                  <ResilientImage
                    src={h.coverImage}
                    alt={h.name}
                    className={`w-full h-full object-cover transition-opacity ${
                      isSelected ? 'opacity-100' : 'opacity-65 group-hover:opacity-90'
                    }`}
                  />
                  <span className="absolute bottom-1.5 left-2 text-[10px] font-mono text-white/90 bg-black/55 px-1.5 py-0.5 rounded-[2px]">
                    {h.code}
                  </span>
                </div>
                <div className="p-2.5 space-y-0.5">
                  <div className="text-xs font-medium text-[#F4F1EA] truncate">
                    {h.name}
                  </div>
                  <div className="text-[10px] text-[#8E8A84] tabular-nums">
                    {hStats.totalAssets} 资产
                    {hStats.violationCount > 0 && (
                      <span className="text-[#E57373] ml-1">
                        · {hStats.violationCount} 偏离
                      </span>
                    )}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Editorial Header + Channel Navigation */}
      <section className="pb-6 border-b border-[#222126] space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
          <div className="space-y-1.5">
            <div className="text-xs font-mono text-[#8E8A84]">
              {activeHarness.code} · {activeHarness.category} ·{' '}
              {activeHarness.version} · {formatStatusLabel(activeHarness.status)}
            </div>
            <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">
              {activeHarness.name}
            </h1>
            <p className="text-xs text-[#9E9992]">{activeHarness.projectScope}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <label htmlFor="harness-status-select" className="sr-only">
              规范状态
            </label>
            <select
              id="harness-status-select"
              value={activeHarness.status}
              onChange={(e) =>
                onUpdateHarness(activeHarness.id, (h) => ({
                  ...h,
                  status: e.target.value as HarnessStatus,
                }))
              }
              className="h-9 px-3 text-xs bg-[#121215] border border-[#28272D] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
            >
              <option value="draft">探索草稿</option>
              <option value="review">团队评审中</option>
              <option value="locked">已冻结生效</option>
            </select>

            <button
              type="button"
              onClick={handleCopyMarkdown}
              className="inline-flex items-center gap-1.5 h-9 px-3 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              {copiedSpec ? (
                <Check className="w-3.5 h-3.5 text-[#7EC89B]" />
              ) : (
                <Copy className="w-3.5 h-3.5" />
              )}
              <span>{copiedSpec ? '已复制手册' : '复制 Markdown'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadHarnessJson}
              className="inline-flex items-center gap-1.5 h-9 px-3 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              <FileCode2 className="w-3.5 h-3.5" aria-hidden="true" />
              <span>导出 JSON 契约</span>
            </button>

            {harnesses.length > 1 &&
              (!confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  aria-label={`删除规范 ${activeHarness.name}`}
                  className="h-9 w-9 inline-flex items-center justify-center text-[#8E8A84] hover:text-[#E57373] border border-[#28272D] rounded-md transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    onDeleteHarness(activeHarness.id);
                    setConfirmDelete(false);
                  }}
                  className="h-9 px-3 text-xs font-medium text-white bg-[#B93838] hover:bg-[#9E2B2B] rounded-md transition-colors whitespace-nowrap"
                >
                  确认删除
                </button>
              ))}
          </div>
        </div>

        {/* Art Direction Statement */}
        <div className="space-y-1.5">
          <label
            htmlFor="art-direction-note"
            className="block text-[11px] text-[#8E8A84]"
          >
            艺术指导总纲与制片红线
          </label>
          <textarea
            id="art-direction-note"
            rows={2}
            value={activeHarness.artDirectionNote}
            onChange={(e) =>
              onUpdateHarness(activeHarness.id, (h) => ({
                ...h,
                artDirectionNote: e.target.value,
              }))
            }
            className="w-full px-3.5 py-2.5 text-sm bg-[#111114] border border-[#242329] text-[#EAE6DD] rounded-md focus:outline-none focus:border-[#F4F1EA] resize-none leading-relaxed"
          />
        </div>

        {/* Channel Switcher + Live Compliance Counter */}
        <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
          <div
            role="tablist"
            aria-label="多模态约束通道"
            className="flex items-center gap-6"
          >
            {(
              [
                { id: '2D', label: '01 · 2D 视觉与笔触' },
                { id: '3D', label: '02 · 3D 渲染与 PBR' },
                { id: 'SpatialAudio', label: '03 · 空间音频与声景' },
              ] as const
            ).map((tab) => {
              const active = channel === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setChannel(tab.id)}
                  className={`relative pb-2 text-xs sm:text-sm font-medium transition-colors whitespace-nowrap ${
                    active
                      ? 'text-[#F4F1EA]'
                      : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                  }`}
                >
                  {tab.label}
                  {active && (
                    <span
                      aria-hidden="true"
                      style={{ backgroundColor: sigHex }}
                      className="absolute inset-x-0 bottom-0 h-[2px]"
                    />
                  )}
                </button>
              );
            })}
          </div>

          <div className="text-xs text-[#8E8A84] tabular-nums">
            已绑定{' '}
            <span className="font-mono text-[#F4F1EA]">
              {stats.totalAssets}
            </span>{' '}
            资产 ·{' '}
            <span className="text-[#7EC89B]">{stats.compliantCount} 合规</span>{' '}
            ·{' '}
            <span className="text-[#E6B85C]">{stats.warningCount} 待修</span> ·{' '}
            <span className="text-[#E57373]">{stats.violationCount} 偏离</span>
          </div>
        </div>
      </section>

      {/* Main Split Darkroom Stage: Left Controls (7 cols) + Right Live Monitor (5 cols) */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-start">
        {/* LEFT: Tactile Channel Parameters */}
        <div className="lg:col-span-7 space-y-6">
          {channel === '2D' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="rule-2d-linework"
                    className="block text-xs text-[#9E9992] mb-1.5"
                  >
                    线条与轮廓规范
                  </label>
                  <input
                    id="rule-2d-linework"
                    type="text"
                    value={activeHarness.rules2D.lineworkStyle}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules2D: { ...h.rules2D, lineworkStyle: e.target.value },
                      }))
                    }
                    className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-2d-brush"
                    className="block text-xs text-[#9E9992] mb-1.5"
                  >
                    笔触与纸面质感
                  </label>
                  <input
                    id="rule-2d-brush"
                    type="text"
                    value={activeHarness.rules2D.brushTexture}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules2D: { ...h.rules2D, brushTexture: e.target.value },
                      }))
                    }
                    className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                </div>
              </div>

              {/* Tonal Sliders */}
              <div className="space-y-5 pt-4 border-t border-[#222126]">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                  <div>
                    <label
                      htmlFor="rule-2d-lum-min"
                      className="flex justify-between text-xs text-[#9E9992] mb-2"
                    >
                      <span>暗部下限（防死黑）</span>
                      <span className="font-mono tabular-nums text-[#F4F1EA]">
                        {activeHarness.rules2D.luminanceMin}%
                      </span>
                    </label>
                    <input
                      id="rule-2d-lum-min"
                      type="range"
                      min={0}
                      max={60}
                      value={activeHarness.rules2D.luminanceMin}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rules2D: {
                            ...h.rules2D,
                            luminanceMin: Math.min(
                              val,
                              h.rules2D.luminanceMax - 5
                            ),
                          },
                        }));
                      }}
                      className="w-full"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="rule-2d-lum-max"
                      className="flex justify-between text-xs text-[#9E9992] mb-2"
                    >
                      <span>高光上限（防过曝）</span>
                      <span className="font-mono tabular-nums text-[#F4F1EA]">
                        {activeHarness.rules2D.luminanceMax}%
                      </span>
                    </label>
                    <input
                      id="rule-2d-lum-max"
                      type="range"
                      min={40}
                      max={100}
                      value={activeHarness.rules2D.luminanceMax}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rules2D: {
                            ...h.rules2D,
                            luminanceMax: Math.max(
                              val,
                              h.rules2D.luminanceMin + 5
                            ),
                          },
                        }));
                      }}
                      className="w-full"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="rule-2d-grain"
                      className="flex justify-between text-xs text-[#9E9992] mb-2"
                    >
                      <span>胶片 / 纸纹颗粒强度</span>
                      <span className="font-mono tabular-nums text-[#F4F1EA]">
                        {activeHarness.rules2D.grainIntensity}%
                      </span>
                    </label>
                    <input
                      id="rule-2d-grain"
                      type="range"
                      min={0}
                      max={100}
                      value={activeHarness.rules2D.grainIntensity}
                      onChange={(e) =>
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rules2D: {
                            ...h.rules2D,
                            grainIntensity: Number(e.target.value),
                          },
                        }))
                      }
                      className="w-full"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="rule-2d-delta-e"
                      className="flex justify-between text-xs text-[#9E9992] mb-2"
                    >
                      <span>色板最大偏差容差 ΔE</span>
                      <span className="font-mono tabular-nums text-[#F4F1EA]">
                        ≤ {activeHarness.rules2D.maxColorDriftDeltaE}
                      </span>
                    </label>
                    <input
                      id="rule-2d-delta-e"
                      type="range"
                      min={6}
                      max={35}
                      value={activeHarness.rules2D.maxColorDriftDeltaE}
                      onChange={(e) =>
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rules2D: {
                            ...h.rules2D,
                            maxColorDriftDeltaE: Number(e.target.value),
                          },
                        }))
                      }
                      className="w-full"
                    />
                  </div>
                </div>
              </div>

              {/* Forbidden Motifs */}
              <div className="space-y-3 pt-4 border-t border-[#222126]">
                <div className="text-xs font-medium text-[#EAE6DD]">
                  禁用视觉表现条款（评审红线）
                </div>
                <ul className="divide-y divide-[#222126]">
                  {activeHarness.rules2D.forbiddenMotifs.map((motif, idx) => (
                    <li
                      key={`${motif}-${idx}`}
                      className="py-2.5 flex items-center justify-between gap-3 text-xs text-[#D8D4CC]"
                    >
                      <span>{motif}</span>
                      <button
                        type="button"
                        aria-label={`移除禁用条款 ${motif}`}
                        onClick={() =>
                          onUpdateHarness(activeHarness.id, (h) => ({
                            ...h,
                            rules2D: {
                              ...h.rules2D,
                              forbiddenMotifs: h.rules2D.forbiddenMotifs.filter(
                                (_, i) => i !== idx
                              ),
                            },
                          }))
                        }
                        className="text-[#7C7872] hover:text-[#E57373] transition-colors"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </li>
                  ))}
                </ul>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const val = newForbidden2D.trim();
                    if (!val) return;
                    onUpdateHarness(activeHarness.id, (h) => ({
                      ...h,
                      rules2D: {
                        ...h.rules2D,
                        forbiddenMotifs: [...h.rules2D.forbiddenMotifs, val],
                      },
                    }));
                    setNewForbidden2D('');
                  }}
                  className="flex gap-2 pt-1"
                >
                  <input
                    type="text"
                    aria-label="新增 2D 禁用表现条款"
                    value={newForbidden2D}
                    onChange={(e) => setNewForbidden2D(e.target.value)}
                    placeholder="新增禁用条款，例如：禁止使用高饱和紫青霓虹光晕"
                    className="flex-1 h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1 px-3.5 h-9 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md whitespace-nowrap"
                  >
                    <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>添加</span>
                  </button>
                </form>
              </div>
            </div>
          )}

          {channel === '3D' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="rule-3d-shader"
                    className="block text-xs text-[#9E9992] mb-1.5"
                  >
                    着色器与渲染管线
                  </label>
                  <input
                    id="rule-3d-shader"
                    type="text"
                    value={activeHarness.rules3D.shaderPipeline}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: { ...h.rules3D, shaderPipeline: e.target.value },
                      }))
                    }
                    className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-3d-lighting"
                    className="block text-xs text-[#9E9992] mb-1.5"
                  >
                    布光与环境雾基调
                  </label>
                  <input
                    id="rule-3d-lighting"
                    type="text"
                    value={activeHarness.rules3D.lightingKeyStyle}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: {
                          ...h.rules3D,
                          lightingKeyStyle: e.target.value,
                        },
                      }))
                    }
                    className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-4 border-t border-[#222126]">
                <div>
                  <label
                    htmlFor="rule-3d-rough-min"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>PBR 粗糙度下限（最光滑边界）</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rules3D.roughnessMin.toFixed(2)}
                    </span>
                  </label>
                  <input
                    id="rule-3d-rough-min"
                    type="range"
                    min={0.05}
                    max={0.9}
                    step={0.02}
                    value={activeHarness.rules3D.roughnessMin}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: {
                          ...h.rules3D,
                          roughnessMin: Math.min(
                            val,
                            Number((h.rules3D.roughnessMax - 0.05).toFixed(2))
                          ),
                        },
                      }));
                    }}
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-3d-rough-max"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>PBR 粗糙度上限（最哑光边界）</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rules3D.roughnessMax.toFixed(2)}
                    </span>
                  </label>
                  <input
                    id="rule-3d-rough-max"
                    type="range"
                    min={0.15}
                    max={1.0}
                    step={0.02}
                    value={activeHarness.rules3D.roughnessMax}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: {
                          ...h.rules3D,
                          roughnessMax: Math.max(
                            val,
                            Number((h.rules3D.roughnessMin + 0.05).toFixed(2))
                          ),
                        },
                      }));
                    }}
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-3d-metallic"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>金属度上限（Metallic Max）</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rules3D.metallicMax.toFixed(2)}
                    </span>
                  </label>
                  <input
                    id="rule-3d-metallic"
                    type="range"
                    min={0}
                    max={1}
                    step={0.02}
                    value={activeHarness.rules3D.metallicMax}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: {
                          ...h.rules3D,
                          metallicMax: Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-3d-fog"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>体积雾气浓度（Atmospheric Fog）</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {Math.round(activeHarness.rules3D.fogDensity * 100)}%
                    </span>
                  </label>
                  <input
                    id="rule-3d-fog"
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={activeHarness.rules3D.fogDensity}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rules3D: {
                          ...h.rules3D,
                          fogDensity: Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full"
                  />
                </div>
              </div>

              <div className="pt-4 border-t border-[#222126] flex items-center justify-between gap-4">
                <label
                  htmlFor="rule-3d-texture"
                  className="text-xs text-[#9E9992]"
                >
                  贴图分辨率预算上限
                </label>
                <select
                  id="rule-3d-texture"
                  value={activeHarness.rules3D.textureBudget}
                  onChange={(e) =>
                    onUpdateHarness(activeHarness.id, (h) => ({
                      ...h,
                      rules3D: {
                        ...h.rules3D,
                        textureBudget: e.target
                          .value as (typeof TEXTURE_BUDGETS)[number],
                      },
                    }))
                  }
                  className="h-9 px-3 text-xs font-mono bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md"
                >
                  {TEXTURE_BUDGETS.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          {channel === 'SpatialAudio' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="rule-audio-spatializer"
                    className="block text-xs text-[#9E9992] mb-1.5"
                  >
                    空间化音频引擎 / 混音规格
                  </label>
                  <input
                    id="rule-audio-spatializer"
                    type="text"
                    value={activeHarness.rulesAudio.spatializer}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          spatializer: e.target.value,
                        },
                      }))
                    }
                    className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="rule-audio-eq"
                      className="block text-xs text-[#9E9992] mb-1.5"
                    >
                      频响倾向
                    </label>
                    <select
                      id="rule-audio-eq"
                      value={activeHarness.rulesAudio.eqProfile}
                      onChange={(e) =>
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rulesAudio: {
                            ...h.rulesAudio,
                            eqProfile: e.target.value as SpatialEQProfile,
                          },
                        }))
                      }
                      className="w-full h-10 px-2.5 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md"
                    >
                      {EQ_PROFILES.map((eq) => (
                        <option key={eq} value={eq}>
                          {eq}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="rule-audio-attenuation"
                      className="block text-xs text-[#9E9992] mb-1.5"
                    >
                      衰减模型
                    </label>
                    <select
                      id="rule-audio-attenuation"
                      value={activeHarness.rulesAudio.attenuationCurve}
                      onChange={(e) =>
                        onUpdateHarness(activeHarness.id, (h) => ({
                          ...h,
                          rulesAudio: {
                            ...h.rulesAudio,
                            attenuationCurve: e.target
                              .value as (typeof ATTENUATION_CURVES)[number],
                          },
                        }))
                      }
                      className="w-full h-10 px-2.5 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md"
                    >
                      {ATTENUATION_CURVES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-4 border-t border-[#222126]">
                <div>
                  <label
                    htmlFor="rule-audio-rt60-min"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>混响时间 RT60 下限</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rulesAudio.rt60Min.toFixed(1)}s
                    </span>
                  </label>
                  <input
                    id="rule-audio-rt60-min"
                    type="range"
                    min={0.2}
                    max={4.0}
                    step={0.1}
                    value={activeHarness.rulesAudio.rt60Min}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          rt60Min: Math.min(
                            val,
                            Number((h.rulesAudio.rt60Max - 0.2).toFixed(1))
                          ),
                        },
                      }));
                    }}
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-audio-rt60-max"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>混响时间 RT60 上限</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rulesAudio.rt60Max.toFixed(1)}s
                    </span>
                  </label>
                  <input
                    id="rule-audio-rt60-max"
                    type="range"
                    min={0.5}
                    max={5.0}
                    step={0.1}
                    value={activeHarness.rulesAudio.rt60Max}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          rt60Max: Math.max(
                            val,
                            Number((h.rulesAudio.rt60Min + 0.2).toFixed(1))
                          ),
                        },
                      }));
                    }}
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-audio-lufs"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>母带目标响度</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      {activeHarness.rulesAudio.targetLufs} LUFS
                    </span>
                  </label>
                  <input
                    id="rule-audio-lufs"
                    type="range"
                    min={-28}
                    max={-10}
                    step={1}
                    value={activeHarness.rulesAudio.targetLufs}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          targetLufs: Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full"
                  />
                </div>

                <div>
                  <label
                    htmlFor="rule-audio-lufs-tol"
                    className="flex justify-between text-xs text-[#9E9992] mb-2"
                  >
                    <span>响度容差（± dB）</span>
                    <span className="font-mono tabular-nums text-[#F4F1EA]">
                      ± {activeHarness.rulesAudio.lufsTolerance.toFixed(1)} dB
                    </span>
                  </label>
                  <input
                    id="rule-audio-lufs-tol"
                    type="range"
                    min={0.5}
                    max={4.0}
                    step={0.5}
                    value={activeHarness.rulesAudio.lufsTolerance}
                    onChange={(e) =>
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          lufsTolerance: Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full"
                  />
                </div>
              </div>

              {/* Foley & Forbidden Audio Lists */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-4 border-t border-[#222126]">
                <div className="space-y-2.5">
                  <div className="text-xs font-medium text-[#EAE6DD]">
                    推荐拟音与声源质感
                  </div>
                  <ul className="divide-y divide-[#222126]">
                    {activeHarness.rulesAudio.foleyPalette.map((cue, idx) => (
                      <li
                        key={`${cue}-${idx}`}
                        className="py-2 flex items-center justify-between text-xs text-[#D8D4CC]"
                      >
                        <span>{cue}</span>
                        <button
                          type="button"
                          aria-label={`移除拟音素材 ${cue}`}
                          onClick={() =>
                            onUpdateHarness(activeHarness.id, (h) => ({
                              ...h,
                              rulesAudio: {
                                ...h.rulesAudio,
                                foleyPalette: h.rulesAudio.foleyPalette.filter(
                                  (_, i) => i !== idx
                                ),
                              },
                            }))
                          }
                          className="text-[#7C7872] hover:text-[#E57373]"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </li>
                    ))}
                  </ul>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const v = newFoleyCue.trim();
                      if (!v) return;
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          foleyPalette: [...h.rulesAudio.foleyPalette, v],
                        },
                      }));
                      setNewFoleyCue('');
                    }}
                    className="flex gap-2"
                  >
                    <input
                      type="text"
                      aria-label="新增推荐声源质感"
                      value={newFoleyCue}
                      onChange={(e) => setNewFoleyCue(e.target.value)}
                      placeholder="添加推荐拟音..."
                      className="flex-1 h-8 px-2.5 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md"
                    />
                    <button
                      type="submit"
                      className="px-3 h-8 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] rounded-md"
                    >
                      添加
                    </button>
                  </form>
                </div>

                <div className="space-y-2.5">
                  <div className="text-xs font-medium text-[#EAE6DD]">
                    禁用声音表现条款
                  </div>
                  <ul className="divide-y divide-[#222126]">
                    {activeHarness.rulesAudio.forbiddenAudioCues.map(
                      (cue, idx) => (
                        <li
                          key={`${cue}-${idx}`}
                          className="py-2 flex items-center justify-between text-xs text-[#D8D4CC]"
                        >
                          <span>{cue}</span>
                          <button
                            type="button"
                            aria-label={`移除禁用音频条款 ${cue}`}
                            onClick={() =>
                              onUpdateHarness(activeHarness.id, (h) => ({
                                ...h,
                                rulesAudio: {
                                  ...h.rulesAudio,
                                  forbiddenAudioCues:
                                    h.rulesAudio.forbiddenAudioCues.filter(
                                      (_, i) => i !== idx
                                    ),
                                },
                              }))
                            }
                            className="text-[#7C7872] hover:text-[#E57373]"
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </li>
                      )
                    )}
                  </ul>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const v = newForbiddenAudio.trim();
                      if (!v) return;
                      onUpdateHarness(activeHarness.id, (h) => ({
                        ...h,
                        rulesAudio: {
                          ...h.rulesAudio,
                          forbiddenAudioCues: [
                            ...h.rulesAudio.forbiddenAudioCues,
                            v,
                          ],
                        },
                      }));
                      setNewForbiddenAudio('');
                    }}
                    className="flex gap-2"
                  >
                    <input
                      type="text"
                      aria-label="新增禁用音频表现条款"
                      value={newForbiddenAudio}
                      onChange={(e) => setNewForbiddenAudio(e.target.value)}
                      placeholder="添加禁用音效..."
                      className="flex-1 h-8 px-2.5 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md"
                    />
                    <button
                      type="submit"
                      className="px-3 h-8 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] rounded-md"
                    >
                      添加
                    </button>
                  </form>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* RIGHT: Live Visual & Acoustic Look-Dev Monitor */}
        <aside className="lg:col-span-5 bg-[#121215] border border-[#242329] rounded-md p-5 space-y-5">
          {channel === '2D' && (
            <>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#F4F1EA]">
                  2D 实时影调监视器
                </span>
                <span className="font-mono text-[#9E9992] tabular-nums">
                  明度 {activeHarness.rules2D.luminanceMin}%–
                  {activeHarness.rules2D.luminanceMax}% · 颗粒{' '}
                  {activeHarness.rules2D.grainIntensity}%
                </span>
              </div>

              <div className="relative aspect-[4/3] rounded-sm overflow-hidden bg-black">
                <div
                  className="w-full h-full transition-all duration-200"
                  style={{
                    filter: `contrast(${liveContrast}) brightness(${liveBrightness})`,
                  }}
                >
                  <ResilientImage
                    src={activeHarness.coverImage}
                    alt={`${activeHarness.name} 影调监视预览`}
                    className="w-full h-full object-cover"
                  />
                </div>
                {/* Dynamic grain texture veil scaled to grainIntensity */}
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 studio-grain"
                  style={{
                    opacity: Math.min(
                      0.9,
                      activeHarness.rules2D.grainIntensity / 100
                    ),
                  }}
                />
              </div>

              {/* Allowed Luminance Window Bar */}
              <div className="space-y-2">
                <div className="flex justify-between text-[11px] font-mono text-[#8E8A84]">
                  <span>0% 黑场</span>
                  <span>允许影调窗口</span>
                  <span>100% 高光</span>
                </div>
                <div className="relative h-5 rounded-sm overflow-hidden border border-[#28272D] bg-gradient-to-r from-[#050505] via-[#7A7A7A] to-[#F7F5F0]">
                  <div
                    aria-hidden="true"
                    className="absolute inset-y-0 left-0 bg-black/75"
                    style={{ width: `${activeHarness.rules2D.luminanceMin}%` }}
                  />
                  <div
                    aria-hidden="true"
                    className="absolute inset-y-0 right-0 bg-black/75"
                    style={{
                      width: `${100 - activeHarness.rules2D.luminanceMax}%`,
                    }}
                  />
                  <div
                    aria-hidden="true"
                    className="absolute inset-y-0 border-x-2"
                    style={{
                      borderColor: sigHex,
                      left: `${activeHarness.rules2D.luminanceMin}%`,
                      width: `${Math.max(
                        2,
                        activeHarness.rules2D.luminanceMax -
                          activeHarness.rules2D.luminanceMin
                      )}%`,
                    }}
                  />
                </div>
              </div>
            </>
          )}

          {channel === '3D' && (
            <>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#F4F1EA]">
                  3D PBR 双界材质标定台
                </span>
                <span className="font-mono text-[#9E9992] tabular-nums">
                  M ≤ {activeHarness.rules3D.metallicMax.toFixed(2)} · 雾度{' '}
                  {Math.round(activeHarness.rules3D.fogDensity * 100)}%
                </span>
              </div>

              {/* Dual Calibration Spheres: Min Gloss Bound vs Max Matte Bound */}
              <div
                className="relative p-6 rounded-sm border border-[#242329] overflow-hidden"
                style={{
                  background: `linear-gradient(180deg, ${
                    activeHarness.palette[0]?.hex ?? '#1E2128'
                  }33 0%, #0A0A0B 100%)`,
                }}
              >
                {/* Atmospheric fog veil */}
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 transition-opacity duration-200"
                  style={{
                    background: `linear-gradient(0deg, ${
                      activeHarness.palette[0]?.hex ?? '#7A828C'
                    } 0%, transparent 72%)`,
                    opacity: activeHarness.rules3D.fogDensity * 0.42,
                  }}
                />

                <div className="relative grid grid-cols-2 gap-6 items-center">
                  {(
                    [
                      {
                        label: '光泽下限',
                        r: activeHarness.rules3D.roughnessMin,
                      },
                      {
                        label: '哑光上限',
                        r: activeHarness.rules3D.roughnessMax,
                      },
                    ] as const
                  ).map((item) => {
                    const base = activeHarness.palette[1]?.hex ?? '#555A62';
                    const size = Math.round(12 + item.r * 54);
                    const alpha = Number(
                      Math.max(
                        0.08,
                        0.88 - item.r * 0.68 + activeHarness.rules3D.metallicMax * 0.14
                      ).toFixed(2)
                    );
                    return (
                      <div
                        key={item.label}
                        className="flex flex-col items-center gap-3"
                      >
                        <div
                          aria-hidden="true"
                          className="w-28 h-28 rounded-full border border-white/10 shadow-2xl"
                          style={{
                            background: `radial-gradient(circle at 32% 28%, rgba(255,255,255,${alpha}) 0%, ${base} ${size}%, #070709 94%)`,
                          }}
                        />
                        <div className="text-center">
                          <div className="text-[11px] text-[#9E9992]">
                            {item.label}
                          </div>
                          <div className="text-xs font-mono text-[#F4F1EA] tabular-nums">
                            R = {item.r.toFixed(2)}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <p className="text-xs text-[#8E8A84] leading-relaxed">
                任意 3D 资产的材质粗糙度必须落在左右两颗标定球的光泽区间之间，防止画面出现不协调的塑料高光或死板平涂。
              </p>
            </>
          )}

          {channel === 'SpatialAudio' && (
            <>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#F4F1EA]">
                  3D 空间声场与混响包络
                </span>
                <span className="font-mono text-[#9E9992] tabular-nums">
                  中位 RT60 {rt60Avg.toFixed(1)}s
                </span>
              </div>

              {/* Sculptural Circular 3D Soundstage Radar */}
              <div className="relative h-44 rounded-sm bg-[#0B0B0D] border border-[#222126] flex items-center justify-center overflow-hidden">
                <div
                  aria-hidden="true"
                  className="w-36 h-36 rounded-full border border-[#26252B] flex items-center justify-center"
                >
                  <div className="w-24 h-24 rounded-full border border-[#2F2D36] flex items-center justify-center">
                    <div
                      className="w-10 h-10 rounded-full border flex items-center justify-center"
                      style={{ borderColor: sigHex }}
                    >
                      <span
                        className="w-2 h-2 rounded-full"
                        style={{ backgroundColor: sigHex }}
                      />
                    </div>
                  </div>
                </div>

                {isAuditioning && (
                  <span
                    aria-hidden="true"
                    style={{ borderColor: sigHex }}
                    className="absolute w-24 h-24 rounded-full border animate-acoustic-ring"
                  />
                )}

                <span className="absolute top-3 left-3 text-[10px] font-mono text-[#7C7872]">
                  {activeHarness.rulesAudio.attenuationCurve}
                </span>
                <span className="absolute bottom-3 right-3 text-[10px] font-mono text-[#9E9992] tabular-nums">
                  {activeHarness.rulesAudio.targetLufs} LUFS ·{' '}
                  {activeHarness.rulesAudio.eqProfile}
                </span>
              </div>

              {/* RT60 Decay Curve */}
              <svg
                viewBox="0 0 300 92"
                className="w-full h-24"
                role="img"
                aria-label={`空间混响衰减曲线，中位混响时间 ${rt60Avg.toFixed(1)} 秒`}
              >
                <line
                  x1="16"
                  y1="78"
                  x2="284"
                  y2="78"
                  stroke="#242329"
                  strokeWidth="1"
                />
                <line
                  x1="16"
                  y1="16"
                  x2="16"
                  y2="78"
                  stroke="#242329"
                  strokeWidth="1"
                />
                <rect
                  x={16 + (activeHarness.rulesAudio.rt60Min / 5) * 268}
                  y="16"
                  width={Math.max(
                    4,
                    ((activeHarness.rulesAudio.rt60Max -
                      activeHarness.rulesAudio.rt60Min) /
                      5) *
                      268
                  )}
                  height="62"
                  fill={sigHex}
                  fillOpacity="0.18"
                />
                <polyline
                  fill="none"
                  stroke="#F4F1EA"
                  strokeWidth="1.8"
                  points={decayPoints}
                />
                <text
                  x="16"
                  y="90"
                  fill="#7C7872"
                  fontSize="9"
                  fontFamily="monospace"
                >
                  0s
                </text>
                <text
                  x="145"
                  y="90"
                  fill="#7C7872"
                  fontSize="9"
                  fontFamily="monospace"
                >
                  2.5s
                </text>
                <text
                  x="270"
                  y="90"
                  fill="#7C7872"
                  fontSize="9"
                  fontFamily="monospace"
                >
                  5s
                </text>
              </svg>

              <button
                type="button"
                onClick={handleToggleAudioPreview}
                className={`w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 text-xs font-medium rounded-md transition-colors ${
                  isAuditioning
                    ? 'bg-[#B93838] hover:bg-[#9E2B2B] text-white'
                    : 'bg-[#F4F1EA] hover:bg-white text-[#0A0A0B]'
                }`}
              >
                {isAuditioning ? (
                  <>
                    <Square className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>停止空间声景试听</span>
                  </>
                ) : (
                  <>
                    <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>
                      实时试听空间混响（{activeHarness.rulesAudio.eqProfile}）
                    </span>
                  </>
                )}
              </button>
            </>
          )}
        </aside>
      </section>

      {/* Real-Time Linked Asset Impact Ledger */}
      <section className="pt-8 border-t border-[#222126] space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="font-editorial text-xl font-semibold text-[#F4F1EA]">
              实时关联资产校验回执
            </h2>
            <p className="text-xs text-[#8E8A84] mt-0.5">
              拖动上方任意 2D / 3D / 空间音频滑块，下方绑定资产的合规诊断同步更新。
            </p>
          </div>
          <button
            type="button"
            onClick={() => onJumpToAssets(activeHarness.id)}
            className="inline-flex items-center gap-1 text-xs font-medium text-[#F4F1EA] hover:underline underline-offset-4 whitespace-nowrap"
          >
            <span>前往资产台账校对</span>
            <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        </div>

        {linkedAssets.length === 0 ? (
          <p className="py-8 text-center text-xs text-[#8E8A84] border border-dashed border-[#26252B] rounded-md">
            暂无项目资产绑定到此规范。
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#222126] text-[#8E8A84]">
                  <th className="py-3 pr-4 font-medium">资产编号与名称</th>
                  <th className="py-3 px-3 font-medium">管线</th>
                  <th className="py-3 px-3 font-medium">实测关键值</th>
                  <th className="py-3 pl-3 font-medium text-right">
                    实时校验结论
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E1D22]">
                {linkedAssets.map((asset) => {
                  const report = evaluateAssetCompliance(asset, activeHarness);
                  return (
                    <tr key={asset.id} className="hover:bg-[#141417]/60">
                      <td className="py-3.5 pr-4">
                        <div className="font-medium text-[#F4F1EA]">
                          {asset.name}
                        </div>
                        <div className="text-[11px] font-mono text-[#7C7872]">
                          {asset.assetCode} · {asset.assignee}
                        </div>
                      </td>
                      <td className="py-3.5 px-3 text-[#C6C1B9] whitespace-nowrap">
                        {formatDisciplineLabel(asset.discipline)}
                      </td>
                      <td className="py-3.5 px-3 font-mono text-[11px] text-[#9E9992] tabular-nums">
                        {asset.discipline === '3D' && (
                          <span>
                            R={asset.metrics.roughness?.toFixed(2) ?? '-'} · M=
                            {asset.metrics.metallic?.toFixed(2) ?? '-'} ·{' '}
                            {asset.metrics.textureResolution ?? '-'}
                          </span>
                        )}
                        {asset.discipline === 'SpatialAudio' && (
                          <span>
                            RT60={asset.metrics.rt60Seconds?.toFixed(1) ?? '-'}s
                            · {asset.metrics.measuredLufs?.toFixed(1) ?? '-'}{' '}
                            LUFS
                          </span>
                        )}
                        {(asset.discipline === '2D' ||
                          asset.discipline === 'FilmGrading') && (
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              className="inline-block w-3 h-3 rounded-[2px] border border-white/15"
                              style={{
                                backgroundColor: asset.metrics.dominantHex,
                              }}
                            />
                            <span>
                              {asset.metrics.dominantHex} · 明度{' '}
                              {asset.metrics.luminance ?? '-'}%
                            </span>
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 pl-3 text-right">
                        <div
                          className={`font-medium ${
                            report.status === 'compliant'
                              ? 'text-[#7EC89B]'
                              : report.status === 'warning'
                              ? 'text-[#E6B85C]'
                              : 'text-[#E57373]'
                          }`}
                        >
                          {report.status === 'compliant'
                            ? '合规通过'
                            : report.status === 'warning'
                            ? `待修正（${report.issues.length} 项）`
                            : `偏离规范（${report.issues.length} 项）`}
                        </div>
                        {report.issues[0] && (
                          <div className="text-[11px] text-[#8E8A84] max-w-xs ml-auto truncate">
                            {report.issues[0].message}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
