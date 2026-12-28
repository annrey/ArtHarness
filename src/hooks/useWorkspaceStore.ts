import { useCallback, useEffect, useRef, useState } from 'react';
import { INITIAL_WORKSPACE } from '../data/seedWorkspace';
import type {
  ColorSwatch,
  InspirationReference,
  ProjectAsset,
  ReviewComment,
  StyleHarness,
  WorkspaceState,
} from '../types/harness';

const STORAGE_KEY = 'style_harness_studio_workspace_v1';
const CHANNEL_NAME = 'style-harness-studio-sync';

function nowFormatted(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}

function loadInitialWorkspace(): WorkspaceState {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return INITIAL_WORKSPACE;
    const parsed = JSON.parse(raw) as WorkspaceState;
    if (
      parsed &&
      Array.isArray(parsed.harnesses) &&
      parsed.harnesses.length > 0 &&
      Array.isArray(parsed.assets)
    ) {
      return parsed;
    }
    return INITIAL_WORKSPACE;
  } catch {
    return INITIAL_WORKSPACE;
  }
}

export function useWorkspaceStore() {
  const [workspace, setWorkspace] = useState<WorkspaceState>(loadInitialWorkspace);
  const channelRef = useRef<BroadcastChannel | null>(null);

  const persistAndBroadcast = useCallback((next: WorkspaceState) => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage quota edge cases
    }
    try {
      channelRef.current?.postMessage({ type: 'SYNC_STATE', payload: next });
    } catch {
      // ignore closed channel
    }
  }, []);

  useEffect(() => {
    if (typeof BroadcastChannel === 'undefined') return;
    const channel = new BroadcastChannel(CHANNEL_NAME);
    channelRef.current = channel;
    channel.onmessage = (event) => {
      if (event.data?.type === 'SYNC_STATE' && event.data.payload) {
        setWorkspace(event.data.payload as WorkspaceState);
      }
    };
    return () => {
      channel.close();
      channelRef.current = null;
    };
  }, []);

  const commit = useCallback(
    (updater: (prev: WorkspaceState) => WorkspaceState) => {
      setWorkspace((prev) => {
        const next = {
          ...updater(prev),
          lastSyncedAt: nowFormatted(),
        };
        persistAndBroadcast(next);
        return next;
      });
    },
    [persistAndBroadcast]
  );

  const setActiveHarnessId = useCallback(
    (id: string) => {
      commit((prev) => ({ ...prev, activeHarnessId: id }));
    },
    [commit]
  );

  const createHarness = useCallback(
    (harness: StyleHarness) => {
      commit((prev) => ({
        ...prev,
        harnesses: [harness, ...prev.harnesses],
        activeHarnessId: harness.id,
      }));
    },
    [commit]
  );

  const updateHarness = useCallback(
    (harnessId: string, updater: (h: StyleHarness) => StyleHarness) => {
      commit((prev) => ({
        ...prev,
        harnesses: prev.harnesses.map((h) =>
          h.id === harnessId
            ? { ...updater(h), updatedAt: nowFormatted().slice(0, 10) }
            : h
        ),
      }));
    },
    [commit]
  );

  const deleteHarness = useCallback(
    (harnessId: string) => {
      commit((prev) => {
        const remaining = prev.harnesses.filter((h) => h.id !== harnessId);
        const fallbackId = remaining[0]?.id ?? '';
        return {
          ...prev,
          harnesses: remaining,
          activeHarnessId:
            prev.activeHarnessId === harnessId ? fallbackId : prev.activeHarnessId,
          assets: prev.assets.map((a) =>
            a.harnessId === harnessId ? { ...a, harnessId: fallbackId } : a
          ),
        };
      });
    },
    [commit]
  );

  const addReferenceToHarness = useCallback(
    (harnessId: string, refItem: InspirationReference) => {
      updateHarness(harnessId, (h) => ({
        ...h,
        references: [refItem, ...h.references],
      }));
    },
    [updateHarness]
  );

  const updateSwatch = useCallback(
    (harnessId: string, swatchId: string, patch: Partial<ColorSwatch>) => {
      updateHarness(harnessId, (h) => ({
        ...h,
        palette: h.palette.map((sw) =>
          sw.id === swatchId ? { ...sw, ...patch } : sw
        ),
      }));
    },
    [updateHarness]
  );

  const addSwatch = useCallback(
    (harnessId: string, swatch: ColorSwatch) => {
      updateHarness(harnessId, (h) => ({
        ...h,
        palette: [...h.palette, swatch],
      }));
    },
    [updateHarness]
  );

  const removeSwatch = useCallback(
    (harnessId: string, swatchId: string) => {
      updateHarness(harnessId, (h) => ({
        ...h,
        palette:
          h.palette.length > 1
            ? h.palette.filter((sw) => sw.id !== swatchId)
            : h.palette,
      }));
    },
    [updateHarness]
  );

  const createAsset = useCallback(
    (asset: ProjectAsset) => {
      commit((prev) => ({
        ...prev,
        assets: [asset, ...prev.assets],
      }));
    },
    [commit]
  );

  const updateAsset = useCallback(
    (assetId: string, updater: (a: ProjectAsset) => ProjectAsset) => {
      commit((prev) => ({
        ...prev,
        assets: prev.assets.map((a) =>
          a.id === assetId ? { ...updater(a), updatedAt: nowFormatted() } : a
        ),
      }));
    },
    [commit]
  );

  const deleteAsset = useCallback(
    (assetId: string) => {
      commit((prev) => ({
        ...prev,
        assets: prev.assets.filter((a) => a.id !== assetId),
      }));
    },
    [commit]
  );

  const addAssetComment = useCallback(
    (assetId: string, comment: ReviewComment) => {
      updateAsset(assetId, (a) => ({
        ...a,
        notes: [comment, ...a.notes],
      }));
    },
    [updateAsset]
  );

  const replaceWorkspaceData = useCallback(
    (harnesses: StyleHarness[], assets: ProjectAsset[]) => {
      commit((prev) => ({
        ...prev,
        harnesses,
        assets,
        activeHarnessId: harnesses[0]?.id ?? '',
      }));
    },
    [commit]
  );

  const resetToDemo = useCallback(() => {
    const fresh = { ...INITIAL_WORKSPACE, lastSyncedAt: nowFormatted() };
    setWorkspace(fresh);
    persistAndBroadcast(fresh);
  }, [persistAndBroadcast]);

  return {
    workspace,
    setActiveHarnessId,
    createHarness,
    updateHarness,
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
  };
}
