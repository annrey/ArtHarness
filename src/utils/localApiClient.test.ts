import test from 'node:test';
import assert from 'node:assert/strict';
import {
  formatOverrideDecisionLabel,
  formatVerdictStatusLabel,
  submitHumanOverride,
} from './localApiClient';

test('localApiClient labels map all verdict statuses and override decisions', () => {
  assert.equal(formatVerdictStatusLabel('pass'), '通过');
  assert.equal(formatVerdictStatusLabel('warn'), '警告');
  assert.equal(formatVerdictStatusLabel('fail'), '驳回');
  assert.equal(formatVerdictStatusLabel('untested'), '待测');

  assert.ok(formatOverrideDecisionLabel('approve_exception').includes('保留原判'));
  assert.equal(formatOverrideDecisionLabel('confirm_reject'), '确认驳回');
  assert.equal(formatOverrideDecisionLabel('request_rework'), '打回返修');
});

test('submitHumanOverride sends POST payload and returns updated verdict', async () => {
  const origFetch = globalThis.fetch;
  let capturedUrl = '';
  let capturedMethod = '';
  let capturedBody = '';

  globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
    capturedUrl = String(url);
    capturedMethod = init?.method ?? 'GET';
    capturedBody = String(init?.body ?? '');
    return new Response(
      JSON.stringify({
        ok: true,
        verdict: {
          schema_version: '1.0',
          verdict_id: 'vrd-1',
          asset_id: 'ui_bad_v01',
          asset_file_sha256: 'a'.repeat(64),
          harness_ref: 'ink-tactics@0.3.0',
          evaluated_at: '2026-12-28T06:00:00Z',
          overall_status: 'fail',
          rule_results: [],
          human_overrides: [
            {
              reviewer: '林美术',
              decision: 'approve_exception',
              reason: '临时占位',
              timestamp: '2026-12-28T06:05:00Z',
            },
          ],
        },
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }) as typeof fetch;

  try {
    const verdict = await submitHumanOverride('ui_bad_v01', {
      reviewer: '林美术',
      decision: 'approve_exception',
      reason: '临时占位',
    });
    assert.equal(capturedUrl, '/api/assets/ui_bad_v01/override');
    assert.equal(capturedMethod, 'POST');
    assert.ok(capturedBody.includes('approve_exception'));
    assert.equal(verdict.overall_status, 'fail');
    assert.equal(verdict.human_overrides.length, 1);
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('compileLocalPrompt and fetchLocalReport match P2 API contracts', async () => {
  const { compileLocalPrompt, fetchLocalReport } = await import('./localApiClient');
  const origFetch = globalThis.fetch;

  globalThis.fetch = (async (url: string | URL | Request) => {
    if (String(url) === '/api/report') {
      return new Response(
        JSON.stringify({
          total_assets: 2,
          with_provenance: 2,
          with_verdict: 2,
          provenance_coverage_pct: 100,
          status_counts: { pass: 1, fail: 1 },
          first_pass_stats: {
            total_first_pass: 2,
            passed_first_pass: 1,
            passed_or_warn_first_pass: 1,
            first_pass_rate_pct: 50,
            first_pass_or_warn_rate_pct: 50,
          },
          by_tool: {},
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    }
    return new Response(
      JSON.stringify({
        ok: true,
        compiled: {
          tool: 'midjourney',
          harness_ref: 'ink-tactics@0.3.0',
          asset_type: 'ui_icon',
          subject: 'jade seal',
          positive_prompt: 'jade seal --ar 1:1',
          negative_prompt: 'neon',
          system_instruction: '',
          parameters: { aspect_ratio: '1:1' },
          anchor_references: [],
          manual_instructions: 'copy to Midjourney',
          rework_adjustments: [],
        },
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }) as typeof fetch;

  try {
    const report = await fetchLocalReport();
    assert.equal(report.first_pass_stats.first_pass_rate_pct, 50);

    const compiled = await compileLocalPrompt({
      spec_path: 'harness/styles/ink-tactics.yaml',
      tool: 'midjourney',
      asset_type: 'ui_icon',
      subject: 'jade seal',
    });
    assert.equal(compiled.tool, 'midjourney');
    assert.ok(compiled.positive_prompt.includes('--ar 1:1'));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('universal compile and fetchDeliveryPreview match hardened API contracts', async () => {
  const { compileLocalPrompt, fetchDeliveryPreview } = await import('./localApiClient');
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/delivery-preview')) {
      return new Response(
        JSON.stringify({
          ok: true,
          manifest: {
            target_engine: 'godot',
            summary: {
              total_scanned: 4,
              deliverable_count: 3,
              blocked_count: 1,
              warn_count: 0,
              exception_approved_count: 0,
              implicit_labeled_count: 3,
            },
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    }
    return new Response(
      JSON.stringify({
        ok: true,
        compiled: {
          tool: 'universal',
          harness_ref: 'ink-tactics@0.3.0',
          asset_type: 'ui_icon',
          subject: 'jade seal',
          positive_prompt: 'jade seal',
          negative_prompt: '',
          system_instruction: 'orchestrate',
          parameters: {},
          anchor_references: [],
          manual_instructions: '',
          rework_adjustments: [],
          universal_brief: { schema_version: '1.0', target_tool: 'universal' },
        },
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } }
    );
  }) as typeof fetch;

  try {
    const preview = await fetchDeliveryPreview('godot');
    assert.equal(preview.summary.deliverable_count, 3);
    assert.equal(preview.summary.blocked_count, 1);

    const compiled = await compileLocalPrompt({
      spec_path: 'harness/styles/ink-tactics.yaml',
      tool: 'universal',
      asset_type: 'ui_icon',
      subject: 'jade seal',
    });
    assert.equal(compiled.tool, 'universal');
    assert.ok(compiled.universal_brief);
  } finally {
    globalThis.fetch = origFetch;
  }
});
