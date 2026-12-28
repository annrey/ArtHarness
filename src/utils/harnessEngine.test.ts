import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildReworkChecklist,
  bumpMinorVersion,
  computeCiede2000,
  computeHarnessStats,
  DEFAULT_COMPLIANCE_TOLERANCES,
  evaluateAssetCompliance,
  filterHarnesses,
  findClosestSwatch,
  formatHarnessRef,
  formatReworkChecklistMarkdown,
  getContrastRatio,
  getHarnessSignatureHex,
  parseHarnessRef,
  parseWorkspaceBundle,
  serializeWorkspaceBundle,
} from './harnessEngine';
import type { ProjectAsset, StyleHarness } from '../types/harness';
import { INITIAL_WORKSPACE } from '../data/seedWorkspace';

const sampleHarness: StyleHarness = {
  id: 'h-test',
  code: 'SH-01',
  name: '测试极地科幻规范',
  subtitle: '粗野主义混凝土与冷雾',
  category: '科幻概念',
  status: 'locked',
  version: 'v1.2',
  updatedAt: '2026-12-27',
  owner: '林美术',
  projectScope: '代号：北纬七十度',
  coverImage: '/src/assets/images/test.jpg',
  disciplines: ['2D', '3D'],
  artDirectionNote: '压低饱和度，以钠灯暖光作为唯一视觉引导。',
  palette: [
    {
      id: 'sw-1',
      name: '极地页岩灰',
      hex: '#3A424A',
      role: 'primary_canvas',
      proportion: 60,
      usageNote: '混凝土主体与远景雾气',
    },
    {
      id: 'sw-2',
      name: '钠灯琥珀',
      hex: '#E09F3E',
      role: 'accent_focal',
      proportion: 10,
      usageNote: '通道警示与视点引导',
    },
  ],
  rules2D: {
    lineworkStyle: '无轮廓厚涂体积光',
    brushTexture: '粗颗粒水泥干刷',
    luminanceMin: 12,
    luminanceMax: 72,
    grainIntensity: 35,
    maxColorDriftDeltaE: 18,
    forbiddenMotifs: ['高饱和霓虹紫', '纯黑阴影'],
  },
  rules3D: {
    shaderPipeline: 'ACEScg 物理 PBR',
    roughnessMin: 0.45,
    roughnessMax: 0.92,
    metallicMax: 0.4,
    textureBudget: '2K',
    lightingKeyStyle: '阴天漫射天光 + 局部点光源',
    fogDensity: 0.65,
  },
  rulesAudio: {
    spatializer: 'Wwise 3D Ambisonics',
    rt60Min: 1.4,
    rt60Max: 3.2,
    targetLufs: -18,
    lufsTolerance: 2,
    eqProfile: '暗沉电影低切',
    attenuationCurve: '对数自然衰减',
    foleyPalette: ['极地风啸', '混凝土脚步回声'],
    forbiddenAudioCues: ['明亮流行合成器'],
  },
  tolerances: { ...DEFAULT_COMPLIANCE_TOLERANCES },
  references: [],
};

test('CIEDE2000 helpers and signature swatch extraction work accurately', () => {
  assert.equal(computeCiede2000('#3A424A', '#3A424A'), 0);
  assert.ok(computeCiede2000('#000000', '#FFFFFF') >= 99);
  assert.equal(getContrastRatio('#000000', '#FFFFFF'), 21);
  assert.equal(getHarnessSignatureHex(sampleHarness), '#E09F3E');

  const closest = findClosestSwatch('#3D454D', sampleHarness.palette);
  assert.equal(closest.swatch?.name, '极地页岩灰');
  assert.ok(closest.deltaE !== null && closest.deltaE < 5);

  const missing = findClosestSwatch(undefined, sampleHarness.palette);
  assert.equal(missing.swatch, null);
  assert.equal(missing.deltaE, null);
});

test('evaluateAssetCompliance passes compliant 3D asset and catches violations', () => {
  const compliant3D: ProjectAsset = {
    id: 'a-1',
    assetCode: 'ENV-01',
    name: '观测站混凝土廊桥',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '陈建模',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/assets/env/bridge.glb',
    updatedAt: '2026-12-27',
    metrics: {
      dominantHex: '#3D454D',
      roughness: 0.72,
      metallic: 0.15,
      textureResolution: '2K',
    },
    notes: [],
  };

  const passReport = evaluateAssetCompliance(compliant3D, sampleHarness);
  assert.equal(passReport.status, 'compliant');
  assert.equal(passReport.issues.length, 0);

  const glossy3D: ProjectAsset = {
    ...compliant3D,
    id: 'a-2',
    metrics: {
      dominantHex: '#FF00AA',
      roughness: 0.12,
      metallic: 0.85,
      textureResolution: '4K',
    },
  };
  const failReport = evaluateAssetCompliance(glossy3D, sampleHarness);
  assert.equal(failReport.status, 'violation');
  assert.ok(failReport.issues.some((i) => i.channel === 'palette'));
  assert.ok(failReport.issues.some((i) => i.metricLabel === 'PBR 粗糙度'));
  assert.ok(failReport.issues.some((i) => i.metricLabel === '金属度上限'));
  assert.ok(failReport.issues.some((i) => i.metricLabel === '贴图分辨率预算'));
});

test('evaluateAssetCompliance is strictly fail-closed when metrics are missing', () => {
  const missing2DLum: ProjectAsset = {
    id: 'a-miss-2d',
    assetCode: 'C2D-01',
    name: '缺明度 2D 草图',
    projectName: '北纬七十度',
    discipline: '2D',
    assignee: '测试员',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/assets/2d/draft.png',
    updatedAt: '2026-12-28',
    metrics: {
      dominantHex: '#3A424A',
      // luminance intentionally omitted
    },
    notes: [],
  };
  const r2d = evaluateAssetCompliance(missing2DLum, sampleHarness);
  assert.equal(r2d.status, 'untested');
  assert.ok(r2d.issues.some((i) => i.severity === 'untested' && i.metricLabel === '明度区间'));

  const missingHex: ProjectAsset = {
    ...missing2DLum,
    id: 'a-miss-hex',
    metrics: {
      luminance: 40,
    },
  };
  const rHex = evaluateAssetCompliance(missingHex, sampleHarness);
  assert.equal(rHex.status, 'untested');
  assert.equal(rHex.colorDeltaE, null);
  assert.ok(rHex.issues.some((i) => i.channel === 'palette' && i.severity === 'untested'));

  const missing3D: ProjectAsset = {
    id: 'a-miss-3d',
    assetCode: 'P3D-01',
    name: '缺实测参数 3D 道具',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '测试员',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/assets/3d/prop.glb',
    updatedAt: '2026-12-28',
    metrics: {
      dominantHex: '#3A424A',
      // roughness, metallic, textureResolution intentionally omitted
    },
    notes: [],
  };
  const r3d = evaluateAssetCompliance(missing3D, sampleHarness);
  assert.equal(r3d.status, 'untested');
  assert.equal(r3d.issues.filter((i) => i.severity === 'untested').length, 3);
});

test('frozen disciplines SpatialAudio and FilmGrading always return untested', () => {
  const audioAsset: ProjectAsset = {
    id: 'a-audio',
    assetCode: 'SFX-09',
    name: '气闸室风压环境声',
    projectName: '北纬七十度',
    discipline: 'SpatialAudio',
    assignee: '周声景',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/audio/amb/airlock.wwu',
    updatedAt: '2026-12-27',
    metrics: {
      dominantHex: '#3A424A',
      rt60Seconds: 2.2,
      measuredLufs: -18.5,
      attenuationCurve: '对数自然衰减',
    },
    notes: [],
  };
  const audioReport = evaluateAssetCompliance(audioAsset, sampleHarness);
  assert.equal(audioReport.status, 'untested');
  assert.equal(audioReport.colorDeltaE, null);
  assert.equal(audioReport.issues[0].channel, 'SpatialAudio');

  const filmAsset: ProjectAsset = {
    ...audioAsset,
    id: 'a-film',
    discipline: 'FilmGrading',
    metrics: { dominantHex: '#3A424A', luminance: 40 },
  };
  const filmReport = evaluateAssetCompliance(filmAsset, sampleHarness);
  assert.equal(filmReport.status, 'untested');
  assert.equal(filmReport.issues[0].channel, 'FilmGrading');
});

test('configurable tolerances shift warning vs violation dynamically', () => {
  const asset: ProjectAsset = {
    id: 'a-tol',
    assetCode: 'TOL-01',
    name: '贴图超限与轻微偏粗材质',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '陈建模',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/assets/3d/tol.glb',
    updatedAt: '2026-12-28',
    metrics: {
      dominantHex: '#3A424A',
      roughness: 0.38, // 0.07 below roughnessMin 0.45
      metallic: 0.2,
      textureResolution: '4K', // exceeds 2K budget
    },
    notes: [],
  };

  const defaultReport = evaluateAssetCompliance(asset, sampleHarness);
  assert.equal(defaultReport.status, 'warning');

  const stricterHarness: StyleHarness = {
    ...sampleHarness,
    tolerances: {
      ...sampleHarness.tolerances,
      roughnessViolationMargin: 0.05,
      textureExceedSeverity: 'violation',
    },
  };
  const stricterReport = evaluateAssetCompliance(asset, stricterHarness);
  assert.equal(stricterReport.status, 'violation');
  assert.equal(
    stricterReport.issues.filter((i) => i.severity === 'violation').length,
    2
  );
});

test('version binding detects missing and drifted harnessRef and bumps minor version', () => {
  assert.equal(formatHarnessRef('sh-01', 'v2.4'), 'sh-01@v2.4');
  assert.deepEqual(parseHarnessRef('sh-01@v2.4'), {
    harnessId: 'sh-01',
    version: 'v2.4',
  });
  assert.equal(bumpMinorVersion('v2.4'), 'v2.5');
  assert.equal(bumpMinorVersion('0.3.0'), '0.4.0');

  const driftedAsset: ProjectAsset = {
    id: 'a-drift',
    assetCode: 'DRF-01',
    name: '旧版本绑定的合规图',
    projectName: '北纬七十度',
    discipline: '2D',
    assignee: '甲',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.1',
    filePath: '/2d/drift.png',
    updatedAt: '2026-12-28',
    metrics: { dominantHex: '#3A424A', luminance: 35 },
    notes: [],
  };
  const driftReport = evaluateAssetCompliance(driftedAsset, sampleHarness);
  assert.equal(driftReport.status, 'warning');
  assert.ok(driftReport.issues.some((i) => i.channel === 'binding'));

  const unpinnedAsset: ProjectAsset = {
    ...driftedAsset,
    harnessRef: '',
  };
  const unpinnedReport = evaluateAssetCompliance(unpinnedAsset, sampleHarness);
  assert.equal(unpinnedReport.status, 'untested');
  assert.ok(
    unpinnedReport.issues.some(
      (i) => i.channel === 'binding' && i.severity === 'untested'
    )
  );
});

test('buildReworkChecklist generates actionable readonly advice without mutating asset', () => {
  const violating: ProjectAsset = {
    id: 'a-rw',
    assetCode: 'RW-01',
    name: '高反光测试道具',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '测试员',
    harnessId: 'h-test',
    harnessRef: 'h-test@v1.2',
    filePath: '/assets/3d/shiny.glb',
    updatedAt: '2026-12-28',
    metrics: {
      dominantHex: '#FF00DD',
      roughness: 0.1,
      metallic: 0.9,
      textureResolution: '4K',
    },
    notes: [],
  };
  const snapshotBefore = JSON.stringify(violating.metrics);
  const report = evaluateAssetCompliance(violating, sampleHarness);
  assert.equal(report.status, 'violation');

  const checklist = buildReworkChecklist(violating, sampleHarness, report);
  assert.equal(checklist.items.length, report.issues.length);
  assert.equal(checklist.harnessRef, 'h-test@v1.2');
  assert.ok(checklist.readonlyNotice.length > 0);
  assert.equal(JSON.stringify(violating.metrics), snapshotBefore);

  const md = formatReworkChecklistMarkdown(checklist);
  assert.ok(md.includes('返修清单'));
  assert.ok(md.includes('RW-01'));
  assert.ok(md.includes('h-test@v1.2'));
});

test('computeHarnessStats and filterHarnesses count all 4 states accurately', () => {
  const assets: ProjectAsset[] = [
    {
      id: 'a-1',
      assetCode: 'A1',
      name: '合规概念图',
      projectName: 'P1',
      discipline: '2D',
      assignee: '甲',
      harnessId: 'h-test',
      harnessRef: 'h-test@v1.2',
      filePath: '/2d/1.png',
      updatedAt: '2026-12-27',
      metrics: { dominantHex: '#3A424A', luminance: 35 },
      notes: [],
    },
    {
      id: 'a-2',
      assetCode: 'A2',
      name: '过曝概念图',
      projectName: 'P1',
      discipline: '2D',
      assignee: '乙',
      harnessId: 'h-test',
      harnessRef: 'h-test@v1.2',
      filePath: '/2d/2.png',
      updatedAt: '2026-12-27',
      metrics: { dominantHex: '#3A424A', luminance: 95 },
      notes: [],
    },
    {
      id: 'a-3',
      assetCode: 'A3',
      name: '待测概念图',
      projectName: 'P1',
      discipline: '2D',
      assignee: '丙',
      harnessId: 'h-test',
      harnessRef: 'h-test@v1.2',
      filePath: '/2d/3.png',
      updatedAt: '2026-12-28',
      metrics: { dominantHex: '#3A424A' },
      notes: [],
    },
  ];
  const stats = computeHarnessStats(sampleHarness, assets);
  assert.equal(stats.totalAssets, 3);
  assert.equal(stats.compliantCount, 1);
  assert.equal(stats.violationCount, 1);
  assert.equal(stats.untestedCount, 1);

  assert.equal(filterHarnesses([sampleHarness], { category: '科幻概念' }).length, 1);
  assert.equal(filterHarnesses([sampleHarness], { category: '东方美学' }).length, 0);
  assert.equal(filterHarnesses([sampleHarness], { query: '极地' }).length, 1);
});

test('workspace bundle serialization migrates legacy v1 JSON cleanly', () => {
  const json = serializeWorkspaceBundle({
    harnesses: [sampleHarness],
    assets: [],
    activeHarnessId: 'h-test',
    lastSyncedAt: '2026-12-27T00:00:00Z',
  });
  const parsed = parseWorkspaceBundle(json);
  assert.equal(parsed.ok, true);
  if (parsed.ok) {
    assert.equal(parsed.harnesses.length, 1);
    assert.equal(parsed.harnesses[0].code, 'SH-01');
  }

  // Legacy v1 bundle missing tolerances and harnessRef
  const legacyHarness = { ...sampleHarness } as Partial<StyleHarness>;
  delete legacyHarness.tolerances;
  const legacyJson = JSON.stringify({
    schema: 'style-harness-bundle/v1',
    harnesses: [legacyHarness],
    assets: [
      {
        id: 'legacy-1',
        assetCode: 'LEG-01',
        name: '旧资产',
        projectName: 'P',
        discipline: '2D',
        assignee: 'A',
        harnessId: 'h-test',
        filePath: '/a.png',
        updatedAt: '2026-12-27',
        metrics: { dominantHex: '#3A424A', luminance: 40 },
        notes: [],
      },
    ],
  });
  const migrated = parseWorkspaceBundle(legacyJson);
  assert.equal(migrated.ok, true);
  if (migrated.ok) {
    assert.equal(
      migrated.harnesses[0].tolerances.colorViolationMultiplier,
      DEFAULT_COMPLIANCE_TOLERANCES.colorViolationMultiplier
    );
    assert.equal(migrated.assets[0].harnessRef, 'h-test@v1.2');
  }

  const bad = parseWorkspaceBundle('{"broken": true}');
  assert.equal(bad.ok, false);
});

test('seed workspace statuses remain intentional under CIEDE2000 and fail-closed rules', () => {
  const harnessById = new Map(INITIAL_WORKSPACE.harnesses.map((h) => [h.id, h]));
  const statusById = new Map(
    INITIAL_WORKSPACE.assets.map((a) => [
      a.id,
      evaluateAssetCompliance(a, harnessById.get(a.harnessId)).status,
    ])
  );

  // Intended compliant 2D/3D assets
  assert.equal(statusById.get('ast-01'), 'compliant');
  assert.equal(statusById.get('ast-04'), 'compliant');
  assert.equal(statusById.get('ast-07'), 'compliant');
  assert.equal(statusById.get('ast-11'), 'compliant');
  assert.equal(statusById.get('ast-12'), 'compliant');

  // Intended violation & warning 2D/3D assets (under CIEDE2000: ast-05 ΔE00=19.7 vs tol 15 / violation 20.3)
  assert.equal(statusById.get('ast-02'), 'violation');
  assert.equal(statusById.get('ast-05'), 'warning');

  // Frozen SpatialAudio & FilmGrading assets
  assert.equal(statusById.get('ast-03'), 'untested');
  assert.equal(statusById.get('ast-06'), 'untested');
  assert.equal(statusById.get('ast-08'), 'untested');
  assert.equal(statusById.get('ast-09'), 'untested');
  assert.equal(statusById.get('ast-10'), 'untested');

  // Demo fail-closed 2D asset missing luminance
  assert.equal(statusById.get('ast-13'), 'untested');
});
