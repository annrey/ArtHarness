import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  compileLocalPrompt,
  fetchDeliveryPreview,
  fetchLocalAssets,
  fetchLocalHealth,
  fetchLocalReport,
  fetchLocalSpecs,
  formatOverrideDecisionLabel,
  formatVerdictStatusLabel,
  submitHumanOverride,
  type CompiledPromptResponse,
  type DeliveryPreviewManifest,
  type DiskAssetEntry,
  type DiskSpecSummary,
  type GenerationTool,
  type HumanOverrideDecision,
  type ProjectReportSummary,
} from '../../utils/localApiClient';

export function LocalDiskAssetsPanel() {
  const [loading, setLoading] = useState(true);
  const [offlineError, setOfflineError] = useState<string | null>(null);
  const [assets, setAssets] = useState<DiskAssetEntry[]>([]);
  const [specs, setSpecs] = useState<DiskSpecSummary[]>([]);
  const [report, setReport] = useState<ProjectReportSummary | null>(null);
  const [deliveryPreview, setDeliveryPreview] =
    useState<DeliveryPreviewManifest | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const [reviewer, setReviewer] = useState('');
  const [decision, setDecision] =
    useState<HumanOverrideDecision>('request_rework');
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [overrideFeedback, setOverrideFeedback] = useState<string | null>(null);

  // Universal / P2 Prompt Compiler state
  const [showCompiler, setShowCompiler] = useState(false);
  const [compileSpecPath, setCompileSpecPath] = useState('');
  const [compileTool, setCompileTool] = useState<GenerationTool>('universal');
  const [compileType, setCompileType] = useState('ui_icon');
  const [compileSubject, setCompileSubject] = useState('');
  const [compiling, setCompiling] = useState(false);
  const [compiled, setCompiled] = useState<CompiledPromptResponse | null>(null);
  const [compileError, setCompileError] = useState<string | null>(null);
  const [copiedPrompt, setCopiedPrompt] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setOfflineError(null);
    try {
      await fetchLocalHealth();
      const [assetRows, specRows, reportData, previewData] = await Promise.all([
        fetchLocalAssets(),
        fetchLocalSpecs(),
        fetchLocalReport().catch(() => null),
        fetchDeliveryPreview('godot').catch(() => null),
      ]);
      setAssets(assetRows);
      setSpecs(specRows);
      setReport(reportData);
      setDeliveryPreview(previewData);
      if (specRows.length > 0) {
        setCompileSpecPath((prev) => prev || specRows[0].path);
      }
      setSelectedId((prev) =>
        prev && assetRows.some((a) => a.asset_id === prev)
          ? prev
          : assetRows[0]?.asset_id ?? null
      );
    } catch {
      setOfflineError(
        '未检测到本地 ArtHarness API 服务。请在仓库根目录运行：artharness serve --root . --port 8765'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const selected =
    assets.find((a) => a.asset_id === selectedId) ?? assets[0] ?? null;

  const handleOverrideSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected?.verdict) return;
    if (!reviewer.trim() || !reason.trim()) {
      setOverrideFeedback('请填写审校人与覆盖理由。');
      return;
    }
    setSubmitting(true);
    setOverrideFeedback(null);
    try {
      const updated = await submitHumanOverride(selected.asset_id, {
        reviewer: reviewer.trim(),
        decision,
        reason: reason.trim(),
      });
      setAssets((prev) =>
        prev.map((a) =>
          a.asset_id === selected.asset_id ? { ...a, verdict: updated } : a
        )
      );
      setReason('');
      setOverrideFeedback(
        `已追加人工记录（机器原判仍保留为 ${formatVerdictStatusLabel(updated.overall_status)}）。`
      );
    } catch (err) {
      setOverrideFeedback(
        `提交失败：${err instanceof Error ? err.message : '未知错误'}`
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleCompileSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!compileSpecPath || !compileSubject.trim()) {
      setCompileError('请选择规范文件并填写生成主题（subject）。');
      return;
    }
    setCompiling(true);
    setCompileError(null);
    try {
      const result = await compileLocalPrompt({
        spec_path: compileSpecPath,
        tool: compileTool,
        asset_type: compileType,
        subject: compileSubject.trim(),
      });
      setCompiled(result);
    } catch (err) {
      setCompileError(
        `编译失败：${err instanceof Error ? err.message : '未知错误'}`
      );
    } finally {
      setCompiling(false);
    }
  };

  const handleCopyCompiled = () => {
    if (!compiled) return;
    const text = compiled.workflow
      ? JSON.stringify(compiled.workflow, null, 2)
      : compiled.tool === 'universal' && compiled.universal_brief
      ? JSON.stringify(compiled.universal_brief, null, 2)
      : compiled.positive_prompt;
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedPrompt(true);
    window.setTimeout(() => setCopiedPrompt(false), 1600);
  };

  if (loading) {
    return (
      <div className="p-8 border border-[#242329] bg-[#121215] rounded-md text-center text-xs text-[#9E9992]">
        正在读取本地磁盘资产与 verdict.json ...
      </div>
    );
  }

  if (offlineError) {
    return (
      <div className="p-6 border border-[#3B3224] bg-[#15120E] rounded-md space-y-4">
        <div className="flex items-start gap-3">
          <HardDrive
            className="w-5 h-5 text-[#E6B85C] shrink-0 mt-0.5"
            aria-hidden="true"
          />
          <div className="space-y-1.5 text-xs">
            <h2 className="text-sm font-medium text-[#F4F1EA]">
              本地磁盘台账（P1 / P2）尚未连接
            </h2>
            <p className="text-[#C6C1B9] leading-relaxed">{offlineError}</p>
            <p className="text-[11px] font-mono text-[#9E9992] bg-[#0C0C0E] px-3 py-2 rounded-sm border border-[#26252B] inline-block">
              artharness serve --root . --port 8765
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm"
        >
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
          <span>重试连接</span>
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 bg-[#101319] border border-[#242D3B] rounded-md text-xs">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[#C6C1B9]">
          <span>
            已连接本地磁盘 · <strong className="text-[#F4F1EA]">{specs.length}</strong> 份 YAML 规范 ·{' '}
            <strong className="text-[#F4F1EA]">{assets.length}</strong> 件磁盘资产
          </span>
          {report && (
            <span className="font-mono text-[11px] text-[#93B4D8]">
              溯源 {report.provenance_coverage_pct}% · 一次通过率{' '}
              {report.first_pass_stats.first_pass_rate_pct}%（
              {report.first_pass_stats.passed_first_pass}/
              {report.first_pass_stats.total_first_pass}）
            </span>
          )}
          {deliveryPreview && (
            <span className="font-mono text-[11px] px-2 py-0.5 rounded-sm bg-[#15201B] border border-[#284537] text-[#7EC89B]">
              P4 交付就绪：可交付 {deliveryPreview.summary.deliverable_count} · 阻断{' '}
              {deliveryPreview.summary.blocked_count}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCompiler((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm"
          >
            <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{showCompiler ? '收起约束编译' : '通用 AI 约束编译'}</span>
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#EAE6DD] border border-[#2F3A4A] hover:border-[#556A87] rounded-sm"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>刷新磁盘数据</span>
          </button>
        </div>
      </div>

      {/* Collapsible Universal / Tool Prompt Compiler */}
      {showCompiler && (
        <section className="p-5 bg-[#121215] border border-[#34323B] rounded-md space-y-4">
          <div className="space-y-0.5">
            <h2 className="text-sm font-medium text-[#F4F1EA]">
              生成前约束编译（Universal Generation Brief IR）
            </h2>
            <p className="text-[11px] text-[#8E8A84]">
              默认输出工具无关的标准化 Universal Brief JSON，由任意 AI Agent 动态决策工作流、LoRA 与参数；亦可直接编译为 ComfyUI / Gemini / Midjourney 输入。
            </p>
          </div>
          <form onSubmit={handleCompileSubmit} className="grid grid-cols-1 sm:grid-cols-12 gap-3">
            <select
              value={compileSpecPath}
              onChange={(e) => setCompileSpecPath(e.target.value)}
              className="sm:col-span-3 h-9 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
            >
              {specs.map((s) => (
                <option key={s.path} value={s.path}>
                  {s.id}@{s.version}
                </option>
              ))}
            </select>
            <select
              value={compileTool}
              onChange={(e) => setCompileTool(e.target.value as GenerationTool)}
              className="sm:col-span-2 h-9 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
            >
              <option value="universal">通用 AI 规范简报</option>
              <option value="comfyui">ComfyUI</option>
              <option value="gemini">Gemini</option>
              <option value="midjourney">Midjourney</option>
            </select>
            <select
              value={compileType}
              onChange={(e) => setCompileType(e.target.value)}
              className="sm:col-span-2 h-9 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
            >
              <option value="ui_icon">ui_icon</option>
              <option value="character">character</option>
              <option value="prop">prop</option>
              <option value="environment">environment</option>
              <option value="vfx_sprite">vfx_sprite</option>
            </select>
            <input
              type="text"
              placeholder="输入生成主题（例如：jade seal icon）"
              value={compileSubject}
              onChange={(e) => setCompileSubject(e.target.value)}
              className="sm:col-span-3 h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
            />
            <button
              type="submit"
              disabled={compiling}
              className="sm:col-span-2 h-9 px-3 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm disabled:opacity-50"
            >
              {compiling ? '编译中…' : '编译约束'}
            </button>
          </form>
          {compileError && (
            <p className="text-xs text-[#E57373]">{compileError}</p>
          )}
          {compiled && (
            <div className="p-3.5 bg-[#0D0D10] border border-[#222126] rounded-sm space-y-2.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[#93B4D8]">
                  {compiled.tool} · {compiled.harness_ref} · {compiled.asset_type}
                </span>
                <button
                  type="button"
                  onClick={handleCopyCompiled}
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] border border-[#2F2D36] text-[#EAE6DD] rounded-sm hover:border-[#555]"
                >
                  {copiedPrompt ? (
                    <Check className="w-3 h-3 text-[#7EC89B]" />
                  ) : (
                    <Copy className="w-3 h-3" />
                  )}
                  <span>
                    {compiled.workflow
                      ? '复制 Workflow JSON'
                      : compiled.tool === 'universal' && compiled.universal_brief
                      ? '复制 Universal Brief JSON'
                      : '复制正向提示词'}
                  </span>
                </button>
              </div>
              <pre className="text-[11px] font-mono text-[#EAE6DD] whitespace-pre-wrap break-words bg-[#121215] p-2.5 rounded-sm border border-[#1E1D22]">
                {compiled.positive_prompt}
              </pre>
              {compiled.negative_prompt && (
                <div className="text-[11px] text-[#9E9992]">
                  <span className="text-[#E5989B] font-medium">Negative：</span>
                  {compiled.negative_prompt}
                </div>
              )}
              {compiled.manual_instructions && (
                <div className="text-[11px] text-[#9E9992] whitespace-pre-wrap pt-2 border-t border-[#1E1D22]">
                  {compiled.manual_instructions}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {assets.length === 0 ? (
        <div className="p-10 border border-dashed border-[#26252B] rounded-md text-center space-y-2 text-xs text-[#8E8A84]">
          <p className="text-[#F4F1EA] font-medium">
            assets/ 目录下尚未发现任何已入库资产
          </p>
          <p className="font-mono text-[11px]">
            artharness ingest &lt;file.png&gt; --type ui_icon --harness ink-tactics@0.3.0 --license-status owned
          </p>
          <p className="font-mono text-[11px]">
            artharness check assets/ui_icon/&lt;asset_id&gt; --spec harness/styles/ink-tactics.yaml --offline
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-5 border-t border-[#222126] divide-y divide-[#1E1D22]">
            {assets.map((item) => {
              const status = item.verdict?.overall_status ?? 'untested';
              const active = selected?.asset_id === item.asset_id;
              const statusColor =
                status === 'pass'
                  ? 'text-[#7EC89B]'
                  : status === 'warn'
                  ? 'text-[#E6B85C]'
                  : status === 'fail'
                  ? 'text-[#E57373]'
                  : 'text-[#93B4D8]';
              return (
                <button
                  key={item.asset_id}
                  type="button"
                  onClick={() => {
                    setSelectedId(item.asset_id);
                    setOverrideFeedback(null);
                  }}
                  className={`w-full text-left p-3.5 flex items-center justify-between gap-3 transition-colors ${
                    active ? 'bg-[#16151B]' : 'hover:bg-[#121215]'
                  }`}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-medium text-[#F4F1EA] font-mono truncate">
                      {item.asset_id}
                    </div>
                    <div className="text-[11px] text-[#8E8A84] mt-0.5 truncate">
                      {item.asset_type} · {item.harness_ref}
                    </div>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1 text-xs font-medium shrink-0 ${statusColor}`}
                  >
                    {status === 'pass' && <CheckCircle2 className="w-3.5 h-3.5" />}
                    {status === 'warn' && <AlertTriangle className="w-3.5 h-3.5" />}
                    {status === 'fail' && <XCircle className="w-3.5 h-3.5" />}
                    {status === 'untested' && <Clock className="w-3.5 h-3.5" />}
                    <span>{formatVerdictStatusLabel(status)}</span>
                  </span>
                </button>
              );
            })}
          </div>

          <aside className="lg:col-span-7 bg-[#121215] border border-[#242329] rounded-md p-6 space-y-5">
            {selected && (
              <>
                <div className="pb-4 border-b border-[#222126] space-y-1">
                  <div className="text-[11px] font-mono text-[#8E8A84]">
                    {selected.dir} · {selected.harness_ref}
                  </div>
                  <h2 className="font-editorial text-xl font-semibold text-[#F4F1EA] font-mono">
                    {selected.asset_id}
                  </h2>
                </div>

                {selected.preview_url && (
                  <div className="p-2 bg-[#0D0D10] border border-[#222126] rounded-sm flex items-center justify-center">
                    <img
                      src={selected.preview_url}
                      alt={`${selected.asset_id} preview`}
                      className="max-h-56 w-auto object-contain rounded-sm"
                    />
                  </div>
                )}

                {selected.provenance && (
                  <div className="p-3.5 bg-[#0D0D10] border border-[#222126] rounded-sm text-xs space-y-1.5">
                    <div className="flex items-center gap-1.5 font-medium text-[#F4F1EA]">
                      <ShieldCheck className="w-3.5 h-3.5 text-[#7EC89B]" />
                      <span>溯源与授权（provenance.json）</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px] text-[#9E9992]">
                      <div>工具：{selected.provenance.generator.tool}</div>
                      <div>授权状态：{selected.provenance.license.status}</div>
                      <div>
                        C2PA 凭证：
                        {selected.provenance.content_credentials.c2pa_present
                          ? '检测到'
                          : '未检测到'}
                      </div>
                      <div className="font-mono truncate">
                        SHA256：{selected.provenance.file_sha256.slice(0, 12)}…
                      </div>
                    </div>
                  </div>
                )}

                {selected.verdict ? (
                  <>
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-[#F4F1EA]">
                          规则执行报告（只读不可篡改）
                        </span>
                        <span className="font-mono text-[#9E9992]">
                          机器原判：{selected.verdict.overall_status.toUpperCase()}
                        </span>
                      </div>
                      <div className="divide-y divide-[#1E1D22] border border-[#222126] rounded-sm">
                        {selected.verdict.rule_results.map((rr) => {
                          const cls =
                            rr.status === 'pass'
                              ? 'text-[#7EC89B]'
                              : rr.status === 'warn'
                              ? 'text-[#E6B85C]'
                              : rr.status === 'fail'
                              ? 'text-[#E57373]'
                              : 'text-[#93B4D8]';
                          return (
                            <div
                              key={rr.rule_id}
                              className="p-2.5 flex items-center justify-between gap-3 text-xs"
                            >
                              <div className="min-w-0">
                                <span className="font-mono text-[#EAE6DD]">
                                  {rr.rule_id}
                                </span>
                                <span className="text-[11px] text-[#7C7872] ml-2">
                                  {rr.extractor} · {rr.metric}
                                </span>
                              </div>
                              <div className="text-right shrink-0">
                                <span className={`font-medium ${cls}`}>
                                  {formatVerdictStatusLabel(rr.status)}
                                </span>
                                <div className="text-[10px] font-mono text-[#7C7872]">
                                  实测 {JSON.stringify(rr.actual_value)} / 期望{' '}
                                  {JSON.stringify(rr.expected)}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    {selected.verdict.rework_ticket && (
                      <div className="p-3.5 bg-[#161312] border border-[#422E2B] rounded-sm space-y-2 text-xs">
                        <div className="font-medium text-[#E5989B]">
                          自动返修单（rework_ticket）
                        </div>
                        <ul className="list-disc list-inside space-y-1 text-[11px] text-[#D8D4CC]">
                          {selected.verdict.rework_ticket.suggestions.map(
                            (s, i) => (
                              <li key={i}>{s}</li>
                            )
                          )}
                        </ul>
                      </div>
                    )}

                    <div className="pt-4 border-t border-[#222126] space-y-3">
                      <div className="text-xs font-medium text-[#EAE6DD]">
                        人工覆盖记录（只追加，不改机器原判 ·{' '}
                        {selected.verdict.human_overrides.length}）
                      </div>
                      {selected.verdict.human_overrides.length > 0 && (
                        <ul className="space-y-2">
                          {selected.verdict.human_overrides.map((ov, i) => (
                            <li
                              key={`${ov.timestamp}-${i}`}
                              className="p-2.5 bg-[#0D0D10] border border-[#222126] rounded-sm text-xs space-y-0.5"
                            >
                              <div className="flex justify-between text-[11px] text-[#9E9992]">
                                <span className="text-[#EAE6DD] font-medium">
                                  {ov.reviewer} ·{' '}
                                  {formatOverrideDecisionLabel(ov.decision)}
                                </span>
                                <span className="font-mono">{ov.timestamp}</span>
                              </div>
                              <p className="text-[#C6C1B9]">{ov.reason}</p>
                            </li>
                          ))}
                        </ul>
                      )}

                      <form onSubmit={handleOverrideSubmit} className="space-y-2.5">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          <input
                            type="text"
                            placeholder="审校人姓名"
                            value={reviewer}
                            onChange={(e) => setReviewer(e.target.value)}
                            className="h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                          />
                          <select
                            value={decision}
                            onChange={(e) =>
                              setDecision(e.target.value as HumanOverrideDecision)
                            }
                            className="h-8 px-2 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                          >
                            <option value="request_rework">打回返修</option>
                            <option value="confirm_reject">确认驳回</option>
                            <option value="approve_exception">
                              特批放行（保留原判）
                            </option>
                          </select>
                        </div>
                        <div className="flex gap-2">
                          <input
                            type="text"
                            placeholder="输入覆盖或特批理由..."
                            value={reason}
                            onChange={(e) => setReason(e.target.value)}
                            className="flex-1 h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
                          />
                          <button
                            type="submit"
                            disabled={submitting}
                            className="px-3.5 h-8 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm disabled:opacity-50 whitespace-nowrap"
                          >
                            记录人工覆盖（不改机器原判）
                          </button>
                        </div>
                        {overrideFeedback && (
                          <p className="text-[11px] text-[#9E9992]">
                            {overrideFeedback}
                          </p>
                        )}
                      </form>
                    </div>
                  </>
                ) : (
                  <p className="text-xs text-[#93B4D8]">
                    该资产尚未生成 verdict.json，请先运行 artharness check。
                  </p>
                )}
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
