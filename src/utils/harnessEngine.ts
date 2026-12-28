import type {
  ColorSwatch,
  ComplianceIssue,
  ComplianceReport,
  ComplianceSeverity,
  DisciplineType,
  ProjectAsset,
  StyleCategory,
  StyleHarness,
  WorkspaceState,
} from '../types/harness';

const TEXTURE_RANK: Record<'512px' | '1K' | '2K' | '4K', number> = {
  '512px': 1,
  '1K': 2,
  '2K': 3,
  '4K': 4,
};

export function isValidHex(hex: string): boolean {
  return /^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$/.test(hex.trim());
}

export function normalizeHex(hex: string): string {
  const cleaned = hex.trim();
  if (!isValidHex(cleaned)) return '#000000';
  if (cleaned.length === 4) {
    const r = cleaned[1];
    const g = cleaned[2];
    const b = cleaned[3];
    return `#${r}${r}${g}${g}${b}${b}`.toUpperCase();
  }
  return cleaned.toUpperCase();
}

export function hexToRgb(hex: string): { r: number; g: number; b: number } {
  const normalized = normalizeHex(hex).slice(1);
  const intVal = parseInt(normalized, 16);
  return {
    r: (intVal >> 16) & 255,
    g: (intVal >> 8) & 255,
    b: intVal & 255,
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

/**
 * Perceptually weighted Redmean color distance normalized to 0..100 scale
 * (approximating Delta-E intuition for studio color matching).
 */
export function computeColorDeltaE(hexA: string, hexB: string): number {
  const c1 = hexToRgb(hexA);
  const c2 = hexToRgb(hexB);
  const rMean = (c1.r + c2.r) / 2;
  const dr = c1.r - c2.r;
  const dg = c1.g - c2.g;
  const db = c1.b - c2.b;
  const weighted = Math.sqrt(
    (2 + rMean / 256) * dr * dr +
      4 * dg * dg +
      (2 + (255 - rMean) / 256) * db * db
  );
  // Max weighted distance for black vs white is ~764.83; scale to 0..100
  return Number(((weighted / 764.83) * 100).toFixed(1));
}

export function findClosestSwatch(
  targetHex: string,
  palette: ColorSwatch[]
): { swatch: ColorSwatch | null; deltaE: number } {
  if (palette.length === 0) {
    return { swatch: null, deltaE: 100 };
  }
  let best = palette[0];
  let bestDist = computeColorDeltaE(targetHex, best.hex);
  for (let i = 1; i < palette.length; i++) {
    const dist = computeColorDeltaE(targetHex, palette[i].hex);
    if (dist < bestDist) {
      bestDist = dist;
      best = palette[i];
    }
  }
  return { swatch: best, deltaE: bestDist };
}

/**
 * Evaluates a linked Project Asset against its bound Style Harness constraints
 * across Color Palette, 2D Visual, 3D PBR, and Spatial Audio channels.
 */
export function evaluateAssetCompliance(
  asset: ProjectAsset,
  harness: StyleHarness | undefined
): ComplianceReport {
  if (!harness) {
    return {
      status: 'violation',
      closestSwatchName: '未关联色板',
      closestSwatchHex: '#000000',
      colorDeltaE: 100,
      issues: [
        {
          channel: 'palette',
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

  // 1. Color Palette Harmony Check (for visual disciplines; informational for audio)
  const { swatch, deltaE } = findClosestSwatch(
    asset.metrics.dominantHex,
    harness.palette
  );
  const tolerance = harness.rules2D.maxColorDriftDeltaE;

  if (asset.discipline !== 'SpatialAudio') {
    if (deltaE > tolerance * 1.35) {
      issues.push({
        channel: 'palette',
        severity: 'violation',
        metricLabel: '色板偏差 ΔE',
        actualValue: `ΔE ${deltaE}`,
        expectedRange: `≤ ${tolerance}`,
        message: `主色 ${normalizeHex(asset.metrics.dominantHex)} 偏离规范色板（最近色 ${swatch?.name ?? '-'}，ΔE=${deltaE}，超容差 ${tolerance}）。`,
      });
    } else if (deltaE > tolerance) {
      issues.push({
        channel: 'palette',
        severity: 'warning',
        metricLabel: '色板偏差 ΔE',
        actualValue: `ΔE ${deltaE}`,
        expectedRange: `≤ ${tolerance}`,
        message: `主色 ${normalizeHex(asset.metrics.dominantHex)} 接近色板容差边界（ΔE=${deltaE}，建议 ≤ ${tolerance}）。`,
      });
    }
  }

  // 2. 2D & Film Grading Luminance Bounds Check
  if (asset.discipline === '2D' || asset.discipline === 'FilmGrading') {
    const lum =
      typeof asset.metrics.luminance === 'number'
        ? asset.metrics.luminance
        : hexToPerceivedLuminancePercent(asset.metrics.dominantHex);
    const { luminanceMin, luminanceMax } = harness.rules2D;
    if (lum < luminanceMin || lum > luminanceMax) {
      const distance =
        lum < luminanceMin ? luminanceMin - lum : lum - luminanceMax;
      issues.push({
        channel: '2D',
        severity: distance > 10 ? 'violation' : 'warning',
        metricLabel: '明度区间',
        actualValue: `${lum}%`,
        expectedRange: `${luminanceMin}% – ${luminanceMax}%`,
        message: `画面明度 ${lum}% 超出规范约束区间（${luminanceMin}% – ${luminanceMax}%）。`,
      });
    }
  }

  // 3. 3D PBR Roughness, Metallic & Texture Budget Check
  if (asset.discipline === '3D') {
    const { roughnessMin, roughnessMax, metallicMax, textureBudget } =
      harness.rules3D;

    if (typeof asset.metrics.roughness === 'number') {
      const r = asset.metrics.roughness;
      if (r < roughnessMin || r > roughnessMax) {
        const diff = r < roughnessMin ? roughnessMin - r : r - roughnessMax;
        issues.push({
          channel: '3D',
          severity: diff > 0.12 ? 'violation' : 'warning',
          metricLabel: 'PBR 粗糙度',
          actualValue: r.toFixed(2),
          expectedRange: `${roughnessMin.toFixed(2)} – ${roughnessMax.toFixed(2)}`,
          message: `材质粗糙度 ${r.toFixed(2)} 偏离 3D 规范区间（${roughnessMin.toFixed(2)} – ${roughnessMax.toFixed(2)}）。`,
        });
      }
    }

    if (typeof asset.metrics.metallic === 'number') {
      const m = asset.metrics.metallic;
      if (m > metallicMax) {
        issues.push({
          channel: '3D',
          severity: m - metallicMax > 0.15 ? 'violation' : 'warning',
          metricLabel: '金属度上限',
          actualValue: m.toFixed(2),
          expectedRange: `≤ ${metallicMax.toFixed(2)}`,
          message: `材质金属度 ${m.toFixed(2)} 超过规范上限 ${metallicMax.toFixed(2)}。`,
        });
      }
    }

    if (asset.metrics.textureResolution) {
      const actualRank = TEXTURE_RANK[asset.metrics.textureResolution];
      const maxRank = TEXTURE_RANK[textureBudget];
      if (actualRank > maxRank) {
        issues.push({
          channel: '3D',
          severity: 'warning',
          metricLabel: '贴图分辨率预算',
          actualValue: asset.metrics.textureResolution,
          expectedRange: `≤ ${textureBudget}`,
          message: `贴图分辨率 ${asset.metrics.textureResolution} 超出项目预算上限 ${textureBudget}。`,
        });
      }
    }
  }

  // 4. Spatial Audio RT60 & LUFS Loudness Check
  if (asset.discipline === 'SpatialAudio') {
    const { rt60Min, rt60Max, targetLufs, lufsTolerance } = harness.rulesAudio;

    if (typeof asset.metrics.rt60Seconds === 'number') {
      const rt = asset.metrics.rt60Seconds;
      if (rt < rt60Min || rt > rt60Max) {
        const diff = rt < rt60Min ? rt60Min - rt : rt - rt60Max;
        issues.push({
          channel: 'SpatialAudio',
          severity: diff > 0.6 ? 'violation' : 'warning',
          metricLabel: '混响时间 RT60',
          actualValue: `${rt.toFixed(1)}s`,
          expectedRange: `${rt60Min.toFixed(1)}s – ${rt60Max.toFixed(1)}s`,
          message: `空间混响 RT60 为 ${rt.toFixed(1)}s，偏离声景规范（${rt60Min.toFixed(1)}s – ${rt60Max.toFixed(1)}s）。`,
        });
      }
    }

    if (typeof asset.metrics.measuredLufs === 'number') {
      const lufs = asset.metrics.measuredLufs;
      const diff = Math.abs(lufs - targetLufs);
      if (diff > lufsTolerance) {
        issues.push({
          channel: 'SpatialAudio',
          severity: diff > lufsTolerance + 2.5 ? 'violation' : 'warning',
          metricLabel: '响度标准 LUFS',
          actualValue: `${lufs.toFixed(1)} LUFS`,
          expectedRange: `${(targetLufs - lufsTolerance).toFixed(1)} – ${(targetLufs + lufsTolerance).toFixed(1)} LUFS`,
          message: `响度 ${lufs.toFixed(1)} LUFS 偏离目标 ${targetLufs} ± ${lufsTolerance} LUFS。`,
        });
      }
    }
  }

  let status: ComplianceSeverity = 'compliant';
  if (issues.some((i) => i.severity === 'violation')) {
    status = 'violation';
  } else if (issues.length > 0) {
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
}

export function computeHarnessStats(
  harness: StyleHarness,
  assets: ProjectAsset[]
): HarnessComplianceStats {
  const linked = assets.filter((a) => a.harnessId === harness.id);
  let compliantCount = 0;
  let warningCount = 0;
  let violationCount = 0;

  for (const asset of linked) {
    const report = evaluateAssetCompliance(asset, harness);
    if (report.status === 'compliant') compliantCount++;
    else if (report.status === 'warning') warningCount++;
    else violationCount++;
  }

  return {
    totalAssets: linked.length,
    compliantCount,
    warningCount,
    violationCount,
  };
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
        h.rulesAudio.spatializer,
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
  const swatchLines = harness.palette
    .map(
      (s) =>
        `- **${s.name}** (\`${s.hex}\`, ${s.proportion}%) — ${s.usageNote}`
    )
    .join('\n');

  const assetLines =
    linkedAssets.length === 0
      ? '- 暂无关联资产'
      : linkedAssets
          .map((a) => {
            const report = evaluateAssetCompliance(a, harness);
            const label =
              report.status === 'compliant'
                ? '合规'
                : report.status === 'warning'
                ? '待修正'
                : '偏离规范';
            return `- [${label}] \`${a.assetCode}\` ${a.name} (${a.discipline}, 负责人: ${a.assignee})`;
          })
          .join('\n');

  return [
    `# ${harness.name} (${harness.code} · ${harness.version})`,
    `> ${harness.subtitle}`,
    '',
    `- **分类**: ${harness.category}`,
    `- **适用管线**: ${harness.disciplines.join(' / ')}`,
    `- **适用项目**: ${harness.projectScope}`,
    `- **美术指导**: ${harness.owner}`,
    '',
    `## 配色方案 (60-30-10)`,
    swatchLines,
    '',
    `## 2D 视觉约束`,
    `- 线条风格: ${harness.rules2D.lineworkStyle}`,
    `- 笔触质感: ${harness.rules2D.brushTexture}`,
    `- 明度区间: ${harness.rules2D.luminanceMin}% – ${harness.rules2D.luminanceMax}%`,
    `- 颗粒度: ${harness.rules2D.grainIntensity}%`,
    `- 最大色板偏差容差: ΔE ≤ ${harness.rules2D.maxColorDriftDeltaE}`,
    `- 禁用表现: ${harness.rules2D.forbiddenMotifs.join('、') || '无'}`,
    '',
    `## 3D 渲染与材质约束`,
    `- 着色管线: ${harness.rules3D.shaderPipeline}`,
    `- 粗糙度范围: ${harness.rules3D.roughnessMin} – ${harness.rules3D.roughnessMax}`,
    `- 金属度上限: ${harness.rules3D.metallicMax}`,
    `- 贴图分辨率预算: ${harness.rules3D.textureBudget}`,
    `- 布光基调: ${harness.rules3D.lightingKeyStyle}`,
    '',
    `## 空间音频与声景约束`,
    `- 空间化引擎: ${harness.rulesAudio.spatializer}`,
    `- 混响 RT60 范围: ${harness.rulesAudio.rt60Min}s – ${harness.rulesAudio.rt60Max}s`,
    `- 目标响度: ${harness.rulesAudio.targetLufs} ± ${harness.rulesAudio.lufsTolerance} LUFS`,
    `- 频响特征: ${harness.rulesAudio.eqProfile}`,
    `- 衰减曲线: ${harness.rulesAudio.attenuationCurve}`,
    `- 声源质感: ${harness.rulesAudio.foleyPalette.join('、') || '无'}`,
    '',
    `## 已关联项目资产 (${linkedAssets.length})`,
    assetLines,
  ].join('\n');
}

export function serializeWorkspaceBundle(state: WorkspaceState): string {
  return JSON.stringify(
    {
      schema: 'style-harness-bundle/v1',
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
        h?.rules3D &&
        h?.rulesAudio
    );
    if (!validHarnesses) {
      return { ok: false, error: '规范条目缺少必要的 2D/3D/空间音频字段。' };
    }
    return {
      ok: true,
      harnesses: parsed.harnesses as StyleHarness[],
      assets: parsed.assets as ProjectAsset[],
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

/**
 * Deterministically aligns a project asset's measured parameters into the
 * valid bounds of its bound Style Harness (for one-click look-dev calibration).
 */
export function computeCompliantMetricsForAsset(
  asset: ProjectAsset,
  harness: StyleHarness
): ProjectAsset['metrics'] {
  const next = { ...asset.metrics };

  // Snap color to closest swatch if outside tolerance
  const { swatch, deltaE } = findClosestSwatch(next.dominantHex, harness.palette);
  if (swatch && deltaE > harness.rules2D.maxColorDriftDeltaE) {
    next.dominantHex = normalizeHex(swatch.hex);
  }

  // Clamp 2D / FilmGrading luminance
  if (asset.discipline === '2D' || asset.discipline === 'FilmGrading') {
    const midLum = Math.round(
      (harness.rules2D.luminanceMin + harness.rules2D.luminanceMax) / 2
    );
    const current =
      typeof next.luminance === 'number'
        ? next.luminance
        : hexToPerceivedLuminancePercent(next.dominantHex);
    next.luminance = Math.min(
      harness.rules2D.luminanceMax,
      Math.max(harness.rules2D.luminanceMin, current)
    );
    if (Number.isNaN(next.luminance)) next.luminance = midLum;
  }

  // Clamp 3D PBR roughness, metallic, and texture budget
  if (asset.discipline === '3D') {
    const currentR =
      typeof next.roughness === 'number'
        ? next.roughness
        : (harness.rules3D.roughnessMin + harness.rules3D.roughnessMax) / 2;
    next.roughness = Number(
      Math.min(
        harness.rules3D.roughnessMax,
        Math.max(harness.rules3D.roughnessMin, currentR)
      ).toFixed(2)
    );

    const currentM = typeof next.metallic === 'number' ? next.metallic : 0.1;
    next.metallic = Number(
      Math.min(harness.rules3D.metallicMax, Math.max(0, currentM)).toFixed(2)
    );

    if (
      next.textureResolution &&
      TEXTURE_RANK[next.textureResolution] >
        TEXTURE_RANK[harness.rules3D.textureBudget]
    ) {
      next.textureResolution = harness.rules3D.textureBudget;
    }
  }

  // Clamp Spatial Audio RT60 & LUFS
  if (asset.discipline === 'SpatialAudio') {
    const currentRt =
      typeof next.rt60Seconds === 'number'
        ? next.rt60Seconds
        : (harness.rulesAudio.rt60Min + harness.rulesAudio.rt60Max) / 2;
    next.rt60Seconds = Number(
      Math.min(
        harness.rulesAudio.rt60Max,
        Math.max(harness.rulesAudio.rt60Min, currentRt)
      ).toFixed(1)
    );

    const minLufs =
      harness.rulesAudio.targetLufs - harness.rulesAudio.lufsTolerance;
    const maxLufs =
      harness.rulesAudio.targetLufs + harness.rulesAudio.lufsTolerance;
    const currentLufs =
      typeof next.measuredLufs === 'number'
        ? next.measuredLufs
        : harness.rulesAudio.targetLufs;
    next.measuredLufs = Number(
      Math.min(maxLufs, Math.max(minLufs, currentLufs)).toFixed(1)
    );
  }

  return next;
}
