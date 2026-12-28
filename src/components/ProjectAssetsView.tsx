import {
  AlertTriangle,
  CheckCircle2,
  MessageSquarePlus,
  Plus,
  Search,
  Sparkles,
  Trash2,
  X,
  XCircle,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import type {
  ComplianceSeverity,
  DisciplineType,
  ProjectAsset,
  ReviewComment,
  StyleHarness,
} from '../types/harness';
import {
  computeCompliantMetricsForAsset,
  evaluateAssetCompliance,
  formatDisciplineLabel,
  getHarnessSignatureHex,
  isValidHex,
  normalizeHex,
} from '../utils/harnessEngine';

interface ProjectAssetsViewProps {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  initialHarnessFilter: string;
  onClearHarnessFilter: () => void;
  onCreateAsset: (asset: ProjectAsset) => void;
  onUpdateAsset: (
    assetId: string,
    updater: (a: ProjectAsset) => ProjectAsset
  ) => void;
  onDeleteAsset: (assetId: string) => void;
  onAddComment: (assetId: string, comment: ReviewComment) => void;
  onJumpToHarness: (harnessId: string) => void;
}

const DISCIPLINES: (DisciplineType | '全部')[] = [
  '全部',
  '2D',
  '3D',
  'SpatialAudio',
  'FilmGrading',
];

const SEVERITIES: { value: ComplianceSeverity | '全部'; label: string }[] = [
  { value: '全部', label: '全部状态' },
  { value: 'compliant', label: '合规通过' },
  { value: 'warning', label: '待修正' },
  { value: 'violation', label: '偏离规范' },
];

export function ProjectAssetsView({
  harnesses,
  assets,
  initialHarnessFilter,
  onClearHarnessFilter,
  onCreateAsset,
  onUpdateAsset,
  onDeleteAsset,
  onAddComment,
  onJumpToHarness,
}: ProjectAssetsViewProps) {
  const [harnessFilter, setHarnessFilter] = useState<string>(
    initialHarnessFilter || '全部'
  );
  const [disciplineFilter, setDisciplineFilter] = useState<
    DisciplineType | '全部'
  >('全部');
  const [severityFilter, setSeverityFilter] = useState<
    ComplianceSeverity | '全部'
  >('全部');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(
    assets[0]?.id ?? null
  );
  const [showCreateForm, setShowCreateForm] = useState(false);

  const effectiveHarnessFilter =
    initialHarnessFilter && initialHarnessFilter !== '全部'
      ? initialHarnessFilter
      : harnessFilter;

  const [newCode, setNewCode] = useState('');
  const [newName, setNewName] = useState('');
  const [newProject, setNewProject] = useState('');
  const [newDiscipline, setNewDiscipline] = useState<DisciplineType>('3D');
  const [newAssignee, setNewAssignee] = useState('');
  const [newHarnessId, setNewHarnessId] = useState(harnesses[0]?.id ?? '');
  const [newFilePath, setNewFilePath] = useState('');
  const [newDominantHex, setNewDominantHex] = useState('#4A6B67');
  const [createError, setCreateError] = useState('');

  const [commentAuthor, setCommentAuthor] = useState('');
  const [commentText, setCommentText] = useState('');
  const [commentError, setCommentError] = useState('');

  const harnessById = useMemo(() => {
    const map = new Map<string, StyleHarness>();
    harnesses.forEach((h) => map.set(h.id, h));
    return map;
  }, [harnesses]);

  const evaluatedRows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return assets
      .map((asset) => {
        const harness = harnessById.get(asset.harnessId);
        const report = evaluateAssetCompliance(asset, harness);
        return { asset, harness, report };
      })
      .filter(({ asset, harness, report }) => {
        if (
          effectiveHarnessFilter !== '全部' &&
          asset.harnessId !== effectiveHarnessFilter
        ) {
          return false;
        }
        if (
          disciplineFilter !== '全部' &&
          asset.discipline !== disciplineFilter
        ) {
          return false;
        }
        if (severityFilter !== '全部' && report.status !== severityFilter) {
          return false;
        }
        if (q) {
          const hay = [
            asset.name,
            asset.assetCode,
            asset.projectName,
            asset.assignee,
            asset.filePath,
            harness?.name ?? '',
          ]
            .join(' ')
            .toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
  }, [
    assets,
    harnessById,
    effectiveHarnessFilter,
    disciplineFilter,
    severityFilter,
    searchQuery,
  ]);

  const selectedEntry = useMemo(() => {
    const found = evaluatedRows.find((r) => r.asset.id === selectedAssetId);
    return found ?? evaluatedRows[0] ?? null;
  }, [evaluatedRows, selectedAssetId]);

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newCode.trim() || !newAssignee.trim()) {
      setCreateError('请填写资产编号、名称与负责人。');
      return;
    }
    if (!isValidHex(newDominantHex)) {
      setCreateError('请填写有效的主色 HEX 值（例如 #4A6B67）。');
      return;
    }
    const targetHarnessId = newHarnessId || harnesses[0]?.id || '';
    const created: ProjectAsset = {
      id: `ast-${Date.now()}`,
      assetCode: newCode.trim().toUpperCase(),
      name: newName.trim(),
      projectName: newProject.trim() || '当前制片项目',
      discipline: newDiscipline,
      assignee: newAssignee.trim(),
      harnessId: targetHarnessId,
      filePath:
        newFilePath.trim() ||
        `/assets/${newDiscipline.toLowerCase()}/${newCode.trim().toLowerCase()}`,
      updatedAt: '刚刚',
      metrics: {
        dominantHex: normalizeHex(newDominantHex),
        luminance:
          newDiscipline === '2D' || newDiscipline === 'FilmGrading'
            ? 45
            : undefined,
        roughness: newDiscipline === '3D' ? 0.65 : undefined,
        metallic: newDiscipline === '3D' ? 0.15 : undefined,
        textureResolution: newDiscipline === '3D' ? '2K' : undefined,
        rt60Seconds: newDiscipline === 'SpatialAudio' ? 1.8 : undefined,
        measuredLufs: newDiscipline === 'SpatialAudio' ? -18 : undefined,
      },
      notes: [],
    };
    onCreateAsset(created);
    setSelectedAssetId(created.id);
    setShowCreateForm(false);
    setNewCode('');
    setNewName('');
    setNewProject('');
    setNewAssignee('');
    setNewFilePath('');
    setCreateError('');
  };

  const handleCommentSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEntry) return;
    if (!commentText.trim()) {
      setCommentError('请输入评审意见内容。');
      return;
    }
    onAddComment(selectedEntry.asset.id, {
      id: `cmt-${Date.now()}`,
      author: commentAuthor.trim() || '制片团队成员',
      role: '风格评审',
      content: commentText.trim(),
      timestamp: '刚刚',
    });
    setCommentText('');
    setCommentError('');
  };

  const handleAutoSnapCompliance = () => {
    if (!selectedEntry || !selectedEntry.harness) return;
    const aligned = computeCompliantMetricsForAsset(
      selectedEntry.asset,
      selectedEntry.harness
    );
    onUpdateAsset(selectedEntry.asset.id, (a) => ({
      ...a,
      metrics: aligned,
    }));
  };

  const activeAccent = getHarnessSignatureHex(selectedEntry?.harness);

  return (
    <div className="space-y-8">
      {/* Editorial Header */}
      <section className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#222126]">
        <div className="space-y-1.5">
          <p className="text-xs text-[#8E8A84]">实时关联资产台账与偏离校对</p>
          <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">
            项目资产风格绑定与团队评审台
          </h1>
          <p className="text-xs sm:text-sm text-[#9E9992]">
            将 2D 概念、3D 材质、空间音频与影视调色资产绑定至对应规范，可视化比对色差 ΔE 与物理声学边界。
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateForm((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors whitespace-nowrap self-start lg:self-auto"
        >
          <Plus className="w-4 h-4" aria-hidden="true" />
          <span>{showCreateForm ? '收起登记表' : '关联新项目资产'}</span>
        </button>
      </section>

      {/* Collapsible Register Asset Form */}
      {showCreateForm && (
        <form
          onSubmit={handleCreateSubmit}
          className="p-5 bg-[#121215] border border-[#34323B] rounded-md space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-editorial text-lg font-semibold text-[#F4F1EA]">
              登记并绑定新的项目资产
            </h2>
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              aria-label="关闭新增资产表单"
              className="text-[#8E8A84] hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            <div>
              <label
                htmlFor="new-asset-code"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                资产编号 *
              </label>
              <input
                id="new-asset-code"
                type="text"
                value={newCode}
                onChange={(e) => setNewCode(e.target.value)}
                placeholder="例如：SH02-PROP-021"
                className="w-full h-9 px-3 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>

            <div>
              <label
                htmlFor="new-asset-name"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                资产名称 *
              </label>
              <input
                id="new-asset-name"
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="例如：观察塔警戒灯柱"
                className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>

            <div>
              <label
                htmlFor="new-asset-discipline"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                制作管线
              </label>
              <select
                id="new-asset-discipline"
                value={newDiscipline}
                onChange={(e) =>
                  setNewDiscipline(e.target.value as DisciplineType)
                }
                className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              >
                <option value="2D">2D 视觉</option>
                <option value="3D">3D 渲染</option>
                <option value="SpatialAudio">空间音频</option>
                <option value="FilmGrading">影视调色</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="new-asset-harness"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                绑定风格规范
              </label>
              <select
                id="new-asset-harness"
                value={newHarnessId}
                onChange={(e) => setNewHarnessId(e.target.value)}
                className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              >
                {harnesses.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.code} · {h.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="new-asset-assignee"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                负责人 *
              </label>
              <input
                id="new-asset-assignee"
                type="text"
                value={newAssignee}
                onChange={(e) => setNewAssignee(e.target.value)}
                placeholder="例如：张建模"
                className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              />
            </div>

            <div>
              <label
                htmlFor="new-asset-project"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                所属项目
              </label>
              <input
                id="new-asset-project"
                type="text"
                value={newProject}
                onChange={(e) => setNewProject(e.target.value)}
                placeholder="例如：冰脊观测站"
                className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              />
            </div>

            <div>
              <label
                htmlFor="new-asset-path"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                工程文件路径
              </label>
              <input
                id="new-asset-path"
                type="text"
                value={newFilePath}
                onChange={(e) => setNewFilePath(e.target.value)}
                placeholder="/ue5/props/beacon.uasset"
                className="w-full h-9 px-3 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              />
            </div>

            <div>
              <label
                htmlFor="new-asset-hex"
                className="block text-xs text-[#8E8A84] mb-1"
              >
                资产实测主色 HEX
              </label>
              <div className="flex gap-2">
                <input
                  type="color"
                  aria-label="选择资产主色"
                  value={
                    isValidHex(newDominantHex)
                      ? normalizeHex(newDominantHex)
                      : '#4A6B67'
                  }
                  onChange={(e) =>
                    setNewDominantHex(e.target.value.toUpperCase())
                  }
                  className="w-9 h-9 rounded-sm border border-[#26252B] bg-transparent cursor-pointer shrink-0"
                />
                <input
                  id="new-asset-hex"
                  type="text"
                  value={newDominantHex}
                  onChange={(e) =>
                    setNewDominantHex(e.target.value.toUpperCase())
                  }
                  className="w-full h-9 px-2.5 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            {createError ? (
              <p className="text-xs text-[#E57373]">{createError}</p>
            ) : (
              <span className="text-xs text-[#7C7872]">
                创建后将立即依据目标风格规范计算合规状态。
              </span>
            )}
            <button
              type="submit"
              className="px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors"
            >
              保存并实时绑定
            </button>
          </div>
        </form>
      )}

      {/* Filter Ribbon */}
      <section className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <div
            role="tablist"
            aria-label="按管线筛选项目资产"
            className="flex flex-wrap items-center gap-x-5 gap-y-2"
          >
            {DISCIPLINES.map((d) => {
              const active = disciplineFilter === d;
              return (
                <button
                  key={d}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setDisciplineFilter(d)}
                  className={`relative pb-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                    active
                      ? 'text-[#F4F1EA]'
                      : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                  }`}
                >
                  {d === '全部' ? '全部管线' : formatDisciplineLabel(d)}
                  {active && (
                    <span
                      aria-hidden="true"
                      style={{ backgroundColor: activeAccent }}
                      className="absolute inset-x-0 bottom-0 h-[1.5px]"
                    />
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="按绑定规范筛选"
              value={effectiveHarnessFilter}
              onChange={(e) => {
                onClearHarnessFilter();
                setHarnessFilter(e.target.value);
              }}
              className="h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#EAE6DD] rounded-md"
            >
              <option value="全部">全部风格规范</option>
              {harnesses.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.code} · {h.name}
                </option>
              ))}
            </select>

            <select
              aria-label="按校验状态筛选"
              value={severityFilter}
              onChange={(e) =>
                setSeverityFilter(e.target.value as ComplianceSeverity | '全部')
              }
              className="h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#EAE6DD] rounded-md"
            >
              {SEVERITIES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="relative w-full xl:w-64">
          <Search
            className="w-3.5 h-3.5 text-[#7C7872] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="search"
            aria-label="搜索资产名称、编号或负责人"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="搜索资产名称、编号、路径..."
            className="w-full h-9 pl-9 pr-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] placeholder-[#7C7872] rounded-md focus:outline-none focus:border-[#F4F1EA]"
          />
        </div>
      </section>

      {/* Master-Detail Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left 7 cols: Clean Editorial Asset Ledger */}
        <div className="lg:col-span-7 border-t border-[#222126]">
          {evaluatedRows.length === 0 ? (
            <div className="py-14 px-6 text-center space-y-3">
              <p className="text-sm font-medium text-[#F4F1EA]">
                当前筛选下暂无匹配的项目资产
              </p>
              <button
                type="button"
                onClick={() => {
                  onClearHarnessFilter();
                  setHarnessFilter('全部');
                  setDisciplineFilter('全部');
                  setSeverityFilter('全部');
                  setSearchQuery('');
                }}
                className="px-3.5 py-2 text-xs text-[#D8D4CC] border border-[#28272D] rounded-md"
              >
                清除全部筛选
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#222126] text-[#8E8A84]">
                    <th className="py-3 pr-4 font-medium">项目资产</th>
                    <th className="py-3 px-3 font-medium">绑定规范</th>
                    <th className="py-3 px-3 font-medium">管线</th>
                    <th className="py-3 pl-3 font-medium text-right">
                      实时状态
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E1D22]">
                  {evaluatedRows.map(({ asset, harness, report }) => {
                    const isSelected = selectedEntry?.asset.id === asset.id;
                    return (
                      <tr
                        key={asset.id}
                        className={`transition-colors ${
                          isSelected ? 'bg-[#16151B]' : 'hover:bg-[#121215]'
                        }`}
                      >
                        <td className="py-3.5 pr-4 pl-2">
                          <button
                            type="button"
                            onClick={() => setSelectedAssetId(asset.id)}
                            className="text-left flex items-center gap-3 w-full focus-visible:outline-2 focus-visible:outline-[#F4F1EA]"
                          >
                            <span
                              aria-hidden="true"
                              style={{
                                backgroundColor: asset.metrics.dominantHex,
                              }}
                              className="w-3 h-7 rounded-[2px] border border-white/15 shrink-0"
                            />
                            <div className="min-w-0">
                              <div className="font-medium text-[#F4F1EA]">
                                {asset.name}
                              </div>
                              <div className="text-[11px] font-mono text-[#7C7872] mt-0.5">
                                {asset.assetCode} · {asset.projectName} ·{' '}
                                {asset.assignee}
                              </div>
                            </div>
                          </button>
                        </td>
                        <td className="py-3.5 px-3 text-[#C6C1B9]">
                          <div className="font-mono text-[11px] text-[#8E8A84]">
                            {harness?.code ?? '未绑定'}
                          </div>
                          <div className="truncate max-w-[140px]">
                            {harness?.name ?? '无规范'}
                          </div>
                        </td>
                        <td className="py-3.5 px-3 text-[#9E9992] whitespace-nowrap">
                          {formatDisciplineLabel(asset.discipline)}
                        </td>
                        <td className="py-3.5 pl-3 pr-2 text-right whitespace-nowrap">
                          <span
                            className={`inline-flex items-center gap-1 font-medium ${
                              report.status === 'compliant'
                                ? 'text-[#7EC89B]'
                                : report.status === 'warning'
                                ? 'text-[#E6B85C]'
                                : 'text-[#E57373]'
                            }`}
                          >
                            {report.status === 'compliant' && (
                              <CheckCircle2
                                className="w-3.5 h-3.5"
                                aria-hidden="true"
                              />
                            )}
                            {report.status === 'warning' && (
                              <AlertTriangle
                                className="w-3.5 h-3.5"
                                aria-hidden="true"
                              />
                            )}
                            {report.status === 'violation' && (
                              <XCircle
                                className="w-3.5 h-3.5"
                                aria-hidden="true"
                              />
                            )}
                            <span>
                              {report.status === 'compliant'
                                ? '合规'
                                : report.status === 'warning'
                                ? '待修正'
                                : '偏离'}
                            </span>
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right 5 cols: Visual Drift Comparator & Calibration Inspector */}
        <aside className="lg:col-span-5 bg-[#121215] border border-[#242329] rounded-md p-6 space-y-6">
          {!selectedEntry ? (
            <p className="text-xs text-[#8E8A84] py-8 text-center">
              在左侧选择任意项目资产以查看约束诊断与实时参数。
            </p>
          ) : (
            <>
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#222126]">
                <div className="min-w-0 space-y-1">
                  <div className="text-[11px] font-mono text-[#8E8A84]">
                    {selectedEntry.asset.assetCode} ·{' '}
                    {formatDisciplineLabel(selectedEntry.asset.discipline)} ·{' '}
                    {selectedEntry.asset.assignee}
                  </div>
                  <h2 className="font-editorial text-xl font-semibold text-[#F4F1EA]">
                    {selectedEntry.asset.name}
                  </h2>
                  <div className="text-[11px] font-mono text-[#7C7872] truncate">
                    {selectedEntry.asset.filePath}
                  </div>
                </div>
                <button
                  type="button"
                  aria-label={`删除资产 ${selectedEntry.asset.name}`}
                  onClick={() => onDeleteAsset(selectedEntry.asset.id)}
                  className="p-2 text-[#7C7872] hover:text-[#E57373] transition-colors shrink-0"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              {/* Visual Side-by-Side Pigment Drift Comparator */}
              {selectedEntry.asset.discipline !== 'SpatialAudio' && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-[#8E8A84]">
                    <span>主色漂移视觉比对</span>
                    <span className="font-mono tabular-nums text-[#EAE6DD]">
                      色差 ΔE = {selectedEntry.report.colorDeltaE}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 h-14 rounded-sm overflow-hidden border border-white/10">
                    <div
                      style={{
                        backgroundColor: selectedEntry.asset.metrics.dominantHex,
                      }}
                      className="p-2 flex flex-col justify-end bg-black/20"
                    >
                      <span className="text-[10px] font-mono bg-black/55 text-white px-1.5 py-0.5 rounded-[2px] self-start">
                        资产 {selectedEntry.asset.metrics.dominantHex}
                      </span>
                    </div>
                    <div
                      style={{
                        backgroundColor: selectedEntry.report.closestSwatchHex,
                      }}
                      className="p-2 flex flex-col justify-end"
                    >
                      <span className="text-[10px] font-mono bg-black/55 text-white px-1.5 py-0.5 rounded-[2px] self-start">
                        规范 {selectedEntry.report.closestSwatchName}
                      </span>
                    </div>
                  </div>
                </div>
              )}

              {/* Switch Bound Harness Live */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="inspector-bind-harness"
                    className="text-xs text-[#9E9992]"
                  >
                    关联风格规范
                  </label>
                  {selectedEntry.harness && (
                    <button
                      type="button"
                      onClick={() => onJumpToHarness(selectedEntry.harness!.id)}
                      className="text-[11px] text-[#F4F1EA] hover:underline underline-offset-4"
                    >
                      打开规范参数
                    </button>
                  )}
                </div>
                <select
                  id="inspector-bind-harness"
                  value={selectedEntry.asset.harnessId}
                  onChange={(e) =>
                    onUpdateAsset(selectedEntry.asset.id, (a) => ({
                      ...a,
                      harnessId: e.target.value,
                    }))
                  }
                  className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                >
                  {harnesses.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.code} · {h.name}
                    </option>
                  ))}
                </select>
              </div>

              {/* Compliance Diagnostics + One-Click Auto-Snap Calibration */}
              <div className="p-4 bg-[#0D0D10] border border-[#222126] rounded-md space-y-3">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-[#F4F1EA]">
                    Harness 实时合规诊断
                  </span>
                  <span
                    className={`font-medium ${
                      selectedEntry.report.status === 'compliant'
                        ? 'text-[#7EC89B]'
                        : selectedEntry.report.status === 'warning'
                        ? 'text-[#E6B85C]'
                        : 'text-[#E57373]'
                    }`}
                  >
                    {selectedEntry.report.status === 'compliant'
                      ? '全部指标符合规范'
                      : `${selectedEntry.report.issues.length} 项指标偏离`}
                  </span>
                </div>

                {selectedEntry.report.issues.length === 0 ? (
                  <p className="text-xs text-[#8E8A84]">
                    该资产主色与技术参数均落在「{selectedEntry.harness?.name}」的约束边界内。
                  </p>
                ) : (
                  <>
                    <ul className="space-y-2">
                      {selectedEntry.report.issues.map((issue, idx) => (
                        <li
                          key={`${issue.metricLabel}-${idx}`}
                          className="text-xs text-[#EAE6DD] pb-2 border-b border-[#1E1D22] last:border-b-0 last:pb-0 space-y-0.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className={
                                issue.severity === 'violation'
                                  ? 'text-[#E57373] font-medium'
                                  : 'text-[#E6B85C] font-medium'
                              }
                            >
                              {issue.metricLabel}
                            </span>
                            <span className="font-mono text-[11px] text-[#8E8A84] tabular-nums">
                              实测 {issue.actualValue} / 规范{' '}
                              {issue.expectedRange}
                            </span>
                          </div>
                          <p className="text-[11px] text-[#8E8A84]">
                            {issue.message}
                          </p>
                        </li>
                      ))}
                    </ul>

                    {selectedEntry.harness && (
                      <button
                        type="button"
                        onClick={handleAutoSnapCompliance}
                        className="w-full inline-flex items-center justify-center gap-1.5 py-2 px-3 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm transition-colors"
                      >
                        <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>一键对齐至规范基线</span>
                      </button>
                    )}
                  </>
                )}
              </div>

              {/* Live Measured Metrics Adjustment */}
              <div className="space-y-3 pt-2 border-t border-[#222126]">
                <div className="text-xs font-medium text-[#EAE6DD]">
                  资产实测参数微调
                </div>

                {selectedEntry.asset.discipline !== 'SpatialAudio' && (
                  <div className="flex items-center justify-between gap-3">
                    <label
                      htmlFor="asset-metric-hex"
                      className="text-xs text-[#8E8A84]"
                    >
                      实测主色 HEX
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        type="color"
                        aria-label="调整资产实测主色"
                        value={
                          isValidHex(selectedEntry.asset.metrics.dominantHex)
                            ? normalizeHex(
                                selectedEntry.asset.metrics.dominantHex
                              )
                            : '#4A6B67'
                        }
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              dominantHex: e.target.value.toUpperCase(),
                            },
                          }))
                        }
                        className="w-8 h-8 rounded-sm border border-[#26252B] bg-transparent cursor-pointer"
                      />
                      <input
                        id="asset-metric-hex"
                        type="text"
                        value={selectedEntry.asset.metrics.dominantHex}
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              dominantHex: e.target.value.toUpperCase(),
                            },
                          }))
                        }
                        className="w-24 h-8 px-2 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                      />
                    </div>
                  </div>
                )}

                {(selectedEntry.asset.discipline === '2D' ||
                  selectedEntry.asset.discipline === 'FilmGrading') && (
                  <div>
                    <label
                      htmlFor="asset-metric-lum"
                      className="flex justify-between text-xs text-[#8E8A84] mb-1.5"
                    >
                      <span>画面实测明度</span>
                      <span className="font-mono text-[#F4F1EA] tabular-nums">
                        {selectedEntry.asset.metrics.luminance ?? 50}%
                      </span>
                    </label>
                    <input
                      id="asset-metric-lum"
                      type="range"
                      min={0}
                      max={100}
                      value={selectedEntry.asset.metrics.luminance ?? 50}
                      onChange={(e) =>
                        onUpdateAsset(selectedEntry.asset.id, (a) => ({
                          ...a,
                          metrics: {
                            ...a.metrics,
                            luminance: Number(e.target.value),
                          },
                        }))
                      }
                      className="w-full"
                    />
                  </div>
                )}

                {selectedEntry.asset.discipline === '3D' && (
                  <div className="space-y-3">
                    <div>
                      <label
                        htmlFor="asset-metric-rough"
                        className="flex justify-between text-xs text-[#8E8A84] mb-1.5"
                      >
                        <span>实测 PBR 粗糙度</span>
                        <span className="font-mono text-[#F4F1EA] tabular-nums">
                          {(selectedEntry.asset.metrics.roughness ?? 0.5).toFixed(
                            2
                          )}
                        </span>
                      </label>
                      <input
                        id="asset-metric-rough"
                        type="range"
                        min={0.05}
                        max={1}
                        step={0.02}
                        value={selectedEntry.asset.metrics.roughness ?? 0.5}
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              roughness: Number(e.target.value),
                            },
                          }))
                        }
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="asset-metric-metal"
                        className="flex justify-between text-xs text-[#8E8A84] mb-1.5"
                      >
                        <span>实测金属度</span>
                        <span className="font-mono text-[#F4F1EA] tabular-nums">
                          {(selectedEntry.asset.metrics.metallic ?? 0.1).toFixed(
                            2
                          )}
                        </span>
                      </label>
                      <input
                        id="asset-metric-metal"
                        type="range"
                        min={0}
                        max={1}
                        step={0.02}
                        value={selectedEntry.asset.metrics.metallic ?? 0.1}
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              metallic: Number(e.target.value),
                            },
                          }))
                        }
                        className="w-full"
                      />
                    </div>
                    <div className="flex items-center justify-between">
                      <label
                        htmlFor="asset-metric-tex"
                        className="text-xs text-[#8E8A84]"
                      >
                        当前贴图尺寸
                      </label>
                      <select
                        id="asset-metric-tex"
                        value={
                          selectedEntry.asset.metrics.textureResolution ?? '2K'
                        }
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              textureResolution: e.target.value as
                                | '512px'
                                | '1K'
                                | '2K'
                                | '4K',
                            },
                          }))
                        }
                        className="h-8 px-2.5 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                      >
                        <option value="512px">512px</option>
                        <option value="1K">1K</option>
                        <option value="2K">2K</option>
                        <option value="4K">4K</option>
                      </select>
                    </div>
                  </div>
                )}

                {selectedEntry.asset.discipline === 'SpatialAudio' && (
                  <div className="space-y-3">
                    <div>
                      <label
                        htmlFor="asset-metric-rt60"
                        className="flex justify-between text-xs text-[#8E8A84] mb-1.5"
                      >
                        <span>实测混响 RT60</span>
                        <span className="font-mono text-[#F4F1EA] tabular-nums">
                          {(
                            selectedEntry.asset.metrics.rt60Seconds ?? 1.5
                          ).toFixed(1)}
                          s
                        </span>
                      </label>
                      <input
                        id="asset-metric-rt60"
                        type="range"
                        min={0.2}
                        max={5.0}
                        step={0.1}
                        value={selectedEntry.asset.metrics.rt60Seconds ?? 1.5}
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              rt60Seconds: Number(e.target.value),
                            },
                          }))
                        }
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="asset-metric-lufs"
                        className="flex justify-between text-xs text-[#8E8A84] mb-1.5"
                      >
                        <span>实测积分响度</span>
                        <span className="font-mono text-[#F4F1EA] tabular-nums">
                          {(
                            selectedEntry.asset.metrics.measuredLufs ?? -18
                          ).toFixed(1)}{' '}
                          LUFS
                        </span>
                      </label>
                      <input
                        id="asset-metric-lufs"
                        type="range"
                        min={-30}
                        max={-8}
                        step={0.5}
                        value={selectedEntry.asset.metrics.measuredLufs ?? -18}
                        onChange={(e) =>
                          onUpdateAsset(selectedEntry.asset.id, (a) => ({
                            ...a,
                            metrics: {
                              ...a.metrics,
                              measuredLufs: Number(e.target.value),
                            },
                          }))
                        }
                        className="w-full"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* Team Review Notes */}
              <div className="space-y-3 pt-4 border-t border-[#222126]">
                <div className="text-xs font-medium text-[#EAE6DD]">
                  团队评审记录（{selectedEntry.asset.notes.length}）
                </div>
                {selectedEntry.asset.notes.length > 0 && (
                  <ul className="space-y-2.5 max-h-40 overflow-y-auto">
                    {selectedEntry.asset.notes.map((n) => (
                      <li
                        key={n.id}
                        className="p-3 bg-[#0D0D10] border border-[#222126] rounded-sm space-y-1 text-xs"
                      >
                        <div className="flex items-center justify-between text-[11px] text-[#8E8A84]">
                          <span className="text-[#EAE6DD] font-medium">
                            {n.author} · {n.role}
                          </span>
                          <span className="font-mono">{n.timestamp}</span>
                        </div>
                        <p className="text-[#D8D4CC] leading-relaxed">
                          {n.content}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}

                <form onSubmit={handleCommentSubmit} className="space-y-2">
                  <div className="flex gap-2">
                    <input
                      type="text"
                      aria-label="评审人姓名"
                      value={commentAuthor}
                      onChange={(e) => setCommentAuthor(e.target.value)}
                      placeholder="你的名字"
                      className="w-28 h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                    />
                    <input
                      type="text"
                      aria-label="添加团队评审意见"
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                      placeholder="输入风格修正意见..."
                      className="flex-1 h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                    />
                    <button
                      type="submit"
                      aria-label="提交评审意见"
                      className="inline-flex items-center justify-center px-3 h-8 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm shrink-0"
                    >
                      <MessageSquarePlus className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  {commentError && (
                    <p className="text-xs text-[#E57373]">{commentError}</p>
                  )}
                </form>
              </div>
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
