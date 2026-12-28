import { RotateCcw } from 'lucide-react';
import { useMemo, useState } from 'react';
import { ArtReferenceView } from './components/ArtReferenceView';
import { ColorPaletteView } from './components/ColorPaletteView';
import { CreateHarnessModal } from './components/CreateHarnessModal';
import { HarnessEditorView } from './components/HarnessEditorView';
import { InspirationBoardView } from './components/InspirationBoardView';
import { ProjectAssetsView } from './components/ProjectAssetsView';
import { TopBar, type WorkspaceTab } from './components/TopBar';
import { useWorkspaceStore } from './hooks/useWorkspaceStore';
import {
  getHarnessSignatureHex,
  parseWorkspaceBundle,
  serializeWorkspaceBundle,
} from './utils/harnessEngine';

export default function App() {
  const {
    workspace,
    setActiveHarnessId,
    createHarness,
    updateHarness,
    setHarnessStatus,
    bumpHarnessVersionToDraft,
    deleteHarness,
    addReferenceToHarness,
    updateSwatch,
    addSwatch,
    removeSwatch,
    createAsset,
    updateAsset,
    deleteAsset,
    addAssetComment,
    replaceWorkspaceData,
    resetToDemo,
  } = useWorkspaceStore();

  const [activeTab, setActiveTab] = useState<WorkspaceTab>('board');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [assetHarnessFilter, setAssetHarnessFilter] = useState<string>('全部');

  const activeHarness = useMemo(
    () =>
      workspace.harnesses.find((h) => h.id === workspace.activeHarnessId) ??
      workspace.harnesses[0],
    [workspace.harnesses, workspace.activeHarnessId]
  );

  const signatureAccent = useMemo(
    () => getHarnessSignatureHex(activeHarness),
    [activeHarness]
  );

  const handleInspectInEditor = (harnessId: string) => {
    setActiveHarnessId(harnessId);
    setActiveTab('harness');
  };

  const handleInspectAssets = (harnessId: string) => {
    setAssetHarnessFilter(harnessId);
    setActiveTab('assets');
  };

  const handleExportBundle = () => {
    const json = serializeWorkspaceBundle(workspace);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `art-harness-workspace-${new Date()
      .toISOString()
      .slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportBundle = (jsonText: string) => {
    const parsed = parseWorkspaceBundle(jsonText);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }
    replaceWorkspaceData(parsed.harnesses, parsed.assets);
    return { ok: true };
  };

  return (
    <div className="relative min-h-screen flex flex-col bg-[#0A0A0B] text-[#F4F1EA] overflow-x-clip">
      {/* Subtle Chameleon Darkroom Atmosphere Driven by Active Artwork Pigment */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-[520px] transition-all duration-700"
        style={{
          background: `radial-gradient(ellipse 68% 58% at 50% -12%, ${signatureAccent}20 0%, transparent 72%)`,
        }}
      />

      <TopBar
        activeTab={activeTab}
        accentHex={signatureAccent}
        onSelectTab={(tab) => {
          if (tab !== 'assets') {
            setAssetHarnessFilter('全部');
          }
          setActiveTab(tab);
        }}
        onOpenCreateModal={() => setShowCreateModal(true)}
      />

      <main className="relative z-10 flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        {activeTab === 'board' && (
          <InspirationBoardView
            harnesses={workspace.harnesses}
            assets={workspace.assets}
            activeHarnessId={workspace.activeHarnessId}
            onSelectActiveHarness={setActiveHarnessId}
            onInspectInEditor={handleInspectInEditor}
            onInspectAssets={handleInspectAssets}
            onAddReference={addReferenceToHarness}
            onExportBundle={handleExportBundle}
            onImportBundle={handleImportBundle}
            onOpenCreateModal={() => setShowCreateModal(true)}
          />
        )}

        {activeTab === 'harness' && (
          <HarnessEditorView
            harnesses={workspace.harnesses}
            assets={workspace.assets}
            activeHarnessId={workspace.activeHarnessId}
            onSelectHarness={setActiveHarnessId}
            onUpdateHarness={updateHarness}
            onSetHarnessStatus={setHarnessStatus}
            onBumpVersionToDraft={bumpHarnessVersionToDraft}
            onDeleteHarness={deleteHarness}
            onJumpToAssets={handleInspectAssets}
          />
        )}

        {activeTab === 'palettes' && (
          <ColorPaletteView
            harnesses={workspace.harnesses}
            activeHarnessId={workspace.activeHarnessId}
            onSelectHarness={setActiveHarnessId}
            onUpdateSwatch={updateSwatch}
            onAddSwatch={addSwatch}
            onRemoveSwatch={removeSwatch}
            onBumpVersionToDraft={bumpHarnessVersionToDraft}
          />
        )}

        {activeTab === 'references' && <ArtReferenceView />}

        {activeTab === 'assets' && (
          <ProjectAssetsView
            harnesses={workspace.harnesses}
            assets={workspace.assets}
            initialHarnessFilter={assetHarnessFilter}
            onClearHarnessFilter={() => setAssetHarnessFilter('全部')}
            onCreateAsset={createAsset}
            onUpdateAsset={updateAsset}
            onDeleteAsset={deleteAsset}
            onAddComment={addAssetComment}
            onJumpToHarness={handleInspectInEditor}
          />
        )}
      </main>

      <footer className="relative z-10 border-t border-[#1E1D22] py-6">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#7C7872]">
          <span>
            ArtHarness · 游戏优先的 2D / 3D 美术风格约束与资产门禁（P0–P4 完整管线 · 空间音频与影视调色已冻结）
          </span>
          <button
            type="button"
            onClick={resetToDemo}
            className="inline-flex items-center gap-1.5 text-[#9E9992] hover:text-[#F4F1EA] transition-colors whitespace-nowrap"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>恢复默认示例库</span>
          </button>
        </div>
      </footer>

      {showCreateModal && (
        <CreateHarnessModal
          existingCount={workspace.harnesses.length}
          onClose={() => setShowCreateModal(false)}
          onCreate={(created) => {
            createHarness(created);
            setActiveTab('board');
          }}
        />
      )}
    </div>
  );
}
