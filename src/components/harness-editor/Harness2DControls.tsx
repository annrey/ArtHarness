import { Plus, X } from 'lucide-react';
import { useState } from 'react';
import type { StyleHarness } from '../../types/harness';

interface Harness2DControlsProps {
  harness: StyleHarness;
  isLocked: boolean;
  onUpdate: (updater: (h: StyleHarness) => StyleHarness) => void;
}

export function Harness2DControls({
  harness,
  isLocked,
  onUpdate,
}: Harness2DControlsProps) {
  const [newForbidden2D, setNewForbidden2D] = useState('');

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label
            htmlFor="rule-2d-linework"
            className="block text-xs text-[#9E9992] mb-1.5"
          >
            线条与轮廓规范
          </label>
          <input
            id="rule-2d-linework"
            type="text"
            disabled={isLocked}
            value={harness.rules2D.lineworkStyle}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules2D: { ...h.rules2D, lineworkStyle: e.target.value },
              }))
            }
            className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>

        <div>
          <label
            htmlFor="rule-2d-brush"
            className="block text-xs text-[#9E9992] mb-1.5"
          >
            笔触与纸面质感
          </label>
          <input
            id="rule-2d-brush"
            type="text"
            disabled={isLocked}
            value={harness.rules2D.brushTexture}
            onChange={(e) =>
              onUpdate((h) => ({
                ...h,
                rules2D: { ...h.rules2D, brushTexture: e.target.value },
              }))
            }
            className="w-full h-10 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA] disabled:opacity-55 disabled:cursor-not-allowed"
          />
        </div>
      </div>

      {/* Tonal Sliders */}
      <div className="space-y-5 pt-4 border-t border-[#222126]">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          <div>
            <label
              htmlFor="rule-2d-lum-min"
              className="flex justify-between text-xs text-[#9E9992] mb-2"
            >
              <span>暗部下限（防死黑）</span>
              <span className="font-mono tabular-nums text-[#F4F1EA]">
                {harness.rules2D.luminanceMin}%
              </span>
            </label>
            <input
              id="rule-2d-lum-min"
              type="range"
              disabled={isLocked}
              min={0}
              max={60}
              value={harness.rules2D.luminanceMin}
              onChange={(e) => {
                const val = Number(e.target.value);
                onUpdate((h) => ({
                  ...h,
                  rules2D: {
                    ...h.rules2D,
                    luminanceMin: Math.min(val, h.rules2D.luminanceMax - 5),
                  },
                }));
              }}
              className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
            />
          </div>

          <div>
            <label
              htmlFor="rule-2d-lum-max"
              className="flex justify-between text-xs text-[#9E9992] mb-2"
            >
              <span>高光上限（防过曝）</span>
              <span className="font-mono tabular-nums text-[#F4F1EA]">
                {harness.rules2D.luminanceMax}%
              </span>
            </label>
            <input
              id="rule-2d-lum-max"
              type="range"
              disabled={isLocked}
              min={40}
              max={100}
              value={harness.rules2D.luminanceMax}
              onChange={(e) => {
                const val = Number(e.target.value);
                onUpdate((h) => ({
                  ...h,
                  rules2D: {
                    ...h.rules2D,
                    luminanceMax: Math.max(val, h.rules2D.luminanceMin + 5),
                  },
                }));
              }}
              className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
            />
          </div>

          <div>
            <label
              htmlFor="rule-2d-grain"
              className="flex justify-between text-xs text-[#9E9992] mb-2"
            >
              <span>胶片 / 纸纹颗粒强度</span>
              <span className="font-mono tabular-nums text-[#F4F1EA]">
                {harness.rules2D.grainIntensity}%
              </span>
            </label>
            <input
              id="rule-2d-grain"
              type="range"
              disabled={isLocked}
              min={0}
              max={100}
              value={harness.rules2D.grainIntensity}
              onChange={(e) =>
                onUpdate((h) => ({
                  ...h,
                  rules2D: {
                    ...h.rules2D,
                    grainIntensity: Number(e.target.value),
                  },
                }))
              }
              className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
            />
          </div>

          <div>
            <label
              htmlFor="rule-2d-delta-e"
              className="flex justify-between text-xs text-[#9E9992] mb-2"
            >
              <span>色板容差上限（CIEDE2000 ΔE00）</span>
              <span className="font-mono tabular-nums text-[#F4F1EA]">
                ≤ {harness.rules2D.maxColorDriftDeltaE}
              </span>
            </label>
            <input
              id="rule-2d-delta-e"
              type="range"
              disabled={isLocked}
              min={4}
              max={35}
              value={harness.rules2D.maxColorDriftDeltaE}
              onChange={(e) =>
                onUpdate((h) => ({
                  ...h,
                  rules2D: {
                    ...h.rules2D,
                    maxColorDriftDeltaE: Number(e.target.value),
                  },
                }))
              }
              className="w-full disabled:opacity-55 disabled:cursor-not-allowed"
            />
          </div>
        </div>
      </div>

      {/* Forbidden Motifs */}
      <div className="space-y-3 pt-4 border-t border-[#222126]">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-[#EAE6DD]">
            禁用视觉表现条款（P1 将由 VLM 逐条核查）
          </span>
        </div>
        <ul className="divide-y divide-[#222126]">
          {harness.rules2D.forbiddenMotifs.map((motif, idx) => (
            <li
              key={`${motif}-${idx}`}
              className="py-2.5 flex items-center justify-between gap-3 text-xs text-[#D8D4CC]"
            >
              <span>{motif}</span>
              {!isLocked && (
                <button
                  type="button"
                  aria-label={`移除禁用条款 ${motif}`}
                  onClick={() =>
                    onUpdate((h) => ({
                      ...h,
                      rules2D: {
                        ...h.rules2D,
                        forbiddenMotifs: h.rules2D.forbiddenMotifs.filter(
                          (_, i) => i !== idx
                        ),
                      },
                    }))
                  }
                  className="text-[#7C7872] hover:text-[#E57373] transition-colors"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </li>
          ))}
        </ul>
        {!isLocked && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const val = newForbidden2D.trim();
              if (!val) return;
              onUpdate((h) => ({
                ...h,
                rules2D: {
                  ...h.rules2D,
                  forbiddenMotifs: [...h.rules2D.forbiddenMotifs, val],
                },
              }));
              setNewForbidden2D('');
            }}
            className="flex gap-2 pt-1"
          >
            <input
              type="text"
              aria-label="新增 2D 禁用表现条款"
              value={newForbidden2D}
              onChange={(e) => setNewForbidden2D(e.target.value)}
              placeholder="新增禁用条款，例如：禁止使用高饱和紫青霓虹光晕"
              className="flex-1 h-9 px-3 text-xs bg-[#121215] border border-[#26252B] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1 px-3.5 h-9 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md whitespace-nowrap"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              <span>添加</span>
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
