import {
  Check,
  ClipboardList,
  Copy,
  PauseCircle,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import type {
  ProjectAsset,
  ReviewComment,
  StyleHarness,
} from '../../types/harness';
import {
  buildReworkChecklist,
  formatComplianceStatusLabel,
  formatDisciplineLabel,
  formatHarnessRef,
  formatReworkChecklistMarkdown,
  isDisciplineFrozen,
  isValidHex,
  normalizeHex,
} from '../../utils/harnessEngine';
import type { EvaluatedAssetRow } from './AssetLedgerTable';
import { AssetReviewNotes } from './AssetReviewNotes';

interface AssetComplianceInspectorProps {
  entry: EvaluatedAssetRow | null;
  harnesses: StyleHarness[];
  onUpdateAsset: (
    assetId: string,
    updater: (a: ProjectAsset) => ProjectAsset
  ) => void;
  onDeleteAsset: (assetId: string) => void;
  onAddComment: (assetId: string, comment: ReviewComment) => void;
  onJumpToHarness: (harnessId: string) => void;
}

export function AssetComplianceInspector({
  entry,
  harnesses,
  onUpdateAsset,
  onDeleteAsset,
  onAddComment,
  onJumpToHarness,
}: AssetComplianceInspectorProps) {
  const [showReworkChecklist, setShowReworkChecklist] = useState(false);
  const [copiedRework, setCopiedRework] = useState(false);

  useEffect(() => {
    setShowReworkChecklist(false);
    setCopiedRework(false);
  }, [entry?.asset.id]);

  if (!entry) {
    return (
      <aside className="lg:col-span-5 bg-[#121215] border border-[#242329] rounded-md p-6">
        <p className="text-xs text-[#8E8A84] py-8 text-center">
          在左侧选择任意项目资产以查看约束诊断与返修清单。
        </p>
      </aside>
    );
  }

  const { asset, harness, report } = entry;
  const frozen = isDisciplineFrozen(asset.discipline);
  const expectedRef = harness
    ? formatHarnessRef(harness.id, harness.version)
    : '';
  const hasVersionDrift =
    !frozen && Boolean(expectedRef) && asset.harnessRef !== expectedRef;

  const reworkChecklist =
    report.status !== 'compliant'
      ? buildReworkChecklist(asset, harness, report)
      : null;

  const statusTextClass =
    report.status === 'compliant'
      ? 'text-[#7EC89B]'
      : report.status === 'warning'
      ? 'text-[#E6B85C]'
      : report.status === 'untested'
      ? 'text-[#93B4D8]'
      : 'text-[#E57373]';

  const handleCopyRework = () => {
    if (!reworkChecklist) return;
    const md = formatReworkChecklistMarkdown(reworkChecklist);
    navigator.clipboard?.writeText(md).catch(() => {});
    setCopiedRework(true);
    window.setTimeout(() => setCopiedRework(false), 1800);
  };

  return (
    <aside className="lg:col-span-5 bg-[#121215] border border-[#242329] rounded-md p-6 space-y-6">
      <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#222126]">
        <div className="min-w-0 space-y-1">
          <div className="text-[11px] font-mono text-[#8E8A84]">
            {asset.assetCode} · {formatDisciplineLabel(asset.discipline)} ·{' '}
            {asset.assignee}
          </div>
          <h2 className="font-editorial text-xl font-semibold text-[#F4F1EA]">
            {asset.name}
          </h2>
          <div className="text-[11px] font-mono text-[#7C7872] truncate">
            {asset.filePath}
          </div>
        </div>
        <button
          type="button"
          aria-label={`删除资产 ${asset.name}`}
          onClick={() => onDeleteAsset(asset.id)}
          className="p-2 text-[#7C7872] hover:text-[#E57373] transition-colors shrink-0"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>

      {/* CIEDE2000 Visual Side-by-Side Pigment Drift Comparator */}
      {!frozen && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[11px] text-[#8E8A84]">
            <span>主色漂移视觉比对（CIEDE2000）</span>
            <span className="font-mono tabular-nums text-[#EAE6DD]">
              {report.colorDeltaE !== null
                ? `ΔE00 = ${report.colorDeltaE}`
                : 'ΔE00 = 未测'}
            </span>
          </div>
          {asset.metrics.dominantHex && isValidHex(asset.metrics.dominantHex) ? (
            <div className="grid grid-cols-2 h-14 rounded-sm overflow-hidden border border-white/10">
              <div
                style={{ backgroundColor: asset.metrics.dominantHex }}
                className="p-2 flex flex-col justify-end bg-black/20"
              >
                <span className="text-[10px] font-mono bg-black/55 text-white px-1.5 py-0.5 rounded-[2px] self-start">
                  资产 {normalizeHex(asset.metrics.dominantHex)}
                </span>
              </div>
              <div
                style={{ backgroundColor: report.closestSwatchHex }}
                className="p-2 flex flex-col justify-end"
              >
                <span className="text-[10px] font-mono bg-black/55 text-white px-1.5 py-0.5 rounded-[2px] self-start">
                  规范 {report.closestSwatchName}
                </span>
              </div>
            </div>
          ) : (
            <div className="h-12 rounded-sm border border-dashed border-[#2F2D36] bg-[#0D0D10] flex items-center justify-center text-[11px] text-[#93B4D8]">
              缺少有效主色 HEX 采样，已按 Fail-Closed 标记为待测
            </div>
          )}
        </div>
      )}

      {/* Bound Harness + Pinned harnessRef */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label
            htmlFor="inspector-bind-harness"
            className="text-xs text-[#9E9992]"
          >
            关联风格规范（当前固定{' '}
            <code className="font-mono text-[#EAE6DD]">
              {asset.harnessRef || '未固定'}
            </code>
            ）
          </label>
          {harness && (
            <button
              type="button"
              onClick={() => onJumpToHarness(harness.id)}
              className="text-[11px] text-[#F4F1EA] hover:underline underline-offset-4"
            >
              打开规范参数
            </button>
          )}
        </div>
        <select
          id="inspector-bind-harness"
          value={asset.harnessId}
          onChange={(e) => {
            const nextId = e.target.value;
            const nextHarness = harnesses.find((h) => h.id === nextId);
            onUpdateAsset(asset.id, (a) => ({
              ...a,
              harnessId: nextId,
              harnessRef: nextHarness
                ? formatHarnessRef(nextHarness.id, nextHarness.version)
                : '',
            }));
          }}
          className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
        >
          {harnesses.map((h) => (
            <option key={h.id} value={h.id}>
              {h.code} · {h.name} ({h.version})
            </option>
          ))}
        </select>

        {hasVersionDrift && harness && (
          <div className="p-2.5 bg-[#17140F] border border-[#5A4726] rounded-sm flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] text-[#EED5A4]">
            <span>
              版本漂移：资产绑定 <code>{asset.harnessRef || '空'}</code>，最新规范为{' '}
              <code>{expectedRef}</code>
            </span>
            <button
              type="button"
              onClick={() =>
                onUpdateAsset(asset.id, (a) => ({
                  ...a,
                  harnessRef: expectedRef,
                }))
              }
              className="inline-flex items-center gap-1 px-2.5 py-1 bg-[#E6B85C] text-[#0A0A0B] font-medium rounded-sm whitespace-nowrap shrink-0 self-start sm:self-auto"
            >
              <RefreshCw className="w-3 h-3" aria-hidden="true" />
              <span>重新绑定至当前版本（不改实测值）</span>
            </button>
          </div>
        )}
      </div>

      {/* Compliance Diagnostics + Read-Only Rework Checklist */}
      <div className="p-4 bg-[#0D0D10] border border-[#222126] rounded-md space-y-3">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="font-medium text-[#F4F1EA]">
            Harness 合规诊断（Fail-Closed）
          </span>
          <span className={`font-medium ${statusTextClass}`}>
            {report.status === 'compliant'
              ? '全部指标合规通过'
              : `${formatComplianceStatusLabel(report.status)} · ${report.issues.length} 项`}
          </span>
        </div>

        {report.issues.length === 0 ? (
          <p className="text-xs text-[#8E8A84]">
            当前录入的实测参数均落在「{harness?.name} ({harness?.version})」约束边界内。
          </p>
        ) : (
          <>
            <ul className="space-y-2">
              {report.issues.map((issue, idx) => (
                <li
                  key={`${issue.metricLabel}-${idx}`}
                  className="text-xs text-[#EAE6DD] pb-2 border-b border-[#1E1D22] last:border-b-0 last:pb-0 space-y-0.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={
                        issue.severity === 'violation'
                          ? 'text-[#E57373] font-medium'
                          : issue.severity === 'untested'
                          ? 'text-[#93B4D8] font-medium'
                          : 'text-[#E6B85C] font-medium'
                      }
                    >
                      {issue.metricLabel}
                    </span>
                    <span className="font-mono text-[11px] text-[#8E8A84] tabular-nums">
                      实测 {issue.actualValue} / 规范 {issue.expectedRange}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#8E8A84]">{issue.message}</p>
                </li>
              ))}
            </ul>

            <button
              type="button"
              onClick={() => setShowReworkChecklist((v) => !v)}
              className="w-full inline-flex items-center justify-center gap-1.5 py-2 px-3 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm transition-colors"
            >
              <ClipboardList className="w-3.5 h-3.5" aria-hidden="true" />
              <span>
                {showReworkChecklist ? '收起返修清单' : '生成返修清单（只读，不改数值）'}
              </span>
            </button>

            {showReworkChecklist && reworkChecklist && (
              <div className="mt-2 p-3 bg-[#141418] border border-[#34323B] rounded-sm space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-medium text-[#F4F1EA]">
                    结构化返修清单 · {reworkChecklist.items.length} 项
                  </span>
                  <button
                    type="button"
                    onClick={handleCopyRework}
                    className="inline-flex items-center gap-1 text-[11px] text-[#EAE6DD] hover:text-white border border-[#34323B] px-2 py-1 rounded-sm"
                  >
                    {copiedRework ? (
                      <Check className="w-3 h-3 text-[#7EC89B]" />
                    ) : (
                      <Copy className="w-3 h-3" />
                    )}
                    <span>{copiedRework ? '已复制' : '复制返修清单 (Markdown)'}</span>
                  </button>
                </div>
                <ol className="space-y-2 text-[11px] text-[#C6C1B9] list-decimal list-inside">
                  {reworkChecklist.items.map((item, idx) => (
                    <li key={`${item.metricLabel}-${idx}`} className="leading-relaxed">
                      <span className="text-[#F4F1EA] font-medium">
                        {item.metricLabel}
                      </span>
                      ：{item.actionHint}
                    </li>
                  ))}
                </ol>
                <p className="text-[10px] text-[#8E8A84] pt-2 border-t border-[#26252B]">
                  {reworkChecklist.readonlyNotice}
                </p>
              </div>
            )}
          </>
        )}
      </div>

      {/* Frozen Notice OR Manual Measured Metrics (P0 transition) */}
      {frozen ? (
        <div className="p-4 bg-[#101319] border border-[#242D3B] rounded-md flex items-start gap-2.5 text-xs text-[#93B4D8]">
          <PauseCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <p className="leading-relaxed">
            「{formatDisciplineLabel(asset.discipline)}」在 P0 阶段已冻结，参数滑块与合规放行已停用。历史数据仅保留只读查阅。
          </p>
        </div>
      ) : (
        <div className="space-y-3 pt-2 border-t border-[#222126]">
          <div className="space-y-0.5">
            <div className="text-xs font-medium text-[#EAE6DD]">
              人工录入实测值（P0 过渡）
            </div>
            <p className="text-[10px] text-[#7C7872]">
              P1 将切换为从 PNG / GLB 文件自动提取；清空任意指标将立即按 Fail-Closed 标记为「待测」。
            </p>
          </div>

          {/* Dominant HEX */}
          <div className="flex items-center justify-between gap-2">
            <label htmlFor="asset-metric-hex" className="text-xs text-[#8E8A84]">
              主色 HEX
            </label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                aria-label="调整资产实测主色"
                value={
                  asset.metrics.dominantHex &&
                  isValidHex(asset.metrics.dominantHex)
                    ? normalizeHex(asset.metrics.dominantHex)
                    : '#4A6B67'
                }
                onChange={(e) =>
                  onUpdateAsset(asset.id, (a) => ({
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
                value={asset.metrics.dominantHex ?? ''}
                placeholder="未采样"
                onChange={(e) => {
                  const val = e.target.value.toUpperCase();
                  onUpdateAsset(asset.id, (a) => ({
                    ...a,
                    metrics: {
                      ...a.metrics,
                      dominantHex: val.trim() ? val : undefined,
                    },
                  }));
                }}
                className="w-24 h-8 px-2 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
              />
              {asset.metrics.dominantHex && (
                <button
                  type="button"
                  onClick={() =>
                    onUpdateAsset(asset.id, (a) => ({
                      ...a,
                      metrics: { ...a.metrics, dominantHex: undefined },
                    }))
                  }
                  className="text-[10px] text-[#8E8A84] hover:text-[#93B4D8] whitespace-nowrap"
                >
                  清空
                </button>
              )}
            </div>
          </div>

          {/* 2D Luminance */}
          {asset.discipline === '2D' && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[#8E8A84]">
                <label htmlFor="asset-metric-lum">画面实测明度</label>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[#F4F1EA] tabular-nums">
                    {typeof asset.metrics.luminance === 'number'
                      ? `${asset.metrics.luminance}%`
                      : '未测'}
                  </span>
                  {typeof asset.metrics.luminance === 'number' && (
                    <button
                      type="button"
                      onClick={() =>
                        onUpdateAsset(asset.id, (a) => ({
                          ...a,
                          metrics: { ...a.metrics, luminance: undefined },
                        }))
                      }
                      className="text-[10px] text-[#8E8A84] hover:text-[#93B4D8]"
                    >
                      清空（标记待测）
                    </button>
                  )}
                </div>
              </div>
              <input
                id="asset-metric-lum"
                type="range"
                min={0}
                max={100}
                value={asset.metrics.luminance ?? 50}
                onChange={(e) =>
                  onUpdateAsset(asset.id, (a) => ({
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

          {/* 3D Metrics */}
          {asset.discipline === '3D' && (
            <div className="space-y-3">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs text-[#8E8A84]">
                  <label htmlFor="asset-metric-rough">实测 PBR 粗糙度</label>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[#F4F1EA] tabular-nums">
                      {typeof asset.metrics.roughness === 'number'
                        ? asset.metrics.roughness.toFixed(2)
                        : '未测'}
                    </span>
                    {typeof asset.metrics.roughness === 'number' && (
                      <button
                        type="button"
                        onClick={() =>
                          onUpdateAsset(asset.id, (a) => ({
                            ...a,
                            metrics: { ...a.metrics, roughness: undefined },
                          }))
                        }
                        className="text-[10px] text-[#8E8A84] hover:text-[#93B4D8]"
                      >
                        清空
                      </button>
                    )}
                  </div>
                </div>
                <input
                  id="asset-metric-rough"
                  type="range"
                  min={0.05}
                  max={1}
                  step={0.02}
                  value={asset.metrics.roughness ?? 0.5}
                  onChange={(e) =>
                    onUpdateAsset(asset.id, (a) => ({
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

              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs text-[#8E8A84]">
                  <label htmlFor="asset-metric-metal">实测金属度</label>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[#F4F1EA] tabular-nums">
                      {typeof asset.metrics.metallic === 'number'
                        ? asset.metrics.metallic.toFixed(2)
                        : '未测'}
                    </span>
                    {typeof asset.metrics.metallic === 'number' && (
                      <button
                        type="button"
                        onClick={() =>
                          onUpdateAsset(asset.id, (a) => ({
                            ...a,
                            metrics: { ...a.metrics, metallic: undefined },
                          }))
                        }
                        className="text-[10px] text-[#8E8A84] hover:text-[#93B4D8]"
                      >
                        清空
                      </button>
                    )}
                  </div>
                </div>
                <input
                  id="asset-metric-metal"
                  type="range"
                  min={0}
                  max={1}
                  step={0.02}
                  value={asset.metrics.metallic ?? 0.1}
                  onChange={(e) =>
                    onUpdateAsset(asset.id, (a) => ({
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
                  value={asset.metrics.textureResolution ?? ''}
                  onChange={(e) =>
                    onUpdateAsset(asset.id, (a) => ({
                      ...a,
                      metrics: {
                        ...a.metrics,
                        textureResolution: e.target.value
                          ? (e.target.value as '512px' | '1K' | '2K' | '4K')
                          : undefined,
                      },
                    }))
                  }
                  className="h-8 px-2.5 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                >
                  <option value="">未检测（待测）</option>
                  <option value="512px">512px</option>
                  <option value="1K">1K</option>
                  <option value="2K">2K</option>
                  <option value="4K">4K</option>
                </select>
              </div>
            </div>
          )}
        </div>
      )}

      <AssetReviewNotes asset={asset} onAddComment={onAddComment} />
    </aside>
  );
}
