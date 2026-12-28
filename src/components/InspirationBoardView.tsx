import {
  ArrowUpRight,
  Check,
  Columns2,
  Copy,
  Download,
  ExternalLink,
  ImagePlus,
  LayoutGrid,
  Search,
  SlidersHorizontal,
  Square,
  Upload,
  Volume2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import type {
  DisciplineType,
  InspirationReference,
  ProjectAsset,
  StyleCategory,
  StyleHarness,
} from '../types/harness';
import {
  computeHarnessStats,
  evaluateAssetCompliance,
  filterHarnesses,
  formatDisciplineLabel,
  formatStatusLabel,
  getHarnessSignatureHex,
} from '../utils/harnessEngine';
import {
  playSpatialPreview,
  stopSpatialPreview,
} from '../utils/spatialAudioPreview';
import { ResilientImage } from './ResilientImage';

interface InspirationBoardViewProps {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  activeHarnessId: string;
  onSelectActiveHarness: (harnessId: string) => void;
  onInspectInEditor: (harnessId: string) => void;
  onInspectAssets: (harnessId: string) => void;
  onAddReference: (harnessId: string, refItem: InspirationReference) => void;
  onExportBundle: () => void;
  onImportBundle: (jsonText: string) => { ok: boolean; error?: string };
  onOpenCreateModal: () => void;
}

const CATEGORIES: (StyleCategory | '全部')[] = [
  '全部',
  '东方美学',
  '科幻概念',
  '风格化2D',
  '影视动画',
  '写实游戏',
];

const DISCIPLINES: { value: DisciplineType | '全部'; label: string }[] = [
  { value: '全部', label: '全部管线' },
  { value: '2D', label: '2D 视觉' },
  { value: '3D', label: '3D 渲染' },
  { value: 'SpatialAudio', label: '空间音频' },
  { value: 'FilmGrading', label: '影视调色' },
];

export function InspirationBoardView({
  harnesses,
  assets,
  activeHarnessId,
  onSelectActiveHarness,
  onInspectInEditor,
  onInspectAssets,
  onAddReference,
  onExportBundle,
  onImportBundle,
  onOpenCreateModal,
}: InspirationBoardViewProps) {
  const [viewMode, setViewMode] = useState<'exhibition' | 'compare'>(
    'exhibition'
  );
  const [category, setCategory] = useState<StyleCategory | '全部'>('全部');
  const [discipline, setDiscipline] = useState<DisciplineType | '全部'>('全部');
  const [query, setQuery] = useState('');
  const [copiedHex, setCopiedHex] = useState<string | null>(null);
  const [lightboxHarnessId, setLightboxHarnessId] = useState<string | null>(
    null
  );
  const [importFeedback, setImportFeedback] = useState<string | null>(null);
  const [auditioningId, setAuditioningId] = useState<string | null>(null);

  // Side-by-side compare IDs
  const [compareLeftId, setCompareLeftId] = useState(harnesses[0]?.id ?? '');
  const [compareRightId, setCompareRightId] = useState(
    harnesses[1]?.id ?? harnesses[0]?.id ?? ''
  );

  // Add reference form inside lightbox
  const [refTitle, setRefTitle] = useState('');
  const [refFocus, setRefFocus] = useState('');
  const [refUrl, setRefUrl] = useState('');
  const [refFormError, setRefFormError] = useState('');

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    return () => stopSpatialPreview();
  }, []);

  const filtered = useMemo(
    () => filterHarnesses(harnesses, { category, discipline, query }),
    [harnesses, category, discipline, query]
  );

  const spotlightHarness = useMemo(
    () =>
      harnesses.find((h) => h.id === activeHarnessId) ?? harnesses[0] ?? null,
    [harnesses, activeHarnessId]
  );

  const lightboxHarness = useMemo(
    () => harnesses.find((h) => h.id === lightboxHarnessId) ?? null,
    [harnesses, lightboxHarnessId]
  );

  const compareLeft = useMemo(
    () => harnesses.find((h) => h.id === compareLeftId) ?? harnesses[0] ?? null,
    [harnesses, compareLeftId]
  );
  const compareRight = useMemo(
    () =>
      harnesses.find((h) => h.id === compareRightId) ??
      harnesses[1] ??
      harnesses[0] ??
      null,
    [harnesses, compareRightId]
  );

  const globalCompliance = useMemo(() => {
    let compliant = 0;
    let attention = 0;
    for (const asset of assets) {
      const h = harnesses.find((item) => item.id === asset.harnessId);
      const report = evaluateAssetCompliance(asset, h);
      if (report.status === 'compliant') compliant++;
      else attention++;
    }
    return { compliant, attention };
  }, [assets, harnesses]);

  const handleCopyHex = (hex: string) => {
    navigator.clipboard?.writeText(hex).catch(() => {});
    setCopiedHex(hex);
    window.setTimeout(() => {
      setCopiedHex((prev) => (prev === hex ? null : prev));
    }, 1500);
  };

  const handleToggleAudio = (harness: StyleHarness) => {
    if (auditioningId === harness.id) {
      stopSpatialPreview();
      setAuditioningId(null);
      return;
    }
    setAuditioningId(harness.id);
    playSpatialPreview(harness.rulesAudio, () => {
      setAuditioningId((prev) => (prev === harness.id ? null : prev));
    });
  };

  const handleBundleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const result = onImportBundle(String(reader.result ?? ''));
      if (result.ok) {
        setImportFeedback('已成功导入团队风格规范包并刷新所有关联资产。');
      } else {
        setImportFeedback(result.error ?? '导入失败');
      }
      window.setTimeout(() => setImportFeedback(null), 4000);
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  const handleUploadReferenceImage = (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setRefUrl(String(reader.result ?? ''));
      setRefFormError('');
    };
    reader.readAsDataURL(file);
  };

  const handleSubmitReference = (e: React.FormEvent) => {
    e.preventDefault();
    if (!lightboxHarness) return;
    if (!refTitle.trim() || !refFocus.trim()) {
      setRefFormError('请填写参考帧标题和关注要点。');
      return;
    }
    const imageToUse = refUrl.trim() || lightboxHarness.coverImage;
    onAddReference(lightboxHarness.id, {
      id: `ref-${Date.now()}`,
      title: refTitle.trim(),
      imageUrl: imageToUse,
      sourceNote: '团队画板新增参考',
      focusArea: refFocus.trim(),
    });
    setRefTitle('');
    setRefFocus('');
    setRefUrl('');
    setRefFormError('');
  };

  const spotlightStats = spotlightHarness
    ? computeHarnessStats(spotlightHarness, assets)
    : null;
  const spotlightAccent = getHarnessSignatureHex(spotlightHarness ?? undefined);

  return (
    <div className="space-y-12">
      {/* Tier 1: Lead Editorial Monograph Spotlight (Exhibition Mode) */}
      {viewMode === 'exhibition' && spotlightHarness && (
        <section
          aria-label="当前聚焦风格定调"
          className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-stretch pb-12 border-b border-[#222126]"
        >
          {/* Left 7 cols: Cinematic Artwork Stage with Subtle Viewfinder Frame */}
          <div className="lg:col-span-7 flex flex-col">
            <div className="relative flex-1 min-h-[260px] sm:min-h-[380px] overflow-hidden rounded-sm bg-[#121215] group">
              <button
                type="button"
                onClick={() => setLightboxHarnessId(spotlightHarness.id)}
                aria-label={`全屏灯箱预览 ${spotlightHarness.name}`}
                className="block w-full h-full text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F4F1EA]"
              >
                <ResilientImage
                  src={spotlightHarness.coverImage}
                  alt={`${spotlightHarness.name} 主定调参考图`}
                  title={spotlightHarness.name}
                  accentHex={spotlightAccent}
                  className="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.025]"
                />
                {/* Measured cinematic bottom scrim */}
                <div
                  aria-hidden="true"
                  className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-black/80 via-black/30 to-transparent"
                />
                {/* Delicate 4-corner cinema crop marks */}
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute top-4 left-4 w-4 h-4 border-t border-l border-white/40"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute top-4 right-4 w-4 h-4 border-t border-r border-white/40"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute bottom-4 left-4 w-4 h-4 border-b border-l border-white/40"
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute bottom-4 right-4 w-4 h-4 border-b border-r border-white/40"
                />

                <div className="absolute bottom-5 left-6 right-6 flex items-end justify-between gap-4 text-xs text-[#F4F1EA]/90">
                  <span className="font-mono tracking-wider tabular-nums">
                    {spotlightHarness.code} · {spotlightHarness.version} ·{' '}
                    {spotlightHarness.category}
                  </span>
                  <span className="hidden sm:inline text-[#F4F1EA]/80">
                    点击进入画板灯箱
                  </span>
                </div>
              </button>
            </div>

            {/* Tactile Proportional Pigment Ribbon Directly Under Cinema Frame */}
            <div
              className="flex h-9 w-full mt-2.5 gap-1"
              aria-label={`${spotlightHarness.name} 主色板条`}
            >
              {spotlightHarness.palette.map((sw) => {
                const isCopied = copiedHex === sw.hex;
                return (
                  <button
                    key={sw.id}
                    type="button"
                    onClick={() => handleCopyHex(sw.hex)}
                    title={`点击复制 ${sw.name} ${sw.hex} (${sw.proportion}%)`}
                    aria-label={`复制聚焦色板 ${sw.name} ${sw.hex}`}
                    style={{
                      backgroundColor: sw.hex,
                      flexGrow: Math.max(8, sw.proportion),
                    }}
                    className="relative h-full rounded-[2px] transition-transform duration-200 hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-white"
                  >
                    {isCopied && (
                      <span className="absolute inset-0 flex items-center justify-center bg-black/65 text-[10px] font-mono text-white">
                        {sw.hex}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right 5 cols: Editorial Monograph Dossier */}
          <div className="lg:col-span-5 flex flex-col justify-between gap-6 py-1">
            <div className="space-y-5">
              <div className="flex items-center justify-between gap-4 text-xs text-[#9E9992]">
                <span className="tracking-wider">
                  当前定调画册 · {formatStatusLabel(spotlightHarness.status)}
                </span>
                <span className="font-mono tabular-nums text-[#7C7872]">
                  {spotlightHarness.owner}
                </span>
              </div>

              <div className="space-y-3">
                <h1 className="font-editorial text-3xl sm:text-4xl font-semibold text-[#F4F1EA] leading-[1.18] tracking-tight">
                  {spotlightHarness.name}
                </h1>
                <p className="text-sm text-[#B8B3AB] leading-relaxed">
                  {spotlightHarness.projectScope}
                </p>
              </div>

              {/* Editorial Pull Quote with Top/Bottom Hairlines (No thick left bar!) */}
              <blockquote className="py-4 border-y border-[#222126] text-sm text-[#DEDAD2] leading-[1.8]">
                “{spotlightHarness.artDirectionNote}”
              </blockquote>

              {/* 3-Channel Constraint Signature (Unboxed Editorial Definition List) */}
              <dl className="grid grid-cols-3 gap-4 pt-1 text-xs">
                <div className="space-y-1">
                  <dt className="text-[#8E8A84]">2D 明度容差</dt>
                  <dd className="font-mono text-[#F4F1EA] tabular-nums">
                    {spotlightHarness.rules2D.luminanceMin}–
                    {spotlightHarness.rules2D.luminanceMax}%
                  </dd>
                  <dd className="text-[11px] font-mono text-[#7C7872]">
                    ΔE ≤ {spotlightHarness.rules2D.maxColorDriftDeltaE}
                  </dd>
                </div>

                <div className="space-y-1">
                  <dt className="text-[#8E8A84]">3D PBR 粗糙度</dt>
                  <dd className="font-mono text-[#F4F1EA] tabular-nums">
                    {spotlightHarness.rules3D.roughnessMin.toFixed(2)}–
                    {spotlightHarness.rules3D.roughnessMax.toFixed(2)}
                  </dd>
                  <dd className="text-[11px] font-mono text-[#7C7872]">
                    贴图 ≤ {spotlightHarness.rules3D.textureBudget}
                  </dd>
                </div>

                <div className="space-y-1">
                  <dt className="text-[#8E8A84]">空间混响 RT60</dt>
                  <dd className="font-mono text-[#F4F1EA] tabular-nums">
                    {spotlightHarness.rulesAudio.rt60Min.toFixed(1)}–
                    {spotlightHarness.rulesAudio.rt60Max.toFixed(1)}s
                  </dd>
                  <dd className="text-[11px] font-mono text-[#7C7872]">
                    {spotlightHarness.rulesAudio.targetLufs} LUFS
                  </dd>
                </div>
              </dl>
            </div>

            {/* Spotlight Tactile Actions */}
            <div className="space-y-4 pt-2">
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={() => onInspectInEditor(spotlightHarness.id)}
                  style={{ borderColor: spotlightAccent }}
                  className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-medium text-[#F4F1EA] bg-[#161519] border hover:bg-[#1E1D23] rounded-md transition-colors whitespace-nowrap"
                >
                  <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>进入约束工坊调校</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleToggleAudio(spotlightHarness)}
                  className="inline-flex items-center gap-2 px-4 py-2.5 text-xs font-medium text-[#D8D4CC] border border-[#28272D] hover:border-[#45424C] hover:text-white rounded-md transition-colors whitespace-nowrap"
                >
                  {auditioningId === spotlightHarness.id ? (
                    <>
                      <Square className="w-3.5 h-3.5 text-[#E57373]" aria-hidden="true" />
                      <span>停止声景试听</span>
                    </>
                  ) : (
                    <>
                      <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>试听空间声景</span>
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => setLightboxHarnessId(spotlightHarness.id)}
                  className="inline-flex items-center gap-1 text-xs text-[#9E9992] hover:text-[#F4F1EA] transition-colors whitespace-nowrap px-1"
                >
                  <span>画板灯箱</span>
                  <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>

              {spotlightStats && (
                <div className="flex items-center justify-between text-xs text-[#8E8A84] pt-3 border-t border-[#222126]/70">
                  <button
                    type="button"
                    onClick={() => onInspectAssets(spotlightHarness.id)}
                    className="hover:text-[#F4F1EA] transition-colors tabular-nums"
                  >
                    已实时关联{' '}
                    <span className="font-mono text-[#F4F1EA]">
                      {spotlightStats.totalAssets}
                    </span>{' '}
                    项资产
                    {spotlightStats.violationCount > 0 ? (
                      <span className="text-[#E57373] ml-2">
                        · {spotlightStats.violationCount} 项偏离待校
                      </span>
                    ) : spotlightStats.warningCount > 0 ? (
                      <span className="text-[#E6B85C] ml-2">
                        · {spotlightStats.warningCount} 项待修正
                      </span>
                    ) : (
                      <span className="text-[#7EC89B] ml-2">· 全部合规</span>
                    )}
                  </button>
                  <span className="font-mono text-[11px] text-[#7C7872] tabular-nums">
                    全库 {harnesses.length} 规范 / {assets.length} 资产（
                    {globalCompliance.compliant} 合规）
                  </span>
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {importFeedback && (
        <div
          role="status"
          className="px-4 py-3 text-xs bg-[#141417] border border-[#3B3942] text-[#F4F1EA] rounded-md flex items-center justify-between"
        >
          <span>{importFeedback}</span>
          <button
            type="button"
            onClick={() => setImportFeedback(null)}
            aria-label="关闭提示"
            className="text-[#9E9992] hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Tier 2: Curatorial Filter Bar + Exhibition / Side-by-Side Compare Switch */}
      <section
        aria-label="画风筛选与检索"
        className="space-y-5"
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-6">
            <h2 className="font-editorial text-2xl font-semibold text-[#F4F1EA]">
              风格图鉴展墙
            </h2>

            {/* View Mode Toggle: Exhibition Wall vs Side-by-Side Compare */}
            <div
              role="group"
              aria-label="展墙浏览模式"
              className="inline-flex items-center gap-1 p-1 bg-[#121215] border border-[#242329] rounded-md"
            >
              <button
                type="button"
                aria-pressed={viewMode === 'exhibition'}
                onClick={() => setViewMode('exhibition')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-sm transition-colors whitespace-nowrap ${
                  viewMode === 'exhibition'
                    ? 'bg-[#F4F1EA] text-[#0A0A0B]'
                    : 'text-[#8E8A84] hover:text-[#F4F1EA]'
                }`}
              >
                <LayoutGrid className="w-3.5 h-3.5" aria-hidden="true" />
                <span>展墙视图</span>
              </button>
              <button
                type="button"
                aria-pressed={viewMode === 'compare'}
                onClick={() => setViewMode('compare')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-sm transition-colors whitespace-nowrap ${
                  viewMode === 'compare'
                    ? 'bg-[#F4F1EA] text-[#0A0A0B]'
                    : 'text-[#8E8A84] hover:text-[#F4F1EA]'
                }`}
              >
                <Columns2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>双风格对照台</span>
              </button>
            </div>
          </div>

          {/* Right Utility Controls: Export / Import */}
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={onExportBundle}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#C6C1B9] border border-[#26252B] hover:border-[#42404A] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              <span>导出规范包</span>
            </button>
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#C6C1B9] border border-[#26252B] hover:border-[#42404A] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              <Upload className="w-3.5 h-3.5" aria-hidden="true" />
              <span>导入 JSON</span>
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              onChange={handleBundleFileChange}
              className="hidden"
              aria-label="导入风格规范 JSON 文件"
            />
          </div>
        </div>

        {/* Exhibition Filter Ribbon (when in exhibition mode) */}
        {viewMode === 'exhibition' && (
          <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 pt-2 border-t border-[#1D1C21]">
            {/* Minimal Editorial Category Filter Links */}
            <div
              role="tablist"
              aria-label="按画风分类筛选"
              className="flex flex-wrap items-center gap-x-6 gap-y-2"
            >
              {CATEGORIES.map((cat) => {
                const active = category === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setCategory(cat)}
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
                        style={{ backgroundColor: spotlightAccent }}
                        className="absolute inset-x-0 bottom-0 h-[1.5px]"
                      />
                    )}
                  </button>
                );
              })}
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <div>
                <label htmlFor="discipline-filter" className="sr-only">
                  按适用管线筛选
                </label>
                <select
                  id="discipline-filter"
                  value={discipline}
                  onChange={(e) =>
                    setDiscipline(e.target.value as DisciplineType | '全部')
                  }
                  className="h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#E6E2DA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                >
                  {DISCIPLINES.map((d) => (
                    <option key={d.value} value={d.value}>
                      {d.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="relative flex-1 sm:w-64">
                <Search
                  className="w-3.5 h-3.5 text-[#7C7872] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                  aria-hidden="true"
                />
                <label htmlFor="board-search" className="sr-only">
                  检索画风名称、编号、项目或渲染管线
                </label>
                <input
                  id="board-search"
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="检索画风、着色器、声景或项目..."
                  className="w-full h-9 pl-9 pr-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] placeholder-[#7C7872] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                />
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Mode A: Asymmetric Curated Exhibition Wall (Borderless Gallery Plates) */}
      {viewMode === 'exhibition' &&
        (filtered.length === 0 ? (
          <div className="py-16 px-6 text-center border border-[#222126] rounded-md space-y-3">
            <p className="font-editorial text-lg text-[#F4F1EA]">
              当前筛选条件下暂无匹配的风格图鉴
            </p>
            <p className="text-xs text-[#8E8A84]">
              尝试切换画风分类、清空检索关键词，或新建一套风格规范。
            </p>
            <div className="pt-2 flex items-center justify-center gap-3">
              <button
                type="button"
                onClick={() => {
                  setCategory('全部');
                  setDiscipline('全部');
                  setQuery('');
                }}
                className="px-4 py-2 text-xs text-[#D8D4CC] border border-[#2A2930] hover:border-[#4A4752] rounded-md transition-colors"
              >
                重置筛选
              </button>
              <button
                type="button"
                onClick={onOpenCreateModal}
                className="px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors"
              >
                新建风格规范
              </button>
            </div>
          </div>
        ) : (
          <div
            data-testid="harness-board-grid"
            className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-x-8 gap-y-12"
          >
            {filtered.map((harness, idx) => {
              const stats = computeHarnessStats(harness, assets);
              const isSpotlight = harness.id === spotlightHarness?.id;
              const sigHex = getHarnessSignatureHex(harness);
              // Asymmetric editorial cadence: every 4-item cycle pairs 7+5 and 5+7 on xl screens
              const colSpanClass =
                filtered.length >= 2
                  ? idx % 4 === 0
                    ? 'xl:col-span-7'
                    : idx % 4 === 1
                    ? 'xl:col-span-5'
                    : idx % 4 === 2
                    ? 'xl:col-span-5'
                    : 'xl:col-span-7'
                  : 'xl:col-span-8';
              const aspectClass =
                idx % 4 === 0 || idx % 4 === 3
                  ? 'aspect-[16/10]'
                  : 'aspect-[4/3]';

              return (
                <article
                  key={harness.id}
                  className={`${colSpanClass} group flex flex-col justify-between gap-4`}
                >
                  <div className="space-y-3.5">
                    {/* Borderless Fine-Art Plate */}
                    <div
                      className={`relative overflow-hidden rounded-sm bg-[#121215] transition-colors ${
                        isSpotlight
                          ? 'ring-1 ring-[#F4F1EA]/50 ring-offset-4 ring-offset-[#0A0A0B]'
                          : ''
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => onSelectActiveHarness(harness.id)}
                        aria-label={`聚焦预览 ${harness.name}`}
                        className={`relative block w-full ${aspectClass} overflow-hidden text-left focus-visible:outline-2 focus-visible:outline-[#F4F1EA]`}
                      >
                        <ResilientImage
                          src={harness.coverImage}
                          alt={`${harness.name} 风格定调参考图`}
                          title={harness.name}
                          accentHex={sigHex}
                          className="w-full h-full object-cover transition-transform duration-500 ease-out group-hover:scale-[1.03]"
                        />
                        <div
                          aria-hidden="true"
                          className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/75 via-black/25 to-transparent"
                        />
                        <div className="absolute bottom-3.5 left-4 right-4 flex items-center justify-between text-[11px] font-mono text-[#F4F1EA]/90 tabular-nums">
                          <span>
                            PLATE {String(idx + 1).padStart(2, '0')} ·{' '}
                            {harness.code}
                          </span>
                          <span>{isSpotlight ? '当前聚焦' : harness.version}</span>
                        </div>
                      </button>
                    </div>

                    {/* Slim Tactile Pigment Bar */}
                    <div
                      className="flex h-2.5 w-full gap-0.5"
                      aria-label={`${harness.name} 配色条`}
                    >
                      {harness.palette.map((sw) => (
                        <button
                          key={sw.id}
                          type="button"
                          onClick={() => handleCopyHex(sw.hex)}
                          title={`复制 ${sw.name} (${sw.hex})`}
                          aria-label={`复制色板 ${sw.name} ${sw.hex}`}
                          style={{
                            backgroundColor: sw.hex,
                            flexGrow: Math.max(8, sw.proportion),
                          }}
                          className="h-full rounded-[1px] hover:opacity-85 transition-opacity"
                        />
                      ))}
                    </div>

                    {/* Museum Figure Caption & Unboxed Metadata */}
                    <div className="space-y-1.5 pt-0.5">
                      <div className="flex items-center justify-between gap-2 text-[11px] text-[#8E8A84]">
                        <span>
                          {harness.category} · {formatStatusLabel(harness.status)}
                        </span>
                        <span className="font-mono tabular-nums text-[#7C7872]">
                          {copiedHex &&
                          harness.palette.some((s) => s.hex === copiedHex)
                            ? `已复制 ${copiedHex}`
                            : `ΔE ≤ ${harness.rules2D.maxColorDriftDeltaE}`}
                        </span>
                      </div>

                      <h3 className="font-editorial text-xl font-semibold text-[#F4F1EA] leading-snug">
                        <button
                          type="button"
                          onClick={() => onSelectActiveHarness(harness.id)}
                          className="text-left hover:text-white transition-colors"
                        >
                          {harness.name}
                        </button>
                      </h3>

                      <p className="text-xs text-[#9E9992] leading-relaxed">
                        {harness.subtitle}
                      </p>

                      <div className="text-[11px] text-[#7C7872] font-mono tabular-nums pt-0.5">
                        {harness.disciplines
                          .map(formatDisciplineLabel)
                          .join(' · ')}{' '}
                        / R {harness.rules3D.roughnessMin.toFixed(2)}–
                        {harness.rules3D.roughnessMax.toFixed(2)} / RT60{' '}
                        {harness.rulesAudio.rt60Min.toFixed(1)}–
                        {harness.rulesAudio.rt60Max.toFixed(1)}s
                      </div>
                    </div>
                  </div>

                  {/* Quiet Hairline Action Bar */}
                  <div className="pt-3 border-t border-[#1E1D22] flex items-center justify-between gap-3 text-xs">
                    <button
                      type="button"
                      onClick={() => onInspectAssets(harness.id)}
                      className="text-[#9E9992] hover:text-[#F4F1EA] transition-colors tabular-nums"
                    >
                      <span className="text-[#E6E2DA]">{stats.totalAssets} 资产</span>
                      {stats.totalAssets > 0 && (
                        <>
                          <span className="mx-1.5" aria-hidden="true">
                            ·
                          </span>
                          {stats.violationCount > 0 ? (
                            <span className="text-[#E57373]">
                              {stats.violationCount} 偏离
                            </span>
                          ) : stats.warningCount > 0 ? (
                            <span className="text-[#E6B85C]">
                              {stats.warningCount} 待修
                            </span>
                          ) : (
                            <span className="text-[#7EC89B]">合规</span>
                          )}
                        </>
                      )}
                    </button>

                    <div className="flex items-center gap-4 shrink-0">
                      <button
                        type="button"
                        onClick={() => setLightboxHarnessId(harness.id)}
                        className="text-[#9E9992] hover:text-[#F4F1EA] transition-colors whitespace-nowrap"
                      >
                        灯箱画板
                      </button>
                      <button
                        type="button"
                        onClick={() => onInspectInEditor(harness.id)}
                        className="text-[#F4F1EA] hover:underline underline-offset-4 transition-colors whitespace-nowrap"
                      >
                        约束工坊
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        ))}

      {/* Mode B: Side-by-Side Look-Dev Comparison Table */}
      {viewMode === 'compare' && compareLeft && compareRight && (
        <section
          aria-label="双风格对照台"
          className="space-y-8 pt-4 border-t border-[#222126]"
        >
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 lg:gap-12">
            {(
              [
                {
                  slot: 'A',
                  harness: compareLeft,
                  setId: setCompareLeftId,
                  label: '对照规范 A',
                },
                {
                  slot: 'B',
                  harness: compareRight,
                  setId: setCompareRightId,
                  label: '对照规范 B',
                },
              ] as const
            ).map(({ slot, harness, setId, label }) => {
              const avgRt =
                (harness.rulesAudio.rt60Min + harness.rulesAudio.rt60Max) / 2;
              const baseHex = harness.palette[1]?.hex ?? '#555';
              const highlightSize = Math.round(
                14 + harness.rules3D.roughnessMin * 50
              );
              const highlightAlpha = Number(
                (0.84 - harness.rules3D.roughnessMin * 0.6).toFixed(2)
              );

              return (
                <div key={slot} className="space-y-6">
                  <div className="flex items-center justify-between gap-3">
                    <label
                      htmlFor={`compare-select-${slot}`}
                      className="text-xs font-mono text-[#8E8A84]"
                    >
                      {label}
                    </label>
                    <select
                      id={`compare-select-${slot}`}
                      value={harness.id}
                      onChange={(e) => setId(e.target.value)}
                      className="h-9 px-3 text-xs bg-[#121215] border border-[#2A2930] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
                    >
                      {harnesses.map((h) => (
                        <option key={h.id} value={h.id}>
                          {h.code} · {h.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="rounded-sm overflow-hidden bg-[#121215]">
                    <ResilientImage
                      src={harness.coverImage}
                      alt={harness.name}
                      className="w-full aspect-[16/10] object-cover"
                    />
                  </div>

                  {/* Proportional Palette Comparison */}
                  <div className="space-y-2">
                    <div className="flex h-8 w-full gap-0.5">
                      {harness.palette.map((sw) => (
                        <div
                          key={sw.id}
                          style={{
                            backgroundColor: sw.hex,
                            flexGrow: Math.max(8, sw.proportion),
                          }}
                          title={`${sw.name} ${sw.hex}`}
                          className="h-full rounded-[2px]"
                        />
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] font-mono text-[#9E9992]">
                      {harness.palette.map((sw) => (
                        <span key={sw.id}>
                          {sw.name} {sw.hex}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Technical Visual Comparison */}
                  <div className="grid grid-cols-2 gap-4 pt-4 border-t border-[#222126]">
                    <div className="space-y-2">
                      <div className="text-[11px] text-[#8E8A84]">
                        3D PBR 材质光泽区间
                      </div>
                      <div className="flex items-center gap-3">
                        <span
                          aria-hidden="true"
                          className="w-12 h-12 rounded-full border border-white/10 shrink-0"
                          style={{
                            background: `radial-gradient(circle at 34% 30%, rgba(255,255,255,${highlightAlpha}) 0%, ${baseHex} ${highlightSize}%, #09090B 95%)`,
                          }}
                        />
                        <div className="text-xs font-mono text-[#E6E2DA] tabular-nums space-y-0.5">
                          <div>
                            R {harness.rules3D.roughnessMin.toFixed(2)}–
                            {harness.rules3D.roughnessMax.toFixed(2)}
                          </div>
                          <div className="text-[#8E8A84]">
                            M ≤ {harness.rules3D.metallicMax.toFixed(2)} ·{' '}
                            {harness.rules3D.textureBudget}
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <div className="text-[11px] text-[#8E8A84]">
                        空间声学 RT60 & 响度
                      </div>
                      <div className="text-xs font-mono text-[#E6E2DA] tabular-nums space-y-1">
                        <div>
                          RT60 {harness.rulesAudio.rt60Min.toFixed(1)}–
                          {harness.rulesAudio.rt60Max.toFixed(1)}s（中位{' '}
                          {avgRt.toFixed(1)}s）
                        </div>
                        <div className="text-[#8E8A84]">
                          {harness.rulesAudio.targetLufs} LUFS ·{' '}
                          {harness.rulesAudio.eqProfile}
                        </div>
                      </div>
                    </div>
                  </div>

                  <dl className="space-y-2.5 text-xs pt-4 border-t border-[#222126]">
                    <div className="flex justify-between gap-4">
                      <dt className="text-[#8E8A84] shrink-0">2D 明度区间</dt>
                      <dd className="font-mono text-[#E6E2DA] tabular-nums text-right">
                        {harness.rules2D.luminanceMin}% –{' '}
                        {harness.rules2D.luminanceMax}%（ΔE ≤{' '}
                        {harness.rules2D.maxColorDriftDeltaE}）
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-[#8E8A84] shrink-0">线条与笔触</dt>
                      <dd className="text-[#D8D4CC] text-right">
                        {harness.rules2D.lineworkStyle}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-[#8E8A84] shrink-0">渲染管线</dt>
                      <dd className="text-[#D8D4CC] text-right">
                        {harness.rules3D.shaderPipeline}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-[#8E8A84] shrink-0">禁用红线</dt>
                      <dd className="text-[#E5989B] text-right">
                        {harness.rules2D.forbiddenMotifs.join(' / ')}
                      </dd>
                    </div>
                  </dl>

                  <div className="flex items-center gap-3 pt-2">
                    <button
                      type="button"
                      onClick={() => handleToggleAudio(harness)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs text-[#E6E2DA] border border-[#2A2930] hover:border-[#4A4752] rounded-md"
                    >
                      {auditioningId === harness.id ? (
                        <Square className="w-3.5 h-3.5 text-[#E57373]" />
                      ) : (
                        <Volume2 className="w-3.5 h-3.5" />
                      )}
                      <span>
                        {auditioningId === harness.id ? '停止试听' : '试听声景'}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onInspectInEditor(harness.id)}
                      className="text-xs text-[#F4F1EA] hover:underline underline-offset-4"
                    >
                      打开 {harness.code} 约束工坊
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Monograph Lightbox & Moodboard Reference Modal */}
      {lightboxHarness && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="lightbox-harness-title"
          className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 overflow-y-auto"
          onClick={(e) => {
            if (e.target === e.currentTarget) setLightboxHarnessId(null);
          }}
        >
          <div className="bg-[#111114] border border-[#26252B] rounded-lg w-full max-w-5xl max-h-[90vh] overflow-y-auto">
            <div className="sticky top-0 z-10 bg-[#111114]/95 backdrop-blur-sm px-6 py-4 border-b border-[#222126] flex items-center justify-between gap-4">
              <div className="min-w-0">
                <div className="text-[11px] text-[#8E8A84] font-mono">
                  {lightboxHarness.code} · {lightboxHarness.category} ·{' '}
                  {lightboxHarness.version} · {lightboxHarness.owner}
                </div>
                <h2
                  id="lightbox-harness-title"
                  className="font-editorial text-xl font-semibold text-[#F4F1EA] truncate"
                >
                  {lightboxHarness.name}
                </h2>
              </div>

              <div className="flex items-center gap-3 shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    const id = lightboxHarness.id;
                    setLightboxHarnessId(null);
                    onInspectInEditor(id);
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors whitespace-nowrap"
                >
                  <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>进入约束工坊</span>
                </button>
                <button
                  type="button"
                  onClick={() => setLightboxHarnessId(null)}
                  aria-label="关闭画板详情"
                  className="w-9 h-9 inline-flex items-center justify-center rounded-md border border-[#26252B] text-[#9E9992] hover:text-white hover:bg-[#1A191F] transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-12 gap-8">
              <div className="lg:col-span-7 space-y-6">
                <div className="rounded-sm overflow-hidden bg-[#0A0A0B]">
                  <ResilientImage
                    src={lightboxHarness.coverImage}
                    alt={`${lightboxHarness.name} 主参考帧`}
                    title={lightboxHarness.name}
                    className="w-full aspect-[4/3] object-cover"
                  />
                </div>

                {/* Tactile Swatch Plates */}
                <div className="space-y-3">
                  <h3 className="text-xs font-medium text-[#9E9992] tracking-wider">
                    核心颜料与画面占比
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {lightboxHarness.palette.map((sw) => (
                      <div
                        key={sw.id}
                        className="flex items-center justify-between gap-3 p-3 bg-[#16151A] border border-[#242329] rounded-md"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span
                            className="w-9 h-9 rounded-sm shrink-0 border border-white/10"
                            style={{ backgroundColor: sw.hex }}
                            aria-hidden="true"
                          />
                          <div className="min-w-0">
                            <div className="text-xs font-medium text-[#F4F1EA] truncate">
                              {sw.name} ·{' '}
                              <span className="font-mono text-[#9E9992]">
                                {sw.proportion}%
                              </span>
                            </div>
                            <div className="text-[11px] text-[#8E8A84] truncate">
                              {sw.usageNote}
                            </div>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleCopyHex(sw.hex)}
                          aria-label={`复制 ${sw.hex}`}
                          className="inline-flex items-center gap-1 px-2 py-1 text-[11px] font-mono text-[#D8D4CC] hover:text-white shrink-0"
                        >
                          {copiedHex === sw.hex ? (
                            <Check className="w-3.5 h-3.5 text-[#7EC89B]" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                          <span>{sw.hex}</span>
                        </button>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Sub-references */}
                <div className="space-y-3 pt-4 border-t border-[#222126]">
                  <h3 className="text-xs font-medium text-[#9E9992]">
                    扩展灵感参考帧（{lightboxHarness.references.length}）
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {lightboxHarness.references.map((ref) => (
                      <div
                        key={ref.id}
                        className="space-y-2"
                      >
                        <ResilientImage
                          src={ref.imageUrl}
                          alt={ref.title}
                          title={ref.title}
                          className="w-full aspect-[16/10] object-cover rounded-sm"
                        />
                        <div className="space-y-0.5">
                          <div className="text-xs font-medium text-[#F4F1EA]">
                            {ref.title}
                          </div>
                          <div className="text-[11px] text-[#8E8A84]">
                            {ref.focusArea}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Add Reference Form */}
                  <form
                    onSubmit={handleSubmitReference}
                    className="p-4 bg-[#16151A] border border-[#242329] rounded-md space-y-3"
                  >
                    <div className="text-xs font-medium text-[#F4F1EA] flex items-center gap-1.5">
                      <ImagePlus className="w-4 h-4 text-[#C6C1B9]" aria-hidden="true" />
                      <span>追加灵感参考图到本规范</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label
                          htmlFor="ref-title-input"
                          className="block text-[11px] text-[#8E8A84] mb-1"
                        >
                          参考帧标题
                        </label>
                        <input
                          id="ref-title-input"
                          type="text"
                          value={refTitle}
                          onChange={(e) => setRefTitle(e.target.value)}
                          placeholder="例如：雨夜石阶反光测试"
                          className="w-full h-9 px-3 text-xs bg-[#0E0E11] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
                        />
                      </div>
                      <div>
                        <label
                          htmlFor="ref-focus-input"
                          className="block text-[11px] text-[#8E8A84] mb-1"
                        >
                          团队参考要点
                        </label>
                        <input
                          id="ref-focus-input"
                          type="text"
                          value={refFocus}
                          onChange={(e) => setRefFocus(e.target.value)}
                          placeholder="例如：湿润高光衰减距离"
                          className="w-full h-9 px-3 text-xs bg-[#0E0E11] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
                        />
                      </div>
                    </div>
                    <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
                      <input
                        type="url"
                        aria-label="参考图片链接（可选）"
                        value={refUrl.startsWith('data:') ? '' : refUrl}
                        onChange={(e) => setRefUrl(e.target.value)}
                        placeholder="粘贴图片 URL 或上传本地图（留空沿用主图）"
                        className="flex-1 h-9 px-3 text-xs bg-[#0E0E11] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
                      />
                      <label className="inline-flex items-center justify-center px-3 h-9 text-xs text-[#D8D4CC] border border-[#2A2930] hover:border-[#4A4752] rounded-sm cursor-pointer whitespace-nowrap">
                        上传本地图
                        <input
                          type="file"
                          accept="image/*"
                          onChange={handleUploadReferenceImage}
                          className="hidden"
                        />
                      </label>
                      <button
                        type="submit"
                        className="px-4 h-9 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm transition-colors whitespace-nowrap"
                      >
                        添加到画板
                      </button>
                    </div>
                    {refFormError && (
                      <p className="text-xs text-[#E57373]">{refFormError}</p>
                    )}
                  </form>
                </div>
              </div>

              <div className="lg:col-span-5 space-y-6">
                <div className="space-y-2">
                  <h3 className="text-xs font-medium text-[#9E9992]">
                    艺术指导总纲
                  </h3>
                  <p className="text-sm text-[#DEDAD2] leading-[1.8]">
                    {lightboxHarness.artDirectionNote}
                  </p>
                </div>

                <div className="space-y-4 pt-4 border-t border-[#222126]">
                  <h3 className="text-xs font-medium text-[#9E9992]">
                    多模态约束摘要
                  </h3>
                  <dl className="space-y-3 text-xs">
                    <div className="pb-3 border-b border-[#222126]/70 space-y-1">
                      <dt className="text-[#8E8A84]">2D 视觉与笔触</dt>
                      <dd className="text-[#E6E2DA]">
                        {lightboxHarness.rules2D.lineworkStyle} · 明度{' '}
                        <span className="font-mono">
                          {lightboxHarness.rules2D.luminanceMin}%–
                          {lightboxHarness.rules2D.luminanceMax}%
                        </span>{' '}
                        · 容差{' '}
                        <span className="font-mono">
                          ΔE ≤ {lightboxHarness.rules2D.maxColorDriftDeltaE}
                        </span>
                      </dd>
                    </div>
                    <div className="pb-3 border-b border-[#222126]/70 space-y-1">
                      <dt className="text-[#8E8A84]">3D 渲染与材质 PBR</dt>
                      <dd className="text-[#E6E2DA]">
                        {lightboxHarness.rules3D.shaderPipeline} · 粗糙度{' '}
                        <span className="font-mono">
                          {lightboxHarness.rules3D.roughnessMin.toFixed(2)}–
                          {lightboxHarness.rules3D.roughnessMax.toFixed(2)}
                        </span>{' '}
                        · 上限{' '}
                        <span className="font-mono">
                          {lightboxHarness.rules3D.textureBudget}
                        </span>
                      </dd>
                    </div>
                    <div className="space-y-1">
                      <dt className="text-[#8E8A84]">空间音频与声景</dt>
                      <dd className="text-[#E6E2DA]">
                        {lightboxHarness.rulesAudio.spatializer} · RT60{' '}
                        <span className="font-mono">
                          {lightboxHarness.rulesAudio.rt60Min.toFixed(1)}–
                          {lightboxHarness.rulesAudio.rt60Max.toFixed(1)}s
                        </span>{' '}
                        ·{' '}
                        <span className="font-mono">
                          {lightboxHarness.rulesAudio.targetLufs} LUFS
                        </span>
                      </dd>
                    </div>
                  </dl>
                </div>

                <div className="space-y-3 pt-4 border-t border-[#222126]">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-medium text-[#9E9992]">
                      实时关联的项目资产
                    </h3>
                    <button
                      type="button"
                      onClick={() => {
                        const id = lightboxHarness.id;
                        setLightboxHarnessId(null);
                        onInspectAssets(id);
                      }}
                      className="inline-flex items-center gap-1 text-xs text-[#F4F1EA] hover:underline underline-offset-4"
                    >
                      <span>前往台账</span>
                      <ExternalLink className="w-3 h-3" aria-hidden="true" />
                    </button>
                  </div>

                  {(() => {
                    const linked = assets.filter(
                      (a) => a.harnessId === lightboxHarness.id
                    );
                    if (linked.length === 0) {
                      return (
                        <p className="text-xs text-[#8E8A84]">
                          暂未关联项目资产，可在「资产台账」中绑定。
                        </p>
                      );
                    }
                    return (
                      <ul className="divide-y divide-[#222126]">
                        {linked.map((asset) => {
                          const report = evaluateAssetCompliance(
                            asset,
                            lightboxHarness
                          );
                          return (
                            <li
                              key={asset.id}
                              className="py-2.5 flex items-center justify-between gap-3 text-xs"
                            >
                              <div className="min-w-0">
                                <div className="text-[#F4F1EA] font-medium truncate">
                                  {asset.name}
                                </div>
                                <div className="text-[11px] text-[#8E8A84]">
                                  {asset.assetCode} ·{' '}
                                  {formatDisciplineLabel(asset.discipline)} ·{' '}
                                  {asset.assignee}
                                </div>
                              </div>
                              <span
                                className={`font-medium shrink-0 ${
                                  report.status === 'compliant'
                                    ? 'text-[#7EC89B]'
                                    : report.status === 'warning'
                                    ? 'text-[#E6B85C]'
                                    : 'text-[#E57373]'
                                }`}
                              >
                                {report.status === 'compliant'
                                  ? '合规'
                                  : report.status === 'warning'
                                  ? '待修正'
                                  : '偏离'}
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    );
                  })()}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
