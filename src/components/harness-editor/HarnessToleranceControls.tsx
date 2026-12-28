import type { ComplianceToleranceConfig, StyleHarness } from '../../types/harness';
import { DEFAULT_COMPLIANCE_TOLERANCES } from '../../utils/harnessEngine';

interface HarnessToleranceControlsProps {
  harness: StyleHarness;
  isLocked: boolean;
  onUpdate: (updater: (h: StyleHarness) => StyleHarness) => void;
}

export function HarnessToleranceControls({
  harness,
  isLocked,
  onUpdate,
}: HarnessToleranceControlsProps) {
  const tol: ComplianceToleranceConfig = {
    ...DEFAULT_COMPLIANCE_TOLERANCES,
    ...(harness.tolerances ?? {}),
  };

  const updateTol = (patch: Partial<ComplianceToleranceConfig>) => {
    onUpdate((h) => ({
      ...h,
      tolerances: {
        ...DEFAULT_COMPLIANCE_TOLERANCES,
        ...(h.tolerances ?? {}),
        ...patch,
      },
    }));
  };

  return (
    <div className="p-4 bg-[#0F0F12] border border-[#222126] rounded-md space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1">
        <h3 className="text-xs font-medium text-[#F4F1EA]">
          判定容差与分级阈值（可配置，不再硬编码）
        </h3>
        <span className="text-[11px] text-[#7C7872]">
          控制 warning ↔ violation 的切换边界
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div>
          <label
            htmlFor="tol-color-mult"
            className="flex justify-between text-[11px] text-[#9E9992] mb-1"
          >
            <span>色差违规倍率</span>
            <span className="font-mono text-[#F4F1EA] tabular-nums">
              {tol.colorViolationMultiplier.toFixed(2)}x
            </span>
          </label>
          <input
            id="tol-color-mult"
            type="range"
            disabled={isLocked}
            min={1.0}
            max={2.0}
            step={0.05}
            value={tol.colorViolationMultiplier}
            onChange={(e) =>
              updateTol({ colorViolationMultiplier: Number(e.target.value) })
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="tol-lum-margin"
            className="flex justify-between text-[11px] text-[#9E9992] mb-1"
          >
            <span>明度违规余量</span>
            <span className="font-mono text-[#F4F1EA] tabular-nums">
              ±{tol.luminanceViolationMargin}%
            </span>
          </label>
          <input
            id="tol-lum-margin"
            type="range"
            disabled={isLocked}
            min={0}
            max={25}
            step={1}
            value={tol.luminanceViolationMargin}
            onChange={(e) =>
              updateTol({ luminanceViolationMargin: Number(e.target.value) })
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="tol-rough-margin"
            className="flex justify-between text-[11px] text-[#9E9992] mb-1"
          >
            <span>粗糙度违规余量</span>
            <span className="font-mono text-[#F4F1EA] tabular-nums">
              ±{tol.roughnessViolationMargin.toFixed(2)}
            </span>
          </label>
          <input
            id="tol-rough-margin"
            type="range"
            disabled={isLocked}
            min={0}
            max={0.3}
            step={0.02}
            value={tol.roughnessViolationMargin}
            onChange={(e) =>
              updateTol({ roughnessViolationMargin: Number(e.target.value) })
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="tol-metal-margin"
            className="flex justify-between text-[11px] text-[#9E9992] mb-1"
          >
            <span>金属度违规余量</span>
            <span className="font-mono text-[#F4F1EA] tabular-nums">
              ±{tol.metallicViolationMargin.toFixed(2)}
            </span>
          </label>
          <input
            id="tol-metal-margin"
            type="range"
            disabled={isLocked}
            min={0}
            max={0.4}
            step={0.02}
            value={tol.metallicViolationMargin}
            onChange={(e) =>
              updateTol({ metallicViolationMargin: Number(e.target.value) })
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div className="sm:col-span-2 lg:col-span-2 flex items-center justify-between gap-3 pt-1">
          <label
            htmlFor="tol-tex-severity"
            className="text-[11px] text-[#9E9992]"
          >
            贴图分辨率超限严重度
          </label>
          <select
            id="tol-tex-severity"
            disabled={isLocked}
            value={tol.textureExceedSeverity}
            onChange={(e) =>
              updateTol({
                textureExceedSeverity: e.target.value as 'warning' | 'violation',
              })
            }
            className="h-8 px-2.5 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-sm disabled:opacity-55 disabled:cursor-not-allowed"
          >
            <option value="warning">warning（待修正）</option>
            <option value="violation">violation（偏离拦截）</option>
          </select>
        </div>
      </div>
    </div>
  );
}
