export type VerdictStatus = 'pass' | 'warn' | 'fail' | 'untested';

export type HumanOverrideDecision =
  | 'approve_exception'
  | 'confirm_reject'
  | 'request_rework';

export interface DiskHumanOverride {
  reviewer: string;
  decision: HumanOverrideDecision;
  reason: string;
  timestamp: string;
}

export interface DiskRuleResult {
  rule_id: string;
  status: VerdictStatus;
  severity: 'fail' | 'warn';
  extractor: string;
  metric: string;
  actual_value: unknown;
  expected: unknown;
  evidence: Record<string, unknown>;
  artifacts?: string[];
  duration_ms: number;
  error?: string | null;
}

export interface DiskReworkTicket {
  failed_rules: string[];
  untested_rules: string[];
  warned_rules: string[];
  suggestions: string[];
  prompt_adjustments: string[];
}

export interface DiskVerdict {
  schema_version: '1.0';
  verdict_id: string;
  asset_id: string;
  asset_type?: string;
  asset_file?: string;
  asset_file_sha256: string;
  harness_ref: string;
  evaluated_at: string;
  offline?: boolean;
  overall_status: VerdictStatus;
  rule_results: DiskRuleResult[];
  rework_ticket?: DiskReworkTicket | null;
  human_overrides: DiskHumanOverride[];
}

export interface DiskProvenance {
  schema_version: '1.0';
  asset_id: string;
  asset_type: string;
  harness_ref: string;
  parent_asset_id?: string | null;
  source_stage: string;
  generator: {
    tool: string;
    model?: string;
    model_version?: string;
    prompt?: string;
    seed?: number | string | null;
  };
  generated_at: string;
  file_sha256: string;
  license: {
    status: string;
    basis: string;
    attribution_required: boolean;
    notes?: string;
  };
  content_credentials: {
    c2pa_present: boolean;
    implicit_label_status: string;
    notes?: string;
  };
}

export interface DiskAssetEntry {
  asset_id: string;
  asset_type: string;
  harness_ref: string;
  dir: string;
  preview_url?: string | null;
  provenance?: DiskProvenance | null;
  verdict?: DiskVerdict | null;
}

export interface DiskSpecSummary {
  path: string;
  id: string;
  name: string;
  version: string;
  status: 'draft' | 'review' | 'locked';
  valid: boolean;
  errors: string[];
}

export interface LocalHealthResponse {
  ok: boolean;
  root: string;
  version: string;
}

export interface OverridePayload {
  reviewer: string;
  decision: HumanOverrideDecision;
  reason: string;
}

export function formatVerdictStatusLabel(status: VerdictStatus): string {
  switch (status) {
    case 'pass':
      return '通过';
    case 'warn':
      return '警告';
    case 'fail':
      return '驳回';
    case 'untested':
      return '待测';
  }
}

export function formatOverrideDecisionLabel(
  decision: HumanOverrideDecision
): string {
  switch (decision) {
    case 'approve_exception':
      return '特批放行（保留原判）';
    case 'confirm_reject':
      return '确认驳回';
    case 'request_rework':
      return '打回返修';
  }
}

export async function fetchLocalHealth(
  baseUrl = ''
): Promise<LocalHealthResponse> {
  const res = await fetch(`${baseUrl}/api/health`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return (await res.json()) as LocalHealthResponse;
}

export async function fetchLocalAssets(
  baseUrl = ''
): Promise<DiskAssetEntry[]> {
  const res = await fetch(`${baseUrl}/api/assets`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const data = (await res.json()) as { assets?: DiskAssetEntry[] };
  return Array.isArray(data.assets) ? data.assets : [];
}

export async function fetchLocalSpecs(
  baseUrl = ''
): Promise<DiskSpecSummary[]> {
  const res = await fetch(`${baseUrl}/api/specs`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const data = (await res.json()) as { specs?: DiskSpecSummary[] };
  return Array.isArray(data.specs) ? data.specs : [];
}

export async function submitHumanOverride(
  assetId: string,
  payload: OverridePayload,
  baseUrl = ''
): Promise<DiskVerdict> {
  const res = await fetch(
    `${baseUrl}/api/assets/${encodeURIComponent(assetId)}/override`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }
  );
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  const data = (await res.json()) as { verdict: DiskVerdict };
  return data.verdict;
}

export type GenerationTool = string;

export interface CompiledPromptResponse {
  tool: GenerationTool;
  harness_ref: string;
  asset_type: string;
  subject: string;
  positive_prompt: string;
  negative_prompt: string;
  system_instruction: string;
  parameters: Record<string, unknown>;
  workflow?: Record<string, unknown> | null;
  anchor_references: { ref_id: string; path: string; sha256: string }[];
  manual_instructions: string;
  rework_adjustments: string[];
  universal_brief?: Record<string, unknown> | null;
}

export interface DeliveryPreviewManifest {
  target_engine: string;
  summary: {
    total_scanned: number;
    deliverable_count: number;
    blocked_count: number;
    warn_count: number;
    exception_approved_count: number;
    implicit_labeled_count: number;
  };
}

export interface ProjectReportSummary {
  total_assets: number;
  with_provenance: number;
  with_verdict: number;
  provenance_coverage_pct: number;
  status_counts: Record<string, number>;
  first_pass_stats: {
    total_first_pass: number;
    passed_first_pass: number;
    passed_or_warn_first_pass: number;
    first_pass_rate_pct: number;
    first_pass_or_warn_rate_pct: number;
  };
  by_tool: Record<
    string,
    {
      total: number;
      first_pass_total: number;
      first_pass_passed: number;
      first_pass_rate_pct: number;
    }
  >;
}

export async function fetchLocalReport(
  baseUrl = ''
): Promise<ProjectReportSummary> {
  const res = await fetch(`${baseUrl}/api/report`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return (await res.json()) as ProjectReportSummary;
}

export async function fetchDeliveryPreview(
  engine = 'godot',
  baseUrl = ''
): Promise<DeliveryPreviewManifest> {
  const res = await fetch(
    `${baseUrl}/api/delivery-preview?engine=${encodeURIComponent(engine)}`
  );
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const data = (await res.json()) as { manifest: DeliveryPreviewManifest };
  return data.manifest;
}

export async function compileLocalPrompt(
  payload: {
    spec_path: string;
    tool: GenerationTool;
    asset_type: string;
    subject: string;
    seed?: number;
    rework_adjustments?: string[];
  },
  baseUrl = ''
): Promise<CompiledPromptResponse> {
  const res = await fetch(`${baseUrl}/api/compile-prompt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  const data = (await res.json()) as { compiled: CompiledPromptResponse };
  return data.compiled;
}
