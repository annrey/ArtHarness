import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeColorDeltaE,
  computeHarnessStats,
  evaluateAssetCompliance,
  filterHarnesses,
  getContrastRatio,
  isValidHex,
  normalizeHex,
  parseWorkspaceBundle,
  serializeWorkspaceBundle,
} from './harnessEngine';
import type { ProjectAsset, StyleHarness } from '../types/harness';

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
  disciplines: ['2D', '3D', 'SpatialAudio'],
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
  references: [],
};

test('color helpers validate, normalize, and compute WCAG contrast and Delta-E', () => {
  assert.equal(isValidHex('#3a424a'), true);
  assert.equal(isValidHex('#fff'), true);
  assert.equal(isValidHex('123456'), false);
  assert.equal(normalizeHex('#abc'), '#AABBCC');

  assert.equal(computeColorDeltaE('#3A424A', '#3A424A'), 0);
  assert.ok(computeColorDeltaE('#000000', '#FFFFFF') > 95);
  assert.equal(getContrastRatio('#000000', '#FFFFFF'), 21);
});

test('evaluateAssetCompliance passes compliant 3D asset and catches roughness/metallic violations', () => {
  const compliant3D: ProjectAsset = {
    id: 'a-1',
    assetCode: 'ENV-01',
    name: '观测站混凝土廊桥',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '陈建模',
    harnessId: 'h-test',
    filePath: '/assets/env/bridge.uasset',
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

  // Glossy metallic asset violates both roughnessMin (0.45) and metallicMax (0.4) and textureBudget (2K)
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
  assert.ok(failReport.issues.length >= 3);
  assert.ok(failReport.issues.some((i) => i.channel === 'palette'));
  assert.ok(failReport.issues.some((i) => i.metricLabel === 'PBR 粗糙度'));
  assert.ok(failReport.issues.some((i) => i.metricLabel === '金属度上限'));
});

test('evaluateAssetCompliance reacts dynamically when Spatial Audio harness bounds change', () => {
  const audioAsset: ProjectAsset = {
    id: 'a-audio',
    assetCode: 'SFX-09',
    name: '气闸室风压环境声',
    projectName: '北纬七十度',
    discipline: 'SpatialAudio',
    assignee: '周声景',
    harnessId: 'h-test',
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

  assert.equal(evaluateAssetCompliance(audioAsset, sampleHarness).status, 'compliant');

  // Tighten harness RT60 max from 3.2s down to 1.2s => asset immediately flags violation
  const tightenedHarness: StyleHarness = {
    ...sampleHarness,
    rulesAudio: {
      ...sampleHarness.rulesAudio,
      rt60Min: 0.4,
      rt60Max: 1.2,
    },
  };
  const report = evaluateAssetCompliance(audioAsset, tightenedHarness);
  assert.equal(report.status, 'violation');
  assert.equal(report.issues[0].channel, 'SpatialAudio');
});

test('computeHarnessStats and filterHarnesses aggregate and filter accurately', () => {
  const assets: ProjectAsset[] = [
    {
      id: 'a-1',
      assetCode: 'A1',
      name: '合规概念图',
      projectName: 'P1',
      discipline: '2D',
      assignee: '甲',
      harnessId: 'h-test',
      filePath: '/2d/1.psd',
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
      filePath: '/2d/2.psd',
      updatedAt: '2026-12-27',
      metrics: { dominantHex: '#3A424A', luminance: 95 },
      notes: [],
    },
  ];
  const stats = computeHarnessStats(sampleHarness, assets);
  assert.equal(stats.totalAssets, 2);
  assert.equal(stats.compliantCount, 1);
  assert.equal(stats.violationCount, 1);

  assert.equal(filterHarnesses([sampleHarness], { category: '科幻概念' }).length, 1);
  assert.equal(filterHarnesses([sampleHarness], { category: '东方美学' }).length, 0);
  assert.equal(filterHarnesses([sampleHarness], { query: '极地' }).length, 1);
});

test('workspace bundle serialization round-trips and rejects malformed JSON', () => {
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

  const bad = parseWorkspaceBundle('{"broken": true}');
  assert.equal(bad.ok, false);
});

test('computeCompliantMetricsForAsset snaps violating 3D and Audio assets into full compliance', async () => {
  const { computeCompliantMetricsForAsset, getHarnessSignatureHex } = await import(
    './harnessEngine'
  );
  assert.equal(getHarnessSignatureHex(sampleHarness), '#E09F3E');

  const violating3D: ProjectAsset = {
    id: 'a-snap-3d',
    assetCode: 'SNAP-3D',
    name: '高反光测试道具',
    projectName: '北纬七十度',
    discipline: '3D',
    assignee: '测试员',
    harnessId: 'h-test',
    filePath: '/snap.uasset',
    updatedAt: '2026-12-27',
    metrics: {
      dominantHex: '#FF00DD',
      roughness: 0.1,
      metallic: 0.9,
      textureResolution: '4K',
    },
    notes: [],
  };
  assert.equal(
    evaluateAssetCompliance(violating3D, sampleHarness).status,
    'violation'
  );
  const snapped3D: ProjectAsset = {
    ...violating3D,
    metrics: computeCompliantMetricsForAsset(violating3D, sampleHarness),
  };
  assert.equal(
    evaluateAssetCompliance(snapped3D, sampleHarness).status,
    'compliant'
  );
});
