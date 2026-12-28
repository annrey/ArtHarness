export type StyleCategory =
  | '东方美学'
  | '科幻概念'
  | '风格化2D'
  | '影视动画'
  | '写实游戏';

export type HarnessStatus = 'locked' | 'review' | 'draft';

export type DisciplineType = '2D' | '3D' | 'SpatialAudio' | 'FilmGrading';

export type SwatchRole =
  | 'primary_canvas'
  | 'structural_surface'
  | 'accent_focal'
  | 'shadow_tint'
  | 'highlight_key';

export interface ColorSwatch {
  id: string;
  name: string;
  hex: string;
  role: SwatchRole;
  proportion: number; // percentage e.g. 60, 30, 10
  usageNote: string;
}

export interface Visual2DConstraints {
  lineworkStyle: string;
  brushTexture: string;
  luminanceMin: number; // 0 - 100
  luminanceMax: number; // 0 - 100
  grainIntensity: number; // 0 - 100
  maxColorDriftDeltaE: number; // perceptual tolerance e.g. 18 - 35
  forbiddenMotifs: string[];
}

export interface Render3DConstraints {
  shaderPipeline: string;
  roughnessMin: number; // 0 - 1
  roughnessMax: number; // 0 - 1
  metallicMax: number; // 0 - 1
  textureBudget: '512px' | '1K' | '2K' | '4K';
  lightingKeyStyle: string;
  fogDensity: number; // 0 - 1
}

export type SpatialEQProfile =
  | '温暖中频'
  | '低频滚降'
  | '空气感高频'
  | '暗沉电影低切'
  | '平衡全频';

export interface SpatialAudioConstraints {
  spatializer: string;
  rt60Min: number; // seconds, e.g. 0.4
  rt60Max: number; // seconds, e.g. 2.4
  targetLufs: number; // e.g. -16 or -24
  lufsTolerance: number; // +/- dB, e.g. 2.5
  eqProfile: SpatialEQProfile;
  attenuationCurve: '对数自然衰减' | '线性近场聚焦' | '自定义环境遮蔽';
  foleyPalette: string[];
  forbiddenAudioCues: string[];
}

export interface InspirationReference {
  id: string;
  title: string;
  imageUrl: string;
  sourceNote: string;
  focusArea: string;
}

export interface StyleHarness {
  id: string;
  code: string;
  name: string;
  subtitle: string;
  category: StyleCategory;
  status: HarnessStatus;
  version: string;
  updatedAt: string;
  owner: string;
  projectScope: string;
  coverImage: string;
  disciplines: DisciplineType[];
  artDirectionNote: string;
  palette: ColorSwatch[];
  rules2D: Visual2DConstraints;
  rules3D: Render3DConstraints;
  rulesAudio: SpatialAudioConstraints;
  references: InspirationReference[];
}

export interface AssetMeasuredMetrics {
  dominantHex: string;
  luminance?: number; // 0 - 100 (for 2D / FilmGrading)
  lineworkStyle?: string; // for 2D
  roughness?: number; // 0 - 1 (for 3D)
  metallic?: number; // 0 - 1 (for 3D)
  textureResolution?: '512px' | '1K' | '2K' | '4K'; // for 3D
  rt60Seconds?: number; // for SpatialAudio
  measuredLufs?: number; // for SpatialAudio
  attenuationCurve?: string; // for SpatialAudio
}

export interface ReviewComment {
  id: string;
  author: string;
  role: string;
  content: string;
  timestamp: string;
}

export interface ProjectAsset {
  id: string;
  assetCode: string;
  name: string;
  projectName: string;
  discipline: DisciplineType;
  assignee: string;
  harnessId: string;
  filePath: string;
  updatedAt: string;
  metrics: AssetMeasuredMetrics;
  notes: ReviewComment[];
}

export type ComplianceSeverity = 'compliant' | 'warning' | 'violation';

export interface ComplianceIssue {
  channel: 'palette' | '2D' | '3D' | 'SpatialAudio';
  severity: 'warning' | 'violation';
  metricLabel: string;
  actualValue: string;
  expectedRange: string;
  message: string;
}

export interface ComplianceReport {
  status: ComplianceSeverity;
  closestSwatchName: string;
  closestSwatchHex: string;
  colorDeltaE: number;
  issues: ComplianceIssue[];
}

export interface WorkspaceState {
  harnesses: StyleHarness[];
  assets: ProjectAsset[];
  activeHarnessId: string;
  lastSyncedAt: string;
}
