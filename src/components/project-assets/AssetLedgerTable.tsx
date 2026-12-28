import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  XCircle,
} from 'lucide-react';
import type {
  ComplianceReport,
  ProjectAsset,
  StyleHarness,
} from '../../types/harness';
import {
  formatComplianceStatusLabel,
  formatDisciplineLabel,
  formatHarnessRef,
  isDisciplineFrozen,
} from '../../utils/harnessEngine';

export interface EvaluatedAssetRow {
  asset: ProjectAsset;
  harness: StyleHarness | undefined;
  report: ComplianceReport;
}

interface AssetLedgerTableProps {
  rows: EvaluatedAssetRow[];
  selectedAssetId: string | null;
  onSelectAsset: (assetId: string) => void;
  onClearFilters: () => void;
}

export function AssetLedgerTable({
  rows,
  selectedAssetId,
  onSelectAsset,
  onClearFilters,
}: AssetLedgerTableProps) {
  if (rows.length === 0) {
    return (
      <div className="lg:col-span-7 border-t border-[#222126]">
        <div className="py-14 px-6 text-center space-y-3">
          <p className="text-sm font-medium text-[#F4F1EA]">
            当前筛选下暂无匹配的项目资产
          </p>
          <button
            type="button"
            onClick={onClearFilters}
            className="px-3.5 py-2 text-xs text-[#D8D4CC] border border-[#28272D] rounded-md"
          >
            清除全部筛选
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="lg:col-span-7 border-t border-[#222126]">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-[#222126] text-[#8E8A84]">
              <th className="py-3 pr-4 font-medium">项目资产</th>
              <th className="py-3 px-3 font-medium">绑定规范 / 版本</th>
              <th className="py-3 px-3 font-medium">管线</th>
              <th className="py-3 pl-3 font-medium text-right">判定状态</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1E1D22]">
            {rows.map(({ asset, harness, report }) => {
              const isSelected = selectedAssetId === asset.id;
              const frozen = isDisciplineFrozen(asset.discipline);
              const expectedRef = harness
                ? formatHarnessRef(harness.id, harness.version)
                : '';
              const drifted =
                !frozen && Boolean(expectedRef) && asset.harnessRef !== expectedRef;

              const statusColor =
                report.status === 'compliant'
                  ? 'text-[#7EC89B]'
                  : report.status === 'warning'
                  ? 'text-[#E6B85C]'
                  : report.status === 'untested'
                  ? 'text-[#93B4D8]'
                  : 'text-[#E57373]';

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
                      onClick={() => onSelectAsset(asset.id)}
                      className="text-left flex items-center gap-3 w-full focus-visible:outline-2 focus-visible:outline-[#F4F1EA]"
                    >
                      <span
                        aria-hidden="true"
                        style={{
                          backgroundColor:
                            asset.metrics.dominantHex ?? '#1E1D22',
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
                    <div
                      className={`font-mono text-[11px] ${
                        drifted ? 'text-[#E6B85C]' : 'text-[#8E8A84]'
                      }`}
                    >
                      {asset.harnessRef || harness?.code || '未绑定'}
                      {drifted && ' (漂移)'}
                    </div>
                    <div className="truncate max-w-[140px]">
                      {harness?.name ?? '无规范'}
                    </div>
                  </td>
                  <td className="py-3.5 px-3 text-[#9E9992] whitespace-nowrap">
                    <span>{formatDisciplineLabel(asset.discipline)}</span>
                    {frozen && (
                      <span className="ml-1.5 text-[10px] px-1.5 py-0.5 bg-[#19202B] text-[#93B4D8] rounded-[2px]">
                        已冻结
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 pl-3 pr-2 text-right whitespace-nowrap">
                    <span
                      className={`inline-flex items-center gap-1 font-medium ${statusColor}`}
                    >
                      {report.status === 'compliant' && (
                        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      {report.status === 'warning' && (
                        <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      {report.status === 'untested' && (
                        <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      {report.status === 'violation' && (
                        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <span>{formatComplianceStatusLabel(report.status)}</span>
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
