import type {
  ColorSwatch,
  ComplianceIssue,
  ComplianceReport,
  ComplianceSeverity,
  ComplianceToleranceConfig,
  DisciplineType,
  ProjectAsset,
  ReworkChecklist,
  ReworkItem,
  StyleCategory,
  StyleHarness,
  WorkspaceState,
} from '../types/harness';
import {
  computeCiede2000,
  computeCiede2000FromLab,
  hexToLab,
  hexToRgb,
  isValidHex,
  normalizeHex,
  rgbToLab,
} from './colorScience';

export {
  computeCiede2000,
  computeCiede2000FromLab,
  hexToLab,
  hexToRgb,
  isValidHex,
  normalizeHex,
  rgbToLab,
};

export const ACTIVE_DISCIPLINES: readonly DisciplineType[] = ['2D', '3D'];
export const FROZEN_DISCIPLINES: readonly DisciplineType[] = [
  'SpatialAudio',
  'FilmGrading',
];

export const DEFAULT_COMPLIANCE_TOLERANCES: ComplianceToleranceConfig = {
  colorViolationMultiplier: 1.35,
  luminanceViolationMargin: 10,
  roughnessViolationMargin: 0.12,
  metallicViolationMargin: 0.15,
  textureExceedSeverity: 'warning',
};

const TEXTURE_RANK: Record<'512px' | '1K' | '2K' | '4K', number> = {
  '512px': 1,
  '1K': 2,
  '2K': 3,
  '4K': 4,
};

export function isDisciplineFrozen(d: DisciplineType): boolean {
  return FROZEN_DISCIPLINES.includes(d);
}

export function formatHarnessRef(harnessId: string, version: string): string {
  const id = harnessId.trim();
  const ver = version.trim();
  if (!id) return '';
  return ver ? `${id}@${ver}` : id;
}

export function parseHarnessRef(
  ref: string | undefined
): { harnessId: string; version: string } | null {
  if (!ref || typeof ref !== 'string') return null;
  const trimmed = ref.trim();
  const atIndex = trimmed.lastIndexOf('@');
  if (atIndex <= 0 || atIndex === trimmed.length - 1) return null;
  return {
    harnessId: trimmed.slice(0, atIndex),
    version: trimmed.slice(atIndex + 1),
  };
}

/**
 * Increments a semantic or studio minor version string:
 * e.g. "v2.4" -> "v2.5", "0.3.0" -> "0.4.0", fallback appends ".1".
 */
export function bumpMinorVersion(version: string): string {
  const trimmed = version.trim();
  const semver = /^(v?)(\d+)\.(\d+)\.(\d+)$/.exec(trimmed);
  if (semver) {
    return `${semver[1]}${semver[2]}.${Number(semver[3]) + 1}.0`;
  }
  const majorMinor = /^(v?)(\d+)\.(\d+)$/.exec(trimmed);
  if (majorMinor) {
    return `${majorMinor[1]}${majorMinor[2]}.${Number(majorMinor[3]) + 1}`;
  }
  return trimmed ? `${trimmed}.1` : 'v1.0';
}

export function normalizeWorkspaceState(raw: WorkspaceState): WorkspaceState {
  const harnesses: StyleHarness[] = raw.harnesses.map((h) => ({
    ...h,
    tolerances: {
      ...DEFAULT_COMPLIANCE_TOLERANCES,
      ...(h.tolerances ?? {}),
    },
  }));
  const harnessById = new Map(harnesses.map((h) => [h.id, h]));

  const assets: ProjectAsset[] = raw.assets.map((a) => {
    const matched = harnessById.get(a.harnessId);
    const hasRef = typeof a.harnessRef === 'string' && a.harnessRef.trim().length > 0;
    const harnessRef = hasRef
      ? a.harnessRef.trim()
      : matched
      ? formatHarnessRef(matched.id, matched.version)
      : '';
    return {
      ...a,
      harnessRef,
    };
  });

  return {
    ...raw,
    harnesses,
    assets,
  };
}

/**
 * Relative luminance per WCAG 2.1 (0..1)
 */
export function rgbToRelativeLuminance(r: number, g: number, b: number): number {
  const toLinear = (c: number) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
}

export function hexToPerceivedLuminancePercent(hex: string): number {
  const { r, g, b } = hexToRgb(hex);
  const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return Math.round(lum * 100);
}

export function getContrastRatio(hexA: string, hexB: string): number {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  const l1 = rgbToRelativeLuminance(a.r, a.g, a.b);
  const l2 = rgbToRelativeLuminance(b.r, b.g, b.b);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return Number(((lighter + 0.05) / (darker + 0.05)).toFixed(2));
}

export function findClosestSwatch(
  targetHex: string | undefined,
  palette: ColorSwatch[]
): { swatch: ColorSwatch | null; deltaE: number | null } {
  if (!targetHex || !isValidHex(targetHex) || palette.length === 0) {
    return { swatch: null, deltaE: null };
  }
  let best = palette[0];
  let bestDist = computeCiede2000(targetHex, best.hex);
  for (let i = 1; i < palette.length; i++) {
    const dist = computeCiede2000(targetHex, palette[i].hex);
    if (dist < bestDist) {
      bestDist = dist;
      best = palette[i];
    }
  }
  return { swatch: best, deltaE: bestDist };
}

/**
 * Evaluates a linked Project Asset against its bound Style Harness constraints
 * using strict Fail-Closed semantics: missing metrics produce "untested",
 * frozen disciplines (SpatialAudio / FilmGrading) never auto-pass, and
 * version drift between asset.harnessRef and harness@version is surfaced.
 */
export function evaluateAssetCompliance(
  asset: ProjectAsset,
  harness: StyleHarness | undefined
): ComplianceReport {
  // 1. Frozen disciplines (P0 scope: focus on Game 2D/3D)
  if (isDisciplineFrozen(asset.discipline)) {
    const frozenLabel = formatDisciplineLabel(asset.discipline);
    return {
      status: 'untested',
      closestSwatchName: '通道已冻结',
      closestSwatchHex: '#000000',
      colorDeltaE: null,
      issues: [
        {
          channel: asset.discipline,
          severity: 'untested',
          metricLabel: '远期规划（已冻结）',
          actualValue: '未启用自动校验',
          expectedRange: 'P0 聚焦游戏 2D / 3D 主线',
          message: `「${frozenLabel}」通道在 P0 阶段已冻结，暂不参与合规放行判断，仅保留历史记录供查阅。`,
        },
      ],
    };
  }

  // 2. Unbound harness
  if (!harness) {
    return {
      status: 'violation',
      closestSwatchName: '未关联色板',
      closestSwatchHex: '#000000',
      colorDeltaE: null,
      issues: [
        {
          channel: 'binding',
          severity: 'violation',
          metricLabel: '关联规范',
          actualValue: '缺失',
          expectedRange: '需绑定有效风格规范',
          message: '该资产尚未关联任何风格 Harness 规范。',
        },
      ],
    };
  }

  const issues: ComplianceIssue[] = [];
  const tol: ComplianceToleranceConfig = {
    ...DEFAULT_COMPLIANCE_TOLERANCES,
    ...(harness.tolerances ?? {}),
  };

  // 3. Version binding check (harnessRef)
  const expectedRef = formatHarnessRef(harness.id, harness.version);
  if (!asset.harnessRef || !asset.harnessRef.trim()) {
    issues.push({
      channel: 'binding',
      severity: 'untested',
      metricLabel: '规范版本绑定',
      actualValue: '未固定版本',
      expectedRange: expectedRef,
      message: `该资产未固定规范版本引用（harnessRef），无法复现历史判定；当前目标版本为 ${expectedRef}。`,
    });
  } else if (asset.harnessRef.trim() !== expectedRef) {
    issues.push({
      channel: 'binding',
      severity: 'warning',
      metricLabel: '规范版本漂移',
      actualValue: asset.harnessRef.trim(),
      expectedRange: expectedRef,
      message: `资产绑定版本（${asset.harnessRef.trim()}）与当前规范版本（${expectedRef}）不一致，需按新版本复测后重新绑定。`,
    });
  }

  // 4. Color Palette CIEDE2000 Check (2D & 3D)
  const { swatch, deltaE } = findClosestSwatch(
    asset.metrics.dominantHex,
    harness.palette
  );
  const tolerance = harness.rules2D.maxColorDriftDeltaE;

  if (deltaE === null) {
    issues.push({
      channel: 'palette',
      severity: 'untested',
      metricLabel: '色板偏差 ΔE00',
      actualValue: '未检测',
      expectedRange: `≤ ${tolerance}`,
      message:
        harness.palette.length === 0
          ? '当前规范色板为空，无法执行 CIEDE2000 色差校验。'
          : '缺少有效的主色 HEX 采样数据，按 Fail-Closed 原则标记为待测。',
    });
  } else {
    const violationThreshold = Number(
      (tolerance * tol.colorViolationMultiplier).toFixed(1)
    );
    if (deltaE > violationThreshold) {
      issues.push({
        channel: 'palette',
        severity: 'violation',
        metricLabel: '色板偏差 ΔE00',
        actualValue: `ΔE00 ${deltaE}`,
        expectedRange: `≤ ${tolerance}`,
        message: `主色 ${normalizeHex(asset.metrics.dominantHex!)} 偏离规范色板（最近色 ${swatch?.name ?? '-'}，CIEDE2000 ΔE00=${deltaE}，超违规阈值 ${violationThreshold}）。`,
      });
    } else if (deltaE > tolerance) {
      issues.push({
        channel: 'palette',
        severity: 'warning',
        metricLabel: '色板偏差 ΔE00',
        actualValue: `ΔE00 ${deltaE}`,
        expectedRange: `≤ ${tolerance}`,
        message: `主色 ${normalizeHex(asset.metrics.dominantHex!)} 接近色板容差边界（CIEDE2000 ΔE00=${deltaE}，建议 ≤ ${tolerance}）。`,
      });
    }
  }

  // 5. 2D Visual Luminance Bounds Check (strict fail-closed, no fallback estimate)
  if (asset.discipline === '2D') {
    const { luminanceMin, luminanceMax } = harness.rules2D;
    const lum = asset.metrics.luminance;
    if (typeof lum !== 'number' || Number.isNaN(lum) || !Number.isFinite(lum)) {
      issues.push({
        channel: '2D',
        severity: 'untested',
        metricLabel: '明度区间',
        actualValue: '未检测',
        expectedRange: `${luminanceMin}% – ${luminanceMax}%`,
        message: '缺少画面明度实测值，禁止以主色估算替代，已标记为待测。',
      });
    } else if (lum < luminanceMin || lum > luminanceMax) {
      const distance =
        lum < luminanceMin ? luminanceMin - lum : lum - luminanceMax;
      issues.push({
        channel: '2D',
        severity: distance > tol.luminanceViolationMargin ? 'violation' : 'warning',
        metricLabel: '明度区间',
        actualValue: `${lum}%`,
        expectedRange: `${luminanceMin}% – ${luminanceMax}%`,
        message: `画面明度 ${lum}% 超出规范约束区间（${luminanceMin}% – ${luminanceMax}%）。`,
      });
    }
  }

  // 6. 3D PBR Roughness, Metallic & Texture Budget Check (strict fail-closed)
  if (asset.discipline === '3D') {
    const { roughnessMin, roughnessMax, metallicMax, textureBudget } =
      harness.rules3D;

    const r = asset.metrics.roughness;
    if (typeof r !== 'number' || Number.isNaN(r) || !Number.isFinite(r)) {
      issues.push({
        channel: '3D',
        severity: 'untested',
        metricLabel: 'PBR 粗糙度',
        actualValue: '未检测',
        expectedRange: `${roughnessMin.toFixed(2)} – ${roughnessMax.toFixed(2)}`,
        message: '缺少材质粗糙度实测值，已标记为待测。',
      });
    } else if (r < roughnessMin || r > roughnessMax) {
      const diff = r < roughnessMin ? roughnessMin - r : r - roughnessMax;
      issues.push({
        channel: '3D',
        severity: diff > tol.roughnessViolationMargin ? 'violation' : 'warning',
        metricLabel: 'PBR 粗糙度',
        actualValue: r.toFixed(2),
        expectedRange: `${roughnessMin.toFixed(2)} – ${roughnessMax.toFixed(2)}`,
        message: `材质粗糙度 ${r.toFixed(2)} 偏离 3D 规范区间（${roughnessMin.toFixed(2)} – ${roughnessMax.toFixed(2)}）。`,
      });
    }

    const m = asset.metrics.metallic;
    if (typeof m !== 'number' || Number.isNaN(m) || !Number.isFinite(m)) {
      issues.push({
        channel: '3D',
        severity: 'untested',
        metricLabel: '金属度上限',
        actualValue: '未检测',
        expectedRange: `≤ ${metallicMax.toFixed(2)}`,
        message: '缺少材质金属度实测值，已标记为待测。',
      });
    } else if (m > metallicMax) {
      issues.push({
        channel: '3D',
        severity:
          m - metallicMax > tol.metallicViolationMargin ? 'violation' : 'warning',
        metricLabel: '金属度上限',
        actualValue: m.toFixed(2),
        expectedRange: `≤ ${metallicMax.toFixed(2)}`,
        message: `材质金属度 ${m.toFixed(2)} 超过规范上限 ${metallicMax.toFixed(2)}。`,
      });
    }

    const texRes = asset.metrics.textureResolution;
    if (!texRes) {
      issues.push({
        channel: '3D',
        severity: 'untested',
        metricLabel: '贴图分辨率预算',
        actualValue: '未检测',
        expectedRange: `≤ ${textureBudget}`,
        message: '缺少贴图分辨率记录，已标记为待测。',
      });
    } else {
      const actualRank = TEXTURE_RANK[texRes];
      const maxRank = TEXTURE_RANK[textureBudget];
      if (actualRank > maxRank) {
        issues.push({
          channel: '3D',
          severity: tol.textureExceedSeverity,
          metricLabel: '贴图分辨率预算',
          actualValue: texRes,
          expectedRange: `≤ ${textureBudget}`,
          message: `贴图分辨率 ${texRes} 超出项目预算上限 ${textureBudget}。`,
        });
      }
    }
  }

  // Fail-closed status precedence: violation > untested > warning > compliant
  let status: ComplianceSeverity = 'compliant';
  if (issues.some((i) => i.severity === 'violation')) {
    status = 'violation';
  } else if (issues.some((i) => i.severity === 'untested')) {
    status = 'untested';
  } else if (issues.some((i) => i.severity === 'warning')) {
    status = 'warning';
  }

  return {
    status,
    closestSwatchName: swatch?.name ?? '无',
    closestSwatchHex: swatch?.hex ?? '#000000',
    colorDeltaE: deltaE,
    issues,
  };
}

export interface HarnessComplianceStats {
  totalAssets: number;
  compliantCount: number;
  warningCount: number;
  violationCount: number;
  untestedCount: number;
}

export function computeHarnessStats(
  harness: StyleHarness,
  assets: ProjectAsset[]
): HarnessComplianceStats {
  const linked = assets.filter((a) => a.harnessId === harness.id);
  let compliantCount = 0;
  let warningCount = 0;
  let violationCount = 0;
  let untestedCount = 0;

  for (const asset of linked) {
    const report = evaluateAssetCompliance(asset, harness);
    if (report.status === 'compliant') compliantCount++;
    else if (report.status === 'warning') warningCount++;
    else if (report.status === 'untested') untestedCount++;
    else violationCount++;
  }

  return {
    totalAssets: linked.length,
    compliantCount,
    warningCount,
    violationCount,
    untestedCount,
  };
}

function buildActionHint(
  issue: ComplianceIssue,
  harness: StyleHarness | undefined
): string {
  if (issue.channel === 'SpatialAudio' || issue.channel === 'FilmGrading') {
    return '该通道在 P0 阶段已冻结，暂无需返修；如需评估请等待远期规划重启。';
  }
  if (issue.channel === 'binding') {
    return issue.severity === 'violation'
      ? '请先为该资产绑定有效的风格规范，再重新执行检查。'
      : '请确认源资产是否符合新版本规范约束，复测无误后再更新 harnessRef 版本绑定。';
  }
  if (issue.severity === 'untested') {
    return `请补充「${issue.metricLabel}」的真实采样或待 P1 接入自动提取器后重跑校验，切勿手工填入占位合规值。`;
  }
  if (issue.channel === 'palette') {
    const swatches =
      harness?.palette
        .slice(0, 3)
        .map((s) => `${s.name}(${s.hex})`)
        .join(' / ') ?? '';
    return `请在源美术文件（PSD/Blender/生成工作流）中调整主色相与饱和度，向规范色板靠拢${swatches ? `（参考：${swatches}）` : ''}，重新导出后复测。`;
  }
  if (issue.channel === '2D') {
    return `请在源图或渲染合成阶段调整曝光与明暗层次至 ${issue.expectedRange} 区间内，禁止仅修改台账数值。`;
  }
  if (issue.metricLabel === 'PBR 粗糙度') {
    return `请在材质节点/贴图（Roughness Map）中将粗糙度重映射至 ${issue.expectedRange}，重新导出后再复测。`;
  }
  if (issue.metricLabel === '金属度上限') {
    return `请检查 Metallic 贴图与非金属区域遮罩，将其压回 ${issue.expectedRange} 以内后重新导出。`;
  }
  if (issue.metricLabel === '贴图分辨率预算') {
    return `请将贴图导出尺寸降至 ${issue.expectedRange} 以满足项目性能与显存预算。`;
  }
  return `请依据规范范围（${issue.expectedRange}）修改源资产文件并重新校验。`;
}

/**
 * Pure read-only rework checklist generator. Never mutates asset metrics or verdict.
 */
export function buildReworkChecklist(
  asset: ProjectAsset,
  harness: StyleHarness | undefined,
  report: ComplianceReport
): ReworkChecklist {
  const items: ReworkItem[] = report.issues.map((issue) => ({
    channel: issue.channel,
    severity: issue.severity,
    metricLabel: issue.metricLabel,
    actualValue: issue.actualValue,
    expectedRange: issue.expectedRange,
    actionHint: buildActionHint(issue, harness),
  }));

  return {
    assetId: asset.id,
    assetCode: asset.assetCode,
    assetName: asset.name,
    filePath: asset.filePath,
    harnessRef:
      asset.harnessRef ||
      (harness ? formatHarnessRef(harness.id, harness.version) : '未绑定'),
    status: report.status,
    generatedAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
    items,
    readonlyNotice:
      '本清单仅生成只读返修建议，不会修改资产实测指标或将判定结果改为合规。源文件修正完成后请重新校验。',
  };
}

export function formatReworkChecklistMarkdown(
  checklist: ReworkChecklist
): string {
  const severityLabel = (s: ReworkItem['severity']) =>
    s === 'violation' ? '偏离' : s === 'untested' ? '待测' : '待修';

  const lines = [
    `# 返修清单：${checklist.assetName} (\`${checklist.assetCode}\`)`,
    '',
    `- **源文件**：\`${checklist.filePath}\``,
    `- **绑定规范**：\`${checklist.harnessRef}\``,
    `- **当前判定**：${formatComplianceStatusLabel(checklist.status)}`,
    `- **生成时间**：${checklist.generatedAt}`,
    '',
    `## 待处理项（${checklist.items.length}）`,
    '',
    ...checklist.items.map(
      (item, idx) =>
        `${idx + 1}. **[${severityLabel(item.severity)}] ${item.metricLabel}**（实测 \`${item.actualValue}\` / 规范 \`${item.expectedRange}\`）\n   - 建议：${item.actionHint}`
    ),
    '',
    `> ${checklist.readonlyNotice}`,
  ];
  return lines.join('\n');
}

export function filterHarnesses(
  harnesses: StyleHarness[],
  options: {
    category?: StyleCategory | '全部';
    discipline?: DisciplineType | '全部';
    query?: string;
  }
): StyleHarness[] {
  const q = (options.query ?? '').trim().toLowerCase();
  return harnesses.filter((h) => {
    if (options.category && options.category !== '全部' && h.category !== options.category) {
      return false;
    }
    if (
      options.discipline &&
      options.discipline !== '全部' &&
      !h.disciplines.includes(options.discipline)
    ) {
      return false;
    }
    if (q) {
      const haystack = [
        h.name,
        h.subtitle,
        h.code,
        h.category,
        h.projectScope,
        h.artDirectionNote,
        h.rules2D.lineworkStyle,
        h.rules3D.shaderPipeline,
      ]
        .join(' ')
        .toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });
}

export function formatHarnessAsMarkdown(
  harness: StyleHarness,
  linkedAssets: ProjectAsset[]
): string {
  const tol = {
    ...DEFAULT_COMPLIANCE_TOLERANCES,
    ...(harness.tolerances ?? {}),
  };

  const swatchLines = harness.palette
    .map((s) => {
      const lab = hexToLab(s.hex);
      return `- **${s.name}** (\`${s.hex}\`, Lab ${lab.L.toFixed(1)}/${lab.a.toFixed(1)}/${lab.b.toFixed(1)}, ${s.proportion}%) — ${s.usageNote}`;
    })
    .join('\n');

  const assetLines =
    linkedAssets.length === 0
      ? '- 暂无关联资产'
      : linkedAssets
          .map((a) => {
            const report = evaluateAssetCompliance(a, harness);
            const label = formatComplianceStatusLabel(report.status);
            return `- [${label}] \`${a.assetCode}\` ${a.name} (${a.discipline}, 绑定: \`${a.harnessRef || '未固定'}\`, 负责人: ${a.assignee})`;
          })
          .join('\n');

  return [
    `# ${harness.name} (${harness.code} · ${harness.version})`,
    `> ${harness.subtitle}`,
    '',
    `- **分类**: ${harness.category}`,
    `- **状态**: ${formatStatusLabel(harness.status)}`,
    `- **适用管线**: ${harness.disciplines.join(' / ')}`,
    `- **适用项目**: ${harness.projectScope}`,
    `- **美术指导**: ${harness.owner}`,
    '',
    `## 配色方案 (CIE Lab / 60-30-10)`,
    swatchLines,
    '',
    `## 2D 视觉约束`,
    `- 线条风格: ${harness.rules2D.lineworkStyle}`,
    `- 笔触质感: ${harness.rules2D.brushTexture}`,
    `- 明度区间: ${harness.rules2D.luminanceMin}% – ${harness.rules2D.luminanceMax}%`,
    `- 颗粒度: ${harness.rules2D.grainIntensity}%`,
    `- 最大色板偏差容差: CIEDE2000 ΔE00 ≤ ${harness.rules2D.maxColorDriftDeltaE}`,
    `- 禁用表现: ${harness.rules2D.forbiddenMotifs.join('、') || '无'}`,
    '',
    `## 3D 渲染与材质约束`,
    `- 着色管线: ${harness.rules3D.shaderPipeline}`,
    `- 粗糙度范围: ${harness.rules3D.roughnessMin} – ${harness.rules3D.roughnessMax}`,
    `- 金属度上限: ${harness.rules3D.metallicMax}`,
    `- 贴图分辨率预算: ${harness.rules3D.textureBudget}`,
    `- 布光基调: ${harness.rules3D.lightingKeyStyle}`,
    '',
    `## 容差与分级阈值`,
    `- 色差违规倍率: ${tol.colorViolationMultiplier}x（超出即判 violation）`,
    `- 明度违规余量: ±${tol.luminanceViolationMargin}%`,
    `- 粗糙度违规余量: ±${tol.roughnessViolationMargin}`,
    `- 金属度违规余量: ±${tol.metallicViolationMargin}`,
    `- 贴图超限级别: ${tol.textureExceedSeverity}`,
    '',
    `## 空间音频与声景约束 [已冻结 · 远期规划]`,
    `- 该通道在 P0 阶段已冻结，暂不参与自动校验与合规放行。`,
    '',
    `## 已关联项目资产 (${linkedAssets.length})`,
    assetLines,
  ].join('\n');
}

export function serializeWorkspaceBundle(state: WorkspaceState): string {
  return JSON.stringify(
    {
      schema: 'art-harness-bundle/v2',
      exportedAt: new Date().toISOString(),
      harnesses: state.harnesses,
      assets: state.assets,
    },
    null,
    2
  );
}

export function parseWorkspaceBundle(
  rawJson: string
): { ok: true; harnesses: StyleHarness[]; assets: ProjectAsset[] } | { ok: false; error: string } {
  try {
    const parsed = JSON.parse(rawJson) as Record<string, unknown>;
    if (
      !parsed ||
      typeof parsed !== 'object' ||
      !Array.isArray(parsed.harnesses) ||
      !Array.isArray(parsed.assets)
    ) {
      return { ok: false, error: 'JSON 结构缺少 harnesses 或 assets 数组。' };
    }
    if (parsed.harnesses.length === 0) {
      return { ok: false, error: '导入的规范包至少需要包含一套风格规范。' };
    }
    const validHarnesses = (parsed.harnesses as StyleHarness[]).every(
      (h) =>
        typeof h?.id === 'string' &&
        typeof h?.name === 'string' &&
        Array.isArray(h?.palette) &&
        h?.rules2D &&
        h?.rules3D
    );
    if (!validHarnesses) {
      return { ok: false, error: '规范条目缺少必要的 2D/3D 字段。' };
    }
    const normalized = normalizeWorkspaceState({
      harnesses: parsed.harnesses as StyleHarness[],
      assets: parsed.assets as ProjectAsset[],
      activeHarnessId: (parsed.harnesses as StyleHarness[])[0].id,
      lastSyncedAt: '',
    });
    return {
      ok: true,
      harnesses: normalized.harnesses,
      assets: normalized.assets,
    };
  } catch {
    return { ok: false, error: '无法解析 JSON 文件，请确认格式正确。' };
  }
}

export function formatDisciplineLabel(d: DisciplineType): string {
  switch (d) {
    case '2D':
      return '2D 视觉';
    case '3D':
      return '3D 渲染';
    case 'SpatialAudio':
      return '空间音频';
    case 'FilmGrading':
      return '影视调色';
  }
}

export function formatComplianceStatusLabel(status: ComplianceSeverity): string {
  switch (status) {
    case 'compliant':
      return '合规通过';
    case 'warning':
      return '待修正';
    case 'violation':
      return '偏离规范';
    case 'untested':
      return '待测';
  }
}

export function formatStatusLabel(status: StyleHarness['status']): string {
  switch (status) {
    case 'locked':
      return '已冻结生效';
    case 'review':
      return '团队评审中';
    case 'draft':
      return '探索草稿';
  }
}

export function formatSwatchRoleLabel(role: ColorSwatch['role']): string {
  switch (role) {
    case 'primary_canvas':
      return '主环境基调 (60%)';
    case 'structural_surface':
      return '结构材质色 (30%)';
    case 'accent_focal':
      return '焦点点缀色 (10%)';
    case 'shadow_tint':
      return '暗部阴影色偏';
    case 'highlight_key':
      return '高光受光色偏';
  }
}

/**
 * Extracts a signature visual accent HEX from a style harness for subtle
 * ambient darkroom tinting, prioritizing focal accent or structural surface.
 */
export function getHarnessSignatureHex(harness: StyleHarness | undefined): string {
  if (!harness || harness.palette.length === 0) return '#C86D4E';
  const accent = harness.palette.find((s) => s.role === 'accent_focal');
  if (accent && isValidHex(accent.hex)) return normalizeHex(accent.hex);
  const structural = harness.palette.find((s) => s.role === 'structural_surface');
  if (structural && isValidHex(structural.hex)) return normalizeHex(structural.hex);
  return normalizeHex(harness.palette[0].hex);
}
