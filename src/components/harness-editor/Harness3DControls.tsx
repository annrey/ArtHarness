import type { StyleHarness } from '../../types/harness';

const TEXTURE_BUDGETS = ['512px', '1K', '2K', '4K'] as const;

interface Harness3DControlsProps {
  harness: StyleHarness;
  isLocked: boolean;
  onUpdate: (updater: (h: StyleHarness) => StyleHarness) => void;
}

export function Harness3DControls({
  harness,
  isLocked,
  onUpdate,
}: Harness3DControlsProps) {
  return (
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
            disabled={isLocked}
            value={harness.rules3D.shaderPipeline}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules3D: { ...h.rules3D, shaderPipeline: e.target.value },
              }))
            }
            className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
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
            disabled={isLocked}
            value={harness.rules3D.lightingKeyStyle}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules3D: {
                  ...h.rules3D,
                  lightingKeyStyle: e.target.value,
                },
              }))
            }
            className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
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
              {harness.rules3D.roughnessMin.toFixed(2)}
            </span>
          </label>
          <input
            id="rule-3d-rough-min"
            type="range"
            disabled={isLocked}
            min={0.05}
            max={0.9}
            step={0.02}
            value={harness.rules3D.roughnessMin}
            onChange={(e) => {
              const val = Number(e.target.value);
              onUpdate((h) => ({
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
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="rule-3d-rough-max"
            className="flex justify-between text-xs text-[#9E9992] mb-2"
          >
            <span>PBR 粗糙度上限（最哑光边界）</span>
            <span className="font-mono tabular-nums text-[#F4F1EA]">
              {harness.rules3D.roughnessMax.toFixed(2)}
            </span>
          </label>
          <input
            id="rule-3d-rough-max"
            type="range"
            disabled={isLocked}
            min={0.15}
            max={1.0}
            step={0.02}
            value={harness.rules3D.roughnessMax}
            onChange={(e) => {
              const val = Number(e.target.value);
              onUpdate((h) => ({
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
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="rule-3d-metallic"
            className="flex justify-between text-xs text-[#9E9992] mb-2"
          >
            <span>金属度上限（Metallic Max）</span>
            <span className="font-mono tabular-nums text-[#F4F1EA]">
              {harness.rules3D.metallicMax.toFixed(2)}
            </span>
          </label>
          <input
            id="rule-3d-metallic"
            type="range"
            disabled={isLocked}
            min={0}
            max={1}
            step={0.02}
            value={harness.rules3D.metallicMax}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules3D: {
                  ...h.rules3D,
                  metallicMax: Number(e.target.value),
                },
              }))
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="rule-3d-fog"
            className="flex justify-between text-xs text-[#9E9992] mb-2"
          >
            <span>体积雾气浓度（Atmospheric Fog）</span>
            <span className="font-mono tabular-nums text-[#F4F1EA]">
              {Math.round(harness.rules3D.fogDensity * 100)}%
            </span>
          </label>
          <input
            id="rule-3d-fog"
            type="range"
            disabled={isLocked}
            min={0}
            max={1}
            step={0.05}
            value={harness.rules3D.fogDensity}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules3D: {
                  ...h.rules3D,
                  fogDensity: Number(e.target.value),
                },
              }))
            }
            className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>
      </div>

      <div className="pt-4 border-t border-[#222126] flex items-center justify-between gap-4">
        <label htmlFor="rule-3d-texture" className="text-xs text-[#9E9992]">
          贴图分辨率预算上限
        </label>
        <select
          id="rule-3d-texture"
          disabled={isLocked}
          value={harness.rules3D.textureBudget}
          onChange={(e) =>
            onUpdate((h) => ({
              ...h,
              rules3D: {
                ...h.rules3D,
                textureBudget: e.target
                  .value as (typeof TEXTURE_BUDGETS)[number],
              },
            }))
          }
          className="h-9 px-3 text-xs font-mono bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md disabled:opacity-55 disabled:cursor-not-allowed"
        >
          {TEXTURE_BUDGETS.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
