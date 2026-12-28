import {
  Check,
  Copy,
  FileCode2,
  GitBranchPlus,
  Lock,
  Trash2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type {
  HarnessStatus,
  ProjectAsset,
  StyleHarness,
} from '../types/harness';
import {
  computeHarnessStats,
  formatHarnessAsMarkdown,
  formatStatusLabel,
  getHarnessSignatureHex,
} from '../utils/harnessEngine';
import { Harness2DControls } from './harness-editor/Harness2DControls';
import { Harness3DControls } from './harness-editor/Harness3DControls';
import { HarnessFilmstripSelector } from './harness-editor/HarnessFilmstripSelector';
import { HarnessFrozenAudioNotice } from './harness-editor/HarnessFrozenAudioNotice';
import {
  HarnessLookDevMonitor,
  type HarnessEditorChannel,
} from './harness-editor/HarnessLookDevMonitor';
import { HarnessToleranceControls } from './harness-editor/HarnessToleranceControls';
import { LinkedAssetsReceiptTable } from './harness-editor/LinkedAssetsReceiptTable';

interface HarnessEditorViewProps {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  activeHarnessId: string;
  onSelectHarness: (id: string) => void;
  onUpdateHarness: (
    harnessId: string,
    updater: (h: StyleHarness) => StyleHarness
  ) => void;
  onSetHarnessStatus: (harnessId: string, status: HarnessStatus) => void;
  onBumpVersionToDraft: (harnessId: string) => void;
  onDeleteHarness: (harnessId: string) => void;
  onJumpToAssets: (harnessId: string) => void;
}

export function HarnessEditorView({
  harnesses,
  assets,
  activeHarnessId,
  onSelectHarness,
  onUpdateHarness,
  onSetHarnessStatus,
  onBumpVersionToDraft,
  onDeleteHarness,
  onJumpToAssets,
}: HarnessEditorViewProps) {
  const [channel, setChannel] = useState<HarnessEditorChannel>('2D');
  const [copiedSpec, setCopiedSpec] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const activeHarness = useMemo(
    () =>
      harnesses.find((h) => h.id === activeHarnessId) ?? harnesses[0] ?? null,
    [harnesses, activeHarnessId]
  );

  useEffect(() => {
    setConfirmDelete(false);
  }, [activeHarness?.id]);

  if (!activeHarness) {
    return (
      <div className="py-16 text-center border border-[#222126] rounded-md text-sm text-[#9E9992]">
        请先创建一套风格规范以配置游戏 2D / 3D 约束。
      </div>
    );
  }

  const isLocked = activeHarness.status === 'locked';
  const linkedAssets = assets.filter((a) => a.harnessId === activeHarness.id);
  const stats = computeHarnessStats(activeHarness, assets);
  const sigHex = getHarnessSignatureHex(activeHarness);

  const handleUpdate = (updater: (h: StyleHarness) => StyleHarness) => {
    if (isLocked) return;
    onUpdateHarness(activeHarness.id, updater);
  };

  const handleCopyMarkdown = () => {
    const md = formatHarnessAsMarkdown(activeHarness, linkedAssets);
    navigator.clipboard?.writeText(md).catch(() => {});
    setCopiedSpec(true);
    window.setTimeout(() => setCopiedSpec(false), 1800);
  };

  const handleDownloadHarnessJson = () => {
    const payload = JSON.stringify(
      {
        schema: 'art-harness-contract/v2',
        harness: activeHarness,
        linkedAssetIds: linkedAssets.map((a) => a.assetCode),
      },
      null,
      2
    );
    const blob = new Blob([payload], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${activeHarness.code.toLowerCase()}-${activeHarness.version}-harness.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-10">
      <HarnessFilmstripSelector
        harnesses={harnesses}
        assets={assets}
        activeHarnessId={activeHarness.id}
        onSelectHarness={onSelectHarness}
      />

      {/* Editorial Header + Lock Banner + Channel Navigation */}
      <section className="pb-6 border-b border-[#222126] space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
          <div className="space-y-1.5">
            <div className="text-xs font-mono text-[#8E8A84]">
              {activeHarness.code} · {activeHarness.category} ·{' '}
              {activeHarness.version} · {formatStatusLabel(activeHarness.status)}
            </div>
            <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">
              {activeHarness.name}
            </h1>
            <p className="text-xs text-[#9E9992]">{activeHarness.projectScope}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <label htmlFor="harness-status-select" className="sr-only">
              规范状态
            </label>
            <select
              id="harness-status-select"
              value={activeHarness.status}
              onChange={(e) =>
                onSetHarnessStatus(
                  activeHarness.id,
                  e.target.value as HarnessStatus
                )
              }
              className="h-9 px-3 text-xs bg-[#121215] border border-[#28272D] text-[#F4F1EA] rounded-md focus:outline-none focus:border-[#F4F1EA]"
            >
              <option value="draft">探索草稿</option>
              <option value="review">团队评审中</option>
              <option value="locked">已冻结生效</option>
            </select>

            <button
              type="button"
              onClick={handleCopyMarkdown}
              className="inline-flex items-center gap-1.5 h-9 px-3 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              {copiedSpec ? (
                <Check className="w-3.5 h-3.5 text-[#7EC89B]" />
              ) : (
                <Copy className="w-3.5 h-3.5" />
              )}
              <span>{copiedSpec ? '已复制手册' : '复制 Markdown'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadHarnessJson}
              className="inline-flex items-center gap-1.5 h-9 px-3 text-xs text-[#D8D4CC] border border-[#28272D] hover:border-[#46444E] hover:text-white rounded-md transition-colors whitespace-nowrap"
            >
              <FileCode2 className="w-3.5 h-3.5" aria-hidden="true" />
              <span>导出 JSON 契约</span>
            </button>

            {harnesses.length > 1 &&
              (!confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  aria-label={`删除规范 ${activeHarness.name}`}
                  className="h-9 w-9 inline-flex items-center justify-center text-[#8E8A84] hover:text-[#E57373] border border-[#28272D] rounded-md transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    onDeleteHarness(activeHarness.id);
                    setConfirmDelete(false);
                  }}
                  className="h-9 px-3 text-xs font-medium text-white bg-[#B93838] hover:bg-[#9E2B2B] rounded-md transition-colors whitespace-nowrap"
                >
                  确认删除
                </button>
              ))}
          </div>
        </div>

        {/* Locked Write-Protection Banner */}
        {isLocked && (
          <div className="p-3.5 bg-[#17140F] border border-[#5A4726] rounded-md flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start sm:items-center gap-2.5 text-xs text-[#EED5A4]">
              <Lock className="w-4 h-4 text-[#E6B85C] shrink-0" aria-hidden="true" />
              <span>
                当前规范已冻结生效（只读），禁止直接修改约束参数。若需调整规则，请升版为新草稿（既有资产会保留原版本引用并提示漂移）。
              </span>
            </div>
            <button
              type="button"
              onClick={() => onBumpVersionToDraft(activeHarness.id)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#0A0A0B] bg-[#E6B85C] hover:bg-[#F0C875] rounded-md transition-colors whitespace-nowrap shrink-0 self-start sm:self-auto"
            >
              <GitBranchPlus className="w-3.5 h-3.5" aria-hidden="true" />
              <span>升版为新草稿</span>
            </button>
          </div>
        )}

        {/* Art Direction Statement */}
        <div className="space-y-1.5">
          <label
            htmlFor="art-direction-note"
            className="block text-[11px] text-[#8E8A84]"
          >
            艺术指导总纲与制片红线
          </label>
          <textarea
            id="art-direction-note"
            rows={2}
            disabled={isLocked}
            value={activeHarness.artDirectionNote}
            onChange={(e) =>
              handleUpdate((h) => ({
                ...h,
                artDirectionNote: e.target.value,
              }))
            }
            className="w-full px-3.5 py-2.5 text-sm bg-[#111114] border border-[#242329] text-[#EAE6DD] rounded-md focus:outline-none focus:border-[#F4F1EA] resize-none leading-relaxed disabled:opacity-60 disabled:cursor-not-allowed"
          />
        </div>

        {/* Channel Switcher + 4-State Compliance Counter */}
        <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
          <div
            role="tablist"
            aria-label="多模态约束通道"
            className="flex flex-wrap items-center gap-6"
          >
            {(
              [
                { id: '2D', label: '01 · 2D 视觉与笔触' },
                { id: '3D', label: '02 · 3D 渲染与 PBR' },
                { id: 'SpatialAudio', label: '03 · 空间音频（已冻结）' },
              ] as const
            ).map((tab) => {
              const active = channel === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setChannel(tab.id)}
                  className={`relative pb-2 text-xs sm:text-sm font-medium transition-colors whitespace-nowrap ${
                    active
                      ? 'text-[#F4F1EA]'
                      : tab.id === 'SpatialAudio'
                      ? 'text-[#6A6762] hover:text-[#9E9992]'
                      : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                  }`}
                >
                  {tab.label}
                  {active && (
                    <span
                      aria-hidden="true"
                      style={{ backgroundColor: sigHex }}
                      className="absolute inset-x-0 bottom-0 h-[2px]"
                    />
                  )}
                </button>
              );
            })}
          </div>

          <div className="text-xs text-[#8E8A84] tabular-nums">
            已绑定{' '}
            <span className="font-mono text-[#F4F1EA]">
              {stats.totalAssets}
            </span>{' '}
            资产 ·{' '}
            <span className="text-[#7EC89B]">{stats.compliantCount} 合规</span>{' '}
            ·{' '}
            <span className="text-[#E6B85C]">{stats.warningCount} 待修</span> ·{' '}
            <span className="text-[#E57373]">{stats.violationCount} 偏离</span>{' '}
            ·{' '}
            <span className="text-[#93B4D8]">{stats.untestedCount} 待测</span>
          </div>
        </div>
      </section>

      {/* Main Split Darkroom Stage */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-start">
        <div className="lg:col-span-7 space-y-6">
          {channel === '2D' && (
            <Harness2DControls
              harness={activeHarness}
              isLocked={isLocked}
              onUpdate={handleUpdate}
            />
          )}
          {channel === '3D' && (
            <Harness3DControls
              harness={activeHarness}
              isLocked={isLocked}
              onUpdate={handleUpdate}
            />
          )}
          {channel === 'SpatialAudio' && (
            <HarnessFrozenAudioNotice harness={activeHarness} />
          )}

          {channel !== 'SpatialAudio' && (
            <HarnessToleranceControls
              harness={activeHarness}
              isLocked={isLocked}
              onUpdate={handleUpdate}
            />
          )}
        </div>

        <HarnessLookDevMonitor
          harness={activeHarness}
          channel={channel}
          sigHex={sigHex}
        />
      </section>

      <LinkedAssetsReceiptTable
        harness={activeHarness}
        linkedAssets={linkedAssets}
        onJumpToAssets={onJumpToAssets}
      />
    </div>
  );
}
