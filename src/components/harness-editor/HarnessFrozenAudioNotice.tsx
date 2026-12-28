import { PauseCircle } from 'lucide-react';
import type { StyleHarness } from '../../types/harness';

interface HarnessFrozenAudioNoticeProps {
  harness: StyleHarness;
}

export function HarnessFrozenAudioNotice({
  harness,
}: HarnessFrozenAudioNoticeProps) {
  return (
    <div className="p-6 bg-[#101013] border border-[#26252B] rounded-md space-y-4">
      <div className="flex items-start gap-3">
        <PauseCircle
          className="w-5 h-5 text-[#93B4D8] shrink-0 mt-0.5"
          aria-hidden="true"
        />
        <div className="space-y-1.5">
          <h2 className="font-editorial text-lg font-semibold text-[#F4F1EA]">
            空间音频与影视调色通道已在 P0 阶段冻结
          </h2>
          <p className="text-xs text-[#9E9992] leading-relaxed">
            按照规划指南，ArtHarness 当前聚焦于游戏{' '}
            <strong className="text-[#EAE6DD]">2D / 3D</strong>{' '}
            资产的约束编译、溯源与自动校验闭环。为避免范围过早铺开，
            <code>SpatialAudio</code> 与 <code>FilmGrading</code>{' '}
            的编辑、试听与合规放行已暂停；关联的历史演示资产均按 Fail-Closed 标记为{' '}
            <span className="text-[#93B4D8] font-medium">待测（untested）</span>。
          </p>
        </div>
      </div>

      <div className="pt-4 border-t border-[#222126] grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs text-[#8E8A84]">
        <div>
          <span className="text-[#7C7872]">历史留档引擎：</span>
          <span className="text-[#C6C1B9]">{harness.rulesAudio.spatializer}</span>
        </div>
        <div>
          <span className="text-[#7C7872]">历史目标响度：</span>
          <span className="font-mono text-[#C6C1B9]">
            {harness.rulesAudio.targetLufs} ± {harness.rulesAudio.lufsTolerance} LUFS
          </span>
        </div>
        <div>
          <span className="text-[#7C7872]">历史混响范围：</span>
          <span className="font-mono text-[#C6C1B9]">
            {harness.rulesAudio.rt60Min.toFixed(1)}s –{' '}
            {harness.rulesAudio.rt60Max.toFixed(1)}s
          </span>
        </div>
        <div>
          <span className="text-[#7C7872]">重启条件：</span>
          <span className="text-[#C6C1B9]">P0–P3（2D/3D）跑通后按需立项</span>
        </div>
      </div>
    </div>
  );
}
