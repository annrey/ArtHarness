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
