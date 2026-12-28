import { PauseCircle } from 'lucide-react';
import type { StyleHarness } from '../../types/harness';
import { ResilientImage } from '../ResilientImage';

export type HarnessEditorChannel = '2D' | '3D' | 'SpatialAudio';

interface HarnessLookDevMonitorProps {
  harness: StyleHarness;
  channel: HarnessEditorChannel;
  sigHex: string;
}

export function HarnessLookDevMonitor({
  harness,
  channel,
  sigHex,
}: HarnessLookDevMonitorProps) {
  const lumSpan = Math.max(
    15,
    harness.rules2D.luminanceMax - harness.rules2D.luminanceMin
  );
  const liveContrast = Number((0.72 + (lumSpan / 100) * 0.52).toFixed(2));
  const liveBrightness = Number(
    (
      0.78 +
      ((harness.rules2D.luminanceMin + harness.rules2D.luminanceMax) / 200) *
        0.44
    ).toFixed(2)
  );

  return (
    <aside className="lg:col-span-5 bg-[#121215] border border-[#242329] rounded-md p-5 space-y-5">
      {channel === '2D' && (
        <>
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-[#F4F1EA]">2D 影调约束监视器</span>
            <span className="font-mono text-[#9E9992] tabular-nums">
              明度 {harness.rules2D.luminanceMin}%–
              {harness.rules2D.luminanceMax}% · 颗粒{' '}
              {harness.rules2D.grainIntensity}%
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
                src={harness.coverImage}
                alt={`${harness.name} 影调监视预览`}
                className="w-full h-full object-cover"
              />
            </div>
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 studio-grain"
              style={{
                opacity: Math.min(0.9, harness.rules2D.grainIntensity / 100),
              }}
            />
          </div>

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
                style={{ width: `${harness.rules2D.luminanceMin}%` }}
              />
              <div
                aria-hidden="true"
                className="absolute inset-y-0 right-0 bg-black/75"
                style={{ width: `${100 - harness.rules2D.luminanceMax}%` }}
              />
              <div
                aria-hidden="true"
                className="absolute inset-y-0 border-x-2"
                style={{
                  borderColor: sigHex,
                  left: `${harness.rules2D.luminanceMin}%`,
                  width: `${Math.max(
                    2,
                    harness.rules2D.luminanceMax - harness.rules2D.luminanceMin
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
              M ≤ {harness.rules3D.metallicMax.toFixed(2)} · 雾度{' '}
              {Math.round(harness.rules3D.fogDensity * 100)}%
            </span>
          </div>

          <div
            className="relative p-6 rounded-sm border border-[#242329] overflow-hidden"
            style={{
              background: `linear-gradient(180deg, ${
                harness.palette[0]?.hex ?? '#1E2128'
              }33 0%, #0A0A0B 100%)`,
            }}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 transition-opacity duration-200"
              style={{
                background: `linear-gradient(0deg, ${
                  harness.palette[0]?.hex ?? '#7A828C'
                } 0%, transparent 72%)`,
                opacity: harness.rules3D.fogDensity * 0.42,
              }}
            />

            <div className="relative grid grid-cols-2 gap-6 items-center">
              {(
                [
                  { label: '光泽下限', r: harness.rules3D.roughnessMin },
                  { label: '哑光上限', r: harness.rules3D.roughnessMax },
                ] as const
              ).map((item) => {
                const base = harness.palette[1]?.hex ?? '#555A62';
                const size = Math.round(12 + item.r * 54);
                const alpha = Number(
                  Math.max(
                    0.08,
                    0.88 - item.r * 0.68 + harness.rules3D.metallicMax * 0.14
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
            任意 3D 资产的材质粗糙度需落在左右两颗标定球的光泽区间之间。P3 将通过 glTF /
            Blender 转台自动提取并校验。
          </p>
        </>
      )}

      {channel === 'SpatialAudio' && (
        <div className="py-12 text-center space-y-3">
          <PauseCircle
            className="w-8 h-8 text-[#93B4D8] mx-auto"
            aria-hidden="true"
          />
          <div className="text-sm font-medium text-[#F4F1EA]">
            空间音频预览已停用（远期规划）
          </div>
          <p className="text-xs text-[#8E8A84] leading-relaxed max-w-xs mx-auto">
            P0 阶段已冻结实时混响试听与声学指标放行，资源集中投入游戏 2D / 3D 校验闭环。
          </p>
        </div>
      )}
    </aside>
  );
}
