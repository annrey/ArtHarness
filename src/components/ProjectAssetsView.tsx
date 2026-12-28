import { Plus, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import type {
  ComplianceSeverity,
  DisciplineType,
  ProjectAsset,
  ReviewComment,
  StyleHarness,
} from '../types/harness';
import {
  evaluateAssetCompliance,
  formatDisciplineLabel,
  getHarnessSignatureHex,
  isDisciplineFrozen,
} from '../utils/harnessEngine';
import { AssetComplianceInspector } from './project-assets/AssetComplianceInspector';
import {
  AssetLedgerTable,
  type EvaluatedAssetRow,
} from './project-assets/AssetLedgerTable';
import { LocalDiskAssetsPanel } from './project-assets/LocalDiskAssetsPanel';
import { RegisterAssetForm } from './project-assets/RegisterAssetForm';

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
  { value: 'untested', label: '待测（含冻结）' },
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
  const [ledgerMode, setLedgerMode] = useState<'demo' | 'disk'>('demo');
  const [showCreateForm, setShowCreateForm] = useState(false);

  const effectiveHarnessFilter =
    initialHarnessFilter && initialHarnessFilter !== '全部'
      ? initialHarnessFilter
      : harnessFilter;

  const harnessById = useMemo(() => {
    const map = new Map<string, StyleHarness>();
    harnesses.forEach((h) => map.set(h.id, h));
    return map;
  }, [harnesses]);

  const evaluatedRows = useMemo<EvaluatedAssetRow[]>(() => {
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
            asset.harnessRef,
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

  const activeAccent = getHarnessSignatureHex(selectedEntry?.harness);

  const handleClearFilters = () => {
    onClearHarnessFilter();
    setHarnessFilter('全部');
    setDisciplineFilter('全部');
    setSeverityFilter('全部');
    setSearchQuery('');
  };

  return (
    <div className="space-y-8">
      {/* Editorial Header */}
      <section className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#222126]">
        <div className="space-y-1.5">
          <p className="text-xs text-[#8E8A84]">
            Fail-Closed 资产门禁与只读返修台账
          </p>
          <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">
            项目资产风格绑定与返修评审台
          </h1>
          <p className="text-xs sm:text-sm text-[#9E9992]">
            将游戏 2D / 3D 资产固定绑定至指定规范版本（harnessRef），基于 CIEDE2000 色差与技术阈值输出只读返修清单；不再提供一键洗白。
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 self-start lg:self-auto">
          <div
            role="tablist"
            aria-label="台账数据源切换"
            className="inline-flex p-0.5 bg-[#121215] border border-[#26252B] rounded-md text-xs"
          >
            <button
              type="button"
              role="tab"
              aria-selected={ledgerMode === 'demo'}
              onClick={() => setLedgerMode('demo')}
              className={`px-3 py-1.5 rounded-sm transition-colors whitespace-nowrap ${
                ledgerMode === 'demo'
                  ? 'bg-[#F4F1EA] text-[#0A0A0B] font-medium'
                  : 'text-[#8E8A84] hover:text-[#F4F1EA]'
              }`}
            >
              演示台账（P0 浏览器存储）
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={ledgerMode === 'disk'}
              onClick={() => setLedgerMode('disk')}
              className={`px-3 py-1.5 rounded-sm transition-colors whitespace-nowrap ${
                ledgerMode === 'disk'
                  ? 'bg-[#F4F1EA] text-[#0A0A0B] font-medium'
                  : 'text-[#8E8A84] hover:text-[#F4F1EA]'
              }`}
            >
              本地磁盘台账（P1 verdict.json）
            </button>
          </div>

          {ledgerMode === 'demo' && (
            <button
              type="button"
              onClick={() => setShowCreateForm((v) => !v)}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors whitespace-nowrap"
            >
              <Plus className="w-4 h-4" aria-hidden="true" />
              <span>{showCreateForm ? '收起登记表' : '登记新游戏资产'}</span>
            </button>
          )}
        </div>
      </section>

      {ledgerMode === 'disk' ? (
        <LocalDiskAssetsPanel />
      ) : (
        <>
          {showCreateForm && (
            <RegisterAssetForm
              harnesses={harnesses}
              onClose={() => setShowCreateForm(false)}
              onCreate={(created) => {
                onCreateAsset(created);
                setSelectedAssetId(created.id);
              }}
            />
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
                  const frozen = d !== '全部' && isDisciplineFrozen(d);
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
                          : frozen
                          ? 'text-[#6A6762] hover:text-[#9E9992]'
                          : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                      }`}
                    >
                      {d === '全部'
                        ? '全部管线'
                        : frozen
                        ? `${formatDisciplineLabel(d)} (冻结)`
                        : formatDisciplineLabel(d)}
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
                      {h.code} · {h.name} ({h.version})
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
                placeholder="搜索资产名称、编号、版本..."
                className="w-full h-9 pl-9 pr-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] placeholder-[#7C7872] rounded-md focus:outline-none focus:border-[#F4F1EA]"
              />
            </div>
          </section>

          {/* Master-Detail Split */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            <AssetLedgerTable
              rows={evaluatedRows}
              selectedAssetId={selectedEntry?.asset.id ?? null}
              onSelectAsset={setSelectedAssetId}
              onClearFilters={handleClearFilters}
            />

            <AssetComplianceInspector
              entry={selectedEntry}
              harnesses={harnesses}
              onUpdateAsset={onUpdateAsset}
              onDeleteAsset={onDeleteAsset}
              onAddComment={onAddComment}
              onJumpToHarness={onJumpToHarness}
            />
          </div>
        </>
      )}
    </div>
  );
}
