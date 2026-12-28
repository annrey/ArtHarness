import { Check, Copy, GitBranchPlus, Lock, Plus, Trash2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import type {
  ColorSwatch,
  StyleCategory,
  StyleHarness,
  SwatchRole,
} from '../types/harness';
import {
  formatSwatchRoleLabel,
  getContrastRatio,
  getHarnessSignatureHex,
  hexToLab,
  hexToPerceivedLuminancePercent,
  isValidHex,
  normalizeHex,
} from '../utils/harnessEngine';

interface ColorPaletteViewProps {
  harnesses: StyleHarness[];
  activeHarnessId: string;
  onSelectHarness: (id: string) => void;
  onUpdateSwatch: (
    harnessId: string,
    swatchId: string,
    patch: Partial<ColorSwatch>
  ) => void;
  onAddSwatch: (harnessId: string, swatch: ColorSwatch) => void;
  onRemoveSwatch: (harnessId: string, swatchId: string) => void;
  onBumpVersionToDraft: (harnessId: string) => void;
}

const SWATCH_ROLES: SwatchRole[] = [
  'primary_canvas',
  'structural_surface',
  'accent_focal',
  'shadow_tint',
  'highlight_key',
];

const CATEGORIES: (StyleCategory | '全部')[] = [
  '全部',
  '东方美学',
  '科幻概念',
  '风格化2D',
  '影视动画',
  '写实游戏',
];

export function ColorPaletteView({
  harnesses,
  activeHarnessId,
  onSelectHarness,
  onUpdateSwatch,
  onAddSwatch,
  onRemoveSwatch,
  onBumpVersionToDraft,
}: ColorPaletteViewProps) {
  const [categoryFilter, setCategoryFilter] = useState<StyleCategory | '全部'>(
    '全部'
  );
  const [copiedToken, setCopiedToken] = useState<string | null>(null);
  const [newName, setNewName] = useState('');
  const [newHex, setNewHex] = useState('#C86D4E');
  const [newRole, setNewRole] = useState<SwatchRole>('accent_focal');
  const [newProportion, setNewProportion] = useState(10);
  const [newUsage, setNewUsage] = useState('');
  const [addError, setAddError] = useState('');

  const visibleHarnesses = useMemo(
    () =>
      categoryFilter === '全部'
        ? harnesses
        : harnesses.filter((h) => h.category === categoryFilter),
    [harnesses, categoryFilter]
  );

  const selectedHarness = useMemo(
    () =>
      visibleHarnesses.find((h) => h.id === activeHarnessId) ??
      visibleHarnesses[0] ??
      harnesses[0] ??
      null,
    [visibleHarnesses, activeHarnessId, harnesses]
  );

  const handleCopyText = (key: string, text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedToken(key);
    window.setTimeout(() => {
      setCopiedToken((prev) => (prev === key ? null : prev));
    }, 1600);
  };

  if (!selectedHarness) {
    return (
      <div className="py-16 text-center border border-[#222126] rounded-md text-sm text-[#8E8A84]">
        暂无可编辑的配色方案。
      </div>
    );
  }

  const sigHex = getHarnessSignatureHex(selectedHarness);
  const totalProportion = selectedHarness.palette.reduce(
    (sum, sw) => sum + sw.proportion,
    0
  );

  // Extract semantic colors for live architectural composition preview
  const cCanvas =
    selectedHarness.palette.find((s) => s.role === 'primary_canvas')?.hex ??
    selectedHarness.palette[0]?.hex ??
    '#3B4248';
  const cStructure =
    selectedHarness.palette.find((s) => s.role === 'structural_surface')?.hex ??
    selectedHarness.palette[1]?.hex ??
    cCanvas;
  const cShadow =
    selectedHarness.palette.find((s) => s.role === 'shadow_tint')?.hex ??
    '#141518';
  const cAccent =
    selectedHarness.palette.find((s) => s.role === 'accent_focal')?.hex ??
    selectedHarness.palette[selectedHarness.palette.length - 1]?.hex ??
    '#C86D4E';
  const cHighlight =
    selectedHarness.palette.find((s) => s.role === 'highlight_key')?.hex ??
    '#F0E6D2';

  const cssTokens = selectedHarness.palette
    .map(
      (sw, i) =>
        `  --${selectedHarness.code.toLowerCase()}-c${i + 1}-${sw.role}: ${sw.hex}; /* ${sw.name} (${sw.proportion}%) */`
    )
    .join('\n');
  const fullCssBlock = `:root {\n${cssTokens}\n}`;

  const engineJsonBlock = JSON.stringify(
    {
      harnessCode: selectedHarness.code,
      paletteName: selectedHarness.name,
      maxDeltaE: selectedHarness.rules2D.maxColorDriftDeltaE,
      swatches: selectedHarness.palette.map((sw) => ({
        name: sw.name,
        hex: sw.hex,
        role: sw.role,
        proportionPct: sw.proportion,
      })),
    },
    null,
    2
  );

  const handleAddSwatchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) {
      setAddError('请输入颜料色名。');
      return;
    }
    if (!isValidHex(newHex)) {
      setAddError('请输入合法的 HEX 颜色值（如 #C86D4E）。');
      return;
    }
    onAddSwatch(selectedHarness.id, {
      id: `sw-${Date.now()}`,
      name: newName.trim(),
      hex: normalizeHex(newHex),
      role: newRole,
      proportion: Math.max(1, Math.min(100, newProportion)),
      usageNote: newUsage.trim() || '团队自定义扩展颜料',
    });
    setNewName('');
    setNewUsage('');
    setAddError('');
  };

  const contrastPairs = useMemo(() => {
    const p = selectedHarness.palette;
    const pairs: { a: ColorSwatch; b: ColorSwatch; ratio: number }[] = [];
    for (let i = 0; i < Math.min(p.length, 4); i++) {
      for (let j = i + 1; j < Math.min(p.length, 5); j++) {
        pairs.push({
          a: p[i],
          b: p[j],
          ratio: getContrastRatio(p[i].hex, p[j].hex),
        });
      }
    }
    return pairs.slice(0, 6);
  }, [selectedHarness.palette]);

  return (
    <div className="space-y-10">
      {/* Editorial Header */}
      <section className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#222126]">
        <div className="space-y-1.5">
          <p className="text-xs text-[#8E8A84]">颜料画室 · 色彩剧本与比例构图</p>
          <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">
            分类配色谱系与 60-30-10 画面构图实验
          </h1>
          <p className="text-xs sm:text-sm text-[#9E9992]">
            调整任意颜料色值时，右侧抽象构图与所有绑定资产的 CIEDE2000 ΔE00 色差同步计算。
          </p>
        </div>

        <div
          role="tablist"
          aria-label="按分类筛选配色方案"
          className="flex flex-wrap items-center gap-x-5 gap-y-2"
        >
          {CATEGORIES.map((cat) => {
            const active = categoryFilter === cat;
            return (
              <button
                key={cat}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setCategoryFilter(cat)}
                className={`relative pb-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                  active
                    ? 'text-[#F4F1EA]'
                    : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                }`}
              >
                {cat}
                {active && (
                  <span
                    aria-hidden="true"
                    style={{ backgroundColor: sigHex }}
                    className="absolute inset-x-0 bottom-0 h-[1.5px]"
                  />
                )}
              </button>
            );
          })}
        </div>
      </section>

      {/* Palette Strip Selector */}
      <section aria-label="配色方案切换">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {visibleHarnesses.map((h) => {
            const active = h.id === selectedHarness.id;
            const hSig = getHarnessSignatureHex(h);
            return (
              <button
                key={h.id}
                type="button"
                onClick={() => onSelectHarness(h.id)}
                aria-current={active ? 'true' : undefined}
                style={active ? { borderColor: hSig } : undefined}
                className={`text-left p-4 rounded-md border transition-colors space-y-3 ${
                  active
                    ? 'bg-[#16151A]'
                    : 'bg-[#111114] border-[#222126] hover:border-[#3A3842]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-[#8E8A84]">
                  <span>
                    {h.code} · {h.category}
                  </span>
                  <span className="tabular-nums">{h.palette.length} 颜料</span>
                </div>
                <div className="font-editorial text-lg font-semibold text-[#F4F1EA] truncate">
                  {h.name}
                </div>
                <div className="flex h-5 gap-0.5">
                  {h.palette.map((sw) => (
                    <span
                      key={sw.id}
                      style={{
                        backgroundColor: sw.hex,
                        flexGrow: Math.max(6, sw.proportion),
                      }}
                      className="rounded-[1px]"
                    />
                  ))}
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Atelier Stage: Left Sculptural Pigment Plates (8 cols) + Right Live Composition & Contrast (4 cols) */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-8 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="font-editorial text-2xl font-semibold text-[#F4F1EA]">
                {selectedHarness.name}
              </h2>
              <p className="text-xs text-[#8E8A84] mt-0.5 tabular-nums">
                画面面积占比合计{' '}
                <span
                  className={
                    totalProportion === 100
                      ? 'text-[#7EC89B] font-mono'
                      : 'text-[#E6B85C] font-mono'
                  }
                >
                  {totalProportion}%
                </span>
              </p>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => handleCopyText('css', fullCssBlock)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] rounded-md whitespace-nowrap"
              >
                {copiedToken === 'css' ? (
                  <Check className="w-3.5 h-3.5 text-[#7EC89B]" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                <span>复制 CSS 变量</span>
              </button>
              <button
                type="button"
                onClick={() => handleCopyText('json', engineJsonBlock)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] rounded-md whitespace-nowrap"
              >
                {copiedToken === 'json' ? (
                  <Check className="w-3.5 h-3.5 text-[#7EC89B]" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                <span>复制引擎 JSON</span>
              </button>
            </div>
          </div>

          {selectedHarness.status === 'locked' && (
            <div className="p-3.5 bg-[#17140F] border border-[#5A4726] rounded-md flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start sm:items-center gap-2.5 text-xs text-[#EED5A4]">
                <Lock className="w-4 h-4 text-[#E6B85C] shrink-0" aria-hidden="true" />
                <span>
                  该规范已冻结生效（只读），禁止直接修改色板。如需调整配色，请升版为新草稿。
                </span>
              </div>
              <button
                type="button"
                onClick={() => onBumpVersionToDraft(selectedHarness.id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-[#0A0A0B] bg-[#E6B85C] hover:bg-[#F0C875] rounded-md transition-colors whitespace-nowrap shrink-0 self-start sm:self-auto"
              >
                <GitBranchPlus className="w-3.5 h-3.5" aria-hidden="true" />
                <span>升版为新草稿</span>
              </button>
            </div>
          )}

          {/* Sculptural Pigment Specimen Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            {selectedHarness.palette.map((sw) => {
              const isLocked = selectedHarness.status === 'locked';
              const lum = hexToPerceivedLuminancePercent(sw.hex);
              const lab = hexToLab(sw.hex);
              const inkClass = lum > 55 ? 'text-[#0A0A0B]' : 'text-[#F4F1EA]';
              return (
                <div
                  key={sw.id}
                  className="bg-[#121215] border border-[#242329] rounded-md overflow-hidden flex flex-col"
                >
                  {/* Large Tactile Pigment Field */}
                  <div
                    style={{ backgroundColor: sw.hex }}
                    className="relative h-28 p-4 flex flex-col justify-between transition-colors duration-200"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`font-mono text-xs font-medium tracking-wider ${inkClass}`}
                      >
                        {sw.hex}
                      </span>
                      {!isLocked && (
                        <label
                          className={`text-[11px] font-mono cursor-pointer underline underline-offset-2 ${inkClass}`}
                        >
                          调色
                          <input
                            type="color"
                            aria-label={`选择 ${sw.name} 颜色`}
                            value={
                              isValidHex(sw.hex) ? normalizeHex(sw.hex) : '#000000'
                            }
                            onChange={(e) =>
                              onUpdateSwatch(selectedHarness.id, sw.id, {
                                hex: e.target.value.toUpperCase(),
                              })
                            }
                            className="sr-only"
                          />
                        </label>
                      )}
                    </div>
                    <div className="flex items-end justify-between gap-2">
                      <div>
                        <span
                          className={`font-editorial text-xl font-semibold block ${inkClass}`}
                        >
                          {sw.name}
                        </span>
                        <span
                          className={`font-mono text-[10px] opacity-85 ${inkClass}`}
                        >
                          L* {lab.L.toFixed(1)} · a* {lab.a.toFixed(1)} · b*{' '}
                          {lab.b.toFixed(1)}
                        </span>
                      </div>
                      <span
                        className={`font-mono text-sm font-medium tabular-nums ${inkClass}`}
                      >
                        {sw.proportion}%
                      </span>
                    </div>
                  </div>

                  {/* Clean Specimen Metadata Controls */}
                  <div className="p-4 space-y-3 text-xs">
                    <div className="grid grid-cols-12 gap-2">
                      <input
                        type="text"
                        disabled={isLocked}
                        aria-label={`编辑色名 ${sw.name}`}
                        value={sw.name}
                        onChange={(e) =>
                          onUpdateSwatch(selectedHarness.id, sw.id, {
                            name: e.target.value,
                          })
                        }
                        className="col-span-6 h-8 px-2.5 bg-[#0D0D10] border border-[#242329] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
                      />
                      <input
                        type="text"
                        disabled={isLocked}
                        aria-label={`${sw.name} HEX 色值`}
                        value={sw.hex}
                        onChange={(e) =>
                          onUpdateSwatch(selectedHarness.id, sw.id, {
                            hex: e.target.value.toUpperCase(),
                          })
                        }
                        className="col-span-4 h-8 px-2 font-mono bg-[#0D0D10] border border-[#242329] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
                      />
                      <input
                        type="number"
                        disabled={isLocked}
                        min={1}
                        max={100}
                        aria-label={`${sw.name} 占比百分比`}
                        value={sw.proportion}
                        onChange={(e) =>
                          onUpdateSwatch(selectedHarness.id, sw.id, {
                            proportion: Math.max(
                              1,
                              Math.min(100, Number(e.target.value) || 1)
                            ),
                          })
                        }
                        className="col-span-2 h-8 px-1.5 font-mono text-right bg-[#0D0D10] border border-[#242329] text-[#F4F1EA] rounded-sm tabular-nums disabled:opacity-55 disabled:cursor-not-allowed"
                      />
                    </div>

                    <div className="flex items-center gap-2">
                      <select
                        disabled={isLocked}
                        aria-label={`${sw.name} 色彩角色`}
                        value={sw.role}
                        onChange={(e) =>
                          onUpdateSwatch(selectedHarness.id, sw.id, {
                            role: e.target.value as SwatchRole,
                          })
                        }
                        className="flex-1 h-8 px-2 bg-[#0D0D10] border border-[#242329] text-[#D8D4CC] rounded-sm disabled:opacity-55 disabled:cursor-not-allowed"
                      >
                        {SWATCH_ROLES.map((r) => (
                          <option key={r} value={r}>
                            {formatSwatchRoleLabel(r)}
                          </option>
                        ))}
                      </select>
                      {!isLocked && selectedHarness.palette.length > 1 && (
                        <button
                          type="button"
                          aria-label={`删除色块 ${sw.name}`}
                          onClick={() =>
                            onRemoveSwatch(selectedHarness.id, sw.id)
                          }
                          className="p-2 text-[#7C7872] hover:text-[#E57373] transition-colors"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>

                    <input
                      type="text"
                      disabled={isLocked}
                      aria-label={`${sw.name} 用途说明`}
                      value={sw.usageNote}
                      onChange={(e) =>
                        onUpdateSwatch(selectedHarness.id, sw.id, {
                          usageNote: e.target.value,
                        })
                      }
                      className="w-full h-7 px-2 text-[11px] bg-transparent border-b border-[#222126] text-[#9E9992] focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
                    />
                  </div>
                </div>
              );
            })}
          </div>

          {/* Add New Swatch Form */}
          {selectedHarness.status !== 'locked' && (
            <form
              onSubmit={handleAddSwatchSubmit}
              className="pt-6 border-t border-[#222126] space-y-3"
            >
              <div className="text-xs font-medium text-[#EAE6DD]">
                追加新颜料到本方案
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
                <div className="sm:col-span-3 flex items-center gap-2">
                  <input
                    type="color"
                    aria-label="新增色块取色器"
                    value={isValidHex(newHex) ? normalizeHex(newHex) : '#C86D4E'}
                    onChange={(e) => setNewHex(e.target.value.toUpperCase())}
                    className="w-9 h-9 rounded-sm border border-[#26252B] bg-transparent cursor-pointer shrink-0"
                  />
                  <input
                    type="text"
                    aria-label="新增色块 HEX"
                    value={newHex}
                    onChange={(e) => setNewHex(e.target.value.toUpperCase())}
                    placeholder="#C86D4E"
                    className="w-full h-9 px-2.5 text-xs font-mono bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                  />
                </div>
                <input
                  type="text"
                  aria-label="新增色块名称"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="颜料名称（如：月白霜）"
                  className="sm:col-span-3 h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                />
                <select
                  aria-label="新增色块角色"
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as SwatchRole)}
                  className="sm:col-span-3 h-9 px-2 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                >
                  {SWATCH_ROLES.map((r) => (
                    <option key={r} value={r}>
                      {formatSwatchRoleLabel(r)}
                    </option>
                  ))}
                </select>
                <div className="sm:col-span-3 flex gap-2">
                  <input
                    type="number"
                    min={1}
                    max={100}
                    aria-label="新增色块占比"
                    value={newProportion}
                    onChange={(e) => setNewProportion(Number(e.target.value))}
                    className="w-16 h-9 px-2 text-xs font-mono text-right bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-sm tabular-nums"
                  />
                  <button
                    type="submit"
                    className="flex-1 inline-flex items-center justify-center gap-1 h-9 px-3 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm whitespace-nowrap"
                  >
                    <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>添加</span>
                  </button>
                </div>
              </div>
              {addError && <p className="text-xs text-[#E57373]">{addError}</p>}
            </form>
          )}
        </div>

        {/* Right 4 cols: Live 60-30-10 Architectural Composition + Contrast Matrix */}
        <aside className="lg:col-span-4 space-y-6">
          {/* Live Abstract Art Composition Driven by Active Swatches */}
          <div className="p-5 bg-[#121215] border border-[#242329] rounded-md space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[#F4F1EA]">
                60-30-10 实时构图实验画幅
              </span>
              <span className="font-mono text-[11px] text-[#8E8A84]">
                实时响应调色
              </span>
            </div>

            <svg
              viewBox="0 0 360 220"
              className="w-full aspect-[16/10] rounded-sm border border-white/10"
              role="img"
              aria-label={`${selectedHarness.name} 60-30-10 色彩构图实时预览`}
            >
              {/* 60% Primary Canvas Sky & Atmosphere */}
              <rect width="360" height="220" fill={cCanvas} />
              {/* Highlight key celestial / light source */}
              <circle cx="268" cy="64" r="24" fill={cHighlight} fillOpacity="0.92" />
              {/* Distant atmospheric ridge */}
              <path
                d="M0 155 Q 85 110 180 142 T 360 128 L 360 220 L 0 220 Z"
                fill={cStructure}
                fillOpacity="0.72"
              />
              {/* 30% Structural Monumental Arch / Mass */}
              <rect x="64" y="68" width="94" height="122" fill={cStructure} />
              <path
                d="M90 190 L90 116 A21 21 0 0 1 132 116 L132 190 Z"
                fill={cShadow}
              />
              {/* Cast architectural shadow */}
              <polygon
                points="0,190 360,190 360,220 0,220"
                fill={cShadow}
              />
              <polygon
                points="158,190 250,190 218,220 158,220"
                fill={cShadow}
                fillOpacity="0.85"
              />
              {/* 10% Focal Accent Beacon / Portal */}
              <rect x="103" y="132" width="16" height="58" fill={cAccent} />
              <circle cx="111" cy="124" r="4" fill={cHighlight} />
            </svg>

            <p className="text-[11px] text-[#8E8A84] leading-relaxed">
              依据当前色板的环境基调、结构材质、阴影与焦点色实时合成，用于快速检验画面的空间纵深与视点引导力度。
            </p>
          </div>

          {/* WCAG Readability & Contrast Matrix */}
          <div className="p-5 bg-[#121215] border border-[#242329] rounded-md space-y-4">
            <div>
              <h3 className="text-sm font-medium text-[#F4F1EA]">
                明暗分离度矩阵（WCAG）
              </h3>
              <p className="text-xs text-[#8E8A84] mt-0.5">
                校验 UI 字幕与景别前景的视觉对比关系。
              </p>
            </div>

            <div className="divide-y divide-[#222126]">
              {contrastPairs.map(({ a, b, ratio }) => {
                const grade =
                  ratio >= 7
                    ? 'AAA 极强分离'
                    : ratio >= 4.5
                    ? 'AA 清晰可读'
                    : ratio >= 3
                    ? '大字 / 剪影'
                    : '低对比融合';
                return (
                  <div
                    key={`${a.id}-${b.id}`}
                    className="py-2.5 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span
                        className="w-8 h-6 rounded-[2px] flex items-center justify-center text-[10px] font-semibold shrink-0 border border-white/10"
                        style={{ backgroundColor: a.hex, color: b.hex }}
                      >
                        Aa
                      </span>
                      <div className="min-w-0">
                        <div className="text-[#EAE6DD] truncate">
                          {a.name} / {b.name}
                        </div>
                        <div className="text-[11px] text-[#7C7872]">{grade}</div>
                      </div>
                    </div>
                    <span
                      className={`font-mono font-medium tabular-nums shrink-0 ${
                        ratio >= 4.5
                          ? 'text-[#7EC89B]'
                          : ratio >= 3
                          ? 'text-[#E6B85C]'
                          : 'text-[#8E8A84]'
                      }`}
                    >
                      {ratio.toFixed(2)}:1
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </aside>
      </section>
    </div>
  );
}
