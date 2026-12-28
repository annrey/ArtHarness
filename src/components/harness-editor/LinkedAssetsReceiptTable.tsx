import { ArrowUpRight } from 'lucide-react';
import type { ProjectAsset, StyleHarness } from '../../types/harness';
import {
  evaluateAssetCompliance,
  formatComplianceStatusLabel,
  formatDisciplineLabel,
  formatHarnessRef,
  isDisciplineFrozen,
} from '../../utils/harnessEngine';

interface LinkedAssetsReceiptTableProps {
  harness: StyleHarness;
  linkedAssets: ProjectAsset[];
  onJumpToAssets: (harnessId: string) => void;
}

export function LinkedAssetsReceiptTable({
  harness,
  linkedAssets,
  onJumpToAssets,
}: LinkedAssetsReceiptTableProps) {
  const expectedRef = formatHarnessRef(harness.id, harness.version);

  return (
    <section className="pt-8 border-t border-[#222126] space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="font-editorial text-xl font-semibold text-[#F4F1EA]">
            关联资产校验回执
          </h2>
          <p className="text-xs text-[#8E8A84] mt-0.5">
            当前规范版本 <code className="font-mono text-[#EAE6DD]">{expectedRef}</code>
            ；缺数据或已冻结通道按 Fail-Closed 标记为「待测」。
          </p>
        </div>
        <button
          type="button"
          onClick={() => onJumpToAssets(harness.id)}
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
                <th className="py-3 px-3 font-medium">绑定版本</th>
                <th className="py-3 px-3 font-medium">关键采样值</th>
                <th className="py-3 pl-3 font-medium text-right">判定结论</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E1D22]">
              {linkedAssets.map((asset) => {
                const report = evaluateAssetCompliance(asset, harness);
                const drifted =
                  !isDisciplineFrozen(asset.discipline) &&
                  asset.harnessRef !== expectedRef;
                const statusClass =
                  report.status === 'compliant'
                    ? 'text-[#7EC89B]'
                    : report.status === 'warning'
                    ? 'text-[#E6B85C]'
                    : report.status === 'untested'
                    ? 'text-[#93B4D8]'
                    : 'text-[#E57373]';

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
                      {isDisciplineFrozen(asset.discipline) && (
                        <span className="ml-1.5 text-[10px] text-[#93B4D8]">
                          (冻结)
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-3 font-mono text-[11px] whitespace-nowrap">
                      <span
                        className={drifted ? 'text-[#E6B85C]' : 'text-[#9E9992]'}
                      >
                        {asset.harnessRef || '未固定'}
                      </span>
                    </td>
                    <td className="py-3.5 px-3 font-mono text-[11px] text-[#9E9992] tabular-nums">
                      {asset.discipline === '3D' && (
                        <span>
                          R={asset.metrics.roughness?.toFixed(2) ?? '未测'} · M=
                          {asset.metrics.metallic?.toFixed(2) ?? '未测'} ·{' '}
                          {asset.metrics.textureResolution ?? '未测'}
                        </span>
                      )}
                      {isDisciplineFrozen(asset.discipline) && (
                        <span className="text-[#7C7872]">通道已冻结</span>
                      )}
                      {asset.discipline === '2D' && (
                        <span className="inline-flex items-center gap-1.5">
                          <span
                            className="inline-block w-3 h-3 rounded-[2px] border border-white/15"
                            style={{
                              backgroundColor:
                                asset.metrics.dominantHex ?? '#1E1D22',
                            }}
                          />
                          <span>
                            {asset.metrics.dominantHex ?? '未测色'} · 明度{' '}
                            {typeof asset.metrics.luminance === 'number'
                              ? `${asset.metrics.luminance}%`
                              : '未测'}
                          </span>
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 pl-3 text-right">
                      <div className={`font-medium ${statusClass}`}>
                        {formatComplianceStatusLabel(report.status)}
                        {report.issues.length > 0 &&
                          `（${report.issues.length} 项）`}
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
  );
}
