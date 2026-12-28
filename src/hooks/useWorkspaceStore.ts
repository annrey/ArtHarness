import { useCallback, useEffect, useRef, useState } from 'react';
import { INITIAL_WORKSPACE } from '../data/seedWorkspace';
import type {
  ColorSwatch,
  HarnessStatus,
  InspirationReference,
  ProjectAsset,
  ReviewComment,
  StyleHarness,
  WorkspaceState,
} from '../types/harness';
import {
  bumpMinorVersion,
  formatHarnessRef,
  normalizeWorkspaceState,
} from '../utils/harnessEngine';

const STORAGE_KEY = 'art_harness_workspace_v2';
const LEGACY_STORAGE_KEY = 'style_harness_studio_workspace_v1';
const CHANNEL_NAME = 'art-harness-workspace-sync-v2';

function nowFormatted(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}

function isValidWorkspaceShape(parsed: unknown): parsed is WorkspaceState {
  if (!parsed || typeof parsed !== 'object') return false;
  const candidate = parsed as WorkspaceState;
  return (
    Array.isArray(candidate.harnesses) &&
    candidate.harnesses.length > 0 &&
    Array.isArray(candidate.assets)
  );
}

function loadInitialWorkspace(): WorkspaceState {
  try {
    const rawV2 = window.localStorage.getItem(STORAGE_KEY);
    if (rawV2) {
      const parsed = JSON.parse(rawV2);
      if (isValidWorkspaceShape(parsed)) {
        return normalizeWorkspaceState(parsed);
      }
    }

    const rawLegacy = window.localStorage.getItem(LEGACY_STORAGE_KEY);
    if (rawLegacy) {
      const parsedLegacy = JSON.parse(rawLegacy);
      if (isValidWorkspaceShape(parsedLegacy)) {
        const migrated = normalizeWorkspaceState(parsedLegacy);
        try {
          window.localStorage.setItem(STORAGE_KEY, JSON.stringify(migrated));
        } catch {
          // ignore storage quota edge cases
        }
        return migrated;
      }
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
        const incoming = event.data.payload;
        if (isValidWorkspaceShape(incoming)) {
          setWorkspace(normalizeWorkspaceState(incoming));
        }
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

  /**
   * Locked specs are strictly read-only. Updates are silently ignored if
   * status === 'locked'; users must bump version to draft or unlock explicitly.
   */
  const updateHarness = useCallback(
    (harnessId: string, updater: (h: StyleHarness) => StyleHarness) => {
      commit((prev) => ({
        ...prev,
        harnesses: prev.harnesses.map((h) => {
          if (h.id !== harnessId) return h;
          if (h.status === 'locked') return h;
          return { ...updater(h), updatedAt: nowFormatted().slice(0, 10) };
        }),
      }));
    },
    [commit]
  );

  const setHarnessStatus = useCallback(
    (harnessId: string, status: HarnessStatus) => {
      commit((prev) => ({
        ...prev,
        harnesses: prev.harnesses.map((h) =>
          h.id === harnessId
            ? { ...h, status, updatedAt: nowFormatted().slice(0, 10) }
            : h
        ),
      }));
    },
    [commit]
  );

  /**
   * Creates a new editable draft version of a locked (or review) harness.
   * Existing assets intentionally retain their old harnessRef so version drift
   * is surfaced until assets are re-verified against the new version.
   */
  const bumpHarnessVersionToDraft = useCallback(
    (harnessId: string) => {
      commit((prev) => ({
        ...prev,
        harnesses: prev.harnesses.map((h) =>
          h.id === harnessId
            ? {
                ...h,
                version: bumpMinorVersion(h.version),
                status: 'draft',
                updatedAt: nowFormatted().slice(0, 10),
              }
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
        const fallback = remaining[0];
        const fallbackId = fallback?.id ?? '';
        const fallbackRef = fallback
          ? formatHarnessRef(fallback.id, fallback.version)
          : '';
        return {
          ...prev,
          harnesses: remaining,
          activeHarnessId:
            prev.activeHarnessId === harnessId ? fallbackId : prev.activeHarnessId,
          assets: prev.assets.map((a) =>
            a.harnessId === harnessId
              ? { ...a, harnessId: fallbackId, harnessRef: fallbackRef }
              : a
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
      commit((prev) => {
        const normalized = normalizeWorkspaceState({
          harnesses,
          assets,
          activeHarnessId: harnesses[0]?.id ?? '',
          lastSyncedAt: prev.lastSyncedAt,
        });
        return {
          ...prev,
          harnesses: normalized.harnesses,
          assets: normalized.assets,
          activeHarnessId: normalized.harnesses[0]?.id ?? '',
        };
      });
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
  };
}
