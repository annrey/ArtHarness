import type { ProjectAsset, StyleHarness } from '../../types/harness';
import {
  computeHarnessStats,
  getHarnessSignatureHex,
} from '../../utils/harnessEngine';
import { ResilientImage } from '../ResilientImage';

interface HarnessFilmstripSelectorProps {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  activeHarnessId: string;
  onSelectHarness: (id: string) => void;
}

export function HarnessFilmstripSelector({
  harnesses,
  assets,
  activeHarnessId,
  onSelectHarness,
}: HarnessFilmstripSelectorProps) {
  return (
    <section aria-label="风格规范胶片选择器" className="space-y-3">
      <div className="flex items-center justify-between text-xs text-[#8E8A84]">
        <span>游戏 2D / 3D 约束工坊 · 选择风格规范</span>
        <span className="font-mono tabular-nums">
          共 {harnesses.length} 套规范 · 已冻结规范需升版后编辑
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {harnesses.map((h) => {
          const isSelected = h.id === activeHarnessId;
          const hStats = computeHarnessStats(h, assets);
          const hSig = getHarnessSignatureHex(h);
          return (
            <button
              key={h.id}
              type="button"
              onClick={() => onSelectHarness(h.id)}
              aria-current={isSelected ? 'true' : undefined}
              style={isSelected ? { borderColor: hSig } : undefined}
              className={`group text-left rounded-sm overflow-hidden border transition-colors ${
                isSelected
                  ? 'bg-[#16151A]'
                  : 'bg-[#101013] border-[#222126] hover:border-[#3A3842]'
              }`}
            >
              <div className="relative aspect-[16/10] w-full overflow-hidden">
                <ResilientImage
                  src={h.coverImage}
                  alt={h.name}
                  className={`w-full h-full object-cover transition-opacity ${
                    isSelected
                      ? 'opacity-100'
                      : 'opacity-65 group-hover:opacity-90'
                  }`}
                />
                <span className="absolute bottom-1.5 left-2 text-[10px] font-mono text-white/90 bg-black/55 px-1.5 py-0.5 rounded-[2px]">
                  {h.code} · {h.version}
                </span>
                {h.status === 'locked' && (
                  <span className="absolute top-1.5 right-1.5 text-[10px] font-mono text-[#E6B85C] bg-black/65 px-1.5 py-0.5 rounded-[2px]">
                    只读
                  </span>
                )}
              </div>
              <div className="p-2.5 space-y-0.5">
                <div className="text-xs font-medium text-[#F4F1EA] truncate">
                  {h.name}
                </div>
                <div className="text-[10px] text-[#8E8A84] tabular-nums">
                  {hStats.totalAssets} 资产
                  {hStats.violationCount > 0 && (
                    <span className="text-[#E57373] ml-1">
                      · {hStats.violationCount} 偏离
                    </span>
                  )}
                  {hStats.untestedCount > 0 && (
                    <span className="text-[#93B4D8] ml-1">
                      · {hStats.untestedCount} 待测
                    </span>
                  )}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
