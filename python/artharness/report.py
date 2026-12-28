from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path
from typing import Any

from .engine import evaluate_asset, load_spec


def _discover_asset_dirs(assets_dir: Path) -> list[Path]:
    found: list[Path] = []
    if not assets_dir.exists():
        return found
    for prov_or_vrd in assets_dir.rglob("provenance.json"):
        if prov_or_vrd.parent not in found:
            found.append(prov_or_vrd.parent)
    for vrd in assets_dir.rglob("verdict.json"):
        if vrd.parent not in found:
            found.append(vrd.parent)
    return sorted(found)


def collect_project_summary(assets_dir: Path) -> dict[str, Any]:
    asset_dirs = _discover_asset_dirs(assets_dir)
    status_counts: Counter[str] = Counter()
    rule_fail_counts: Counter[str] = Counter()
    extractor_durations: dict[str, list[float]] = {}
    with_provenance = 0
    with_verdict = 0
    rows: list[dict[str, Any]] = []

    for adir in asset_dirs:
        prov_path = adir / "provenance.json"
        vrd_path = adir / "verdict.json"
        prov = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else None
        vrd = json.loads(vrd_path.read_text(encoding="utf-8")) if vrd_path.exists() else None

        if prov is not None:
            with_provenance += 1
        if vrd is not None:
            with_verdict += 1
            status_counts[vrd["overall_status"]] += 1
            for rr in vrd.get("rule_results", []):
                if rr["status"] in ("fail", "warn"):
                    rule_fail_counts[rr["rule_id"]] += 1
                extractor_durations.setdefault(rr["extractor"], []).append(
                    float(rr.get("duration_ms", 0.0))
                )
        else:
            status_counts["untested"] += 1

        rows.append(
            {
                "asset_id": (vrd or prov or {}).get("asset_id", adir.name),
                "asset_type": (vrd or prov or {}).get("asset_type", "unknown"),
                "harness_ref": (vrd or prov or {}).get("harness_ref", ""),
                "overall_status": vrd["overall_status"] if vrd else "untested",
                "has_provenance": prov is not None,
                "override_count": len(vrd.get("human_overrides", [])) if vrd else 0,
            }
        )

    total = len(asset_dirs)
    coverage = round((with_provenance / total) * 100.0, 1) if total > 0 else 0.0
    mean_durations = {
        k: round(sum(v) / len(v), 2) for k, v in sorted(extractor_durations.items()) if v
    }

    return {
        "total_assets": total,
        "with_provenance": with_provenance,
        "with_verdict": with_verdict,
        "provenance_coverage_pct": coverage,
        "status_counts": dict(status_counts),
        "top_issue_rules": rule_fail_counts.most_common(10),
        "mean_extractor_ms": mean_durations,
        "assets": rows,
    }


def format_report(summary: dict[str, Any], fmt: str = "md") -> str:
    if fmt == "json":
        return json.dumps(summary, ensure_ascii=False, indent=2)
    if fmt == "html":
        rows_html = "\n".join(
            f"<tr><td>{html.escape(r['asset_id'])}</td>"
            f"<td>{html.escape(r['asset_type'])}</td>"
            f"<td>{html.escape(r['harness_ref'])}</td>"
            f"<td>{html.escape(r['overall_status'])}</td>"
            f"<td>{'yes' if r['has_provenance'] else 'no'}</td>"
            f"<td>{r['override_count']}</td></tr>"
            for r in summary["assets"]
        )
        return (
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<title>ArtHarness Report</title>"
            "<body style='font-family:system-ui;background:#0a0a0b;color:#f4f1ea;padding:24px'>"
            f"<h1>ArtHarness 资产门禁报告</h1>"
            f"<p>总资产：{summary['total_assets']} · 溯源覆盖率：{summary['provenance_coverage_pct']}% · "
            f"状态分布：{html.escape(json.dumps(summary['status_counts'], ensure_ascii=False))}</p>"
            "<table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;border-color:#26252b'>"
            "<thead><tr><th>Asset ID</th><th>Type</th><th>Harness</th><th>Status</th><th>Provenance</th><th>Overrides</th></tr></thead>"
            f"<tbody>{rows_html}</tbody></table></body></html>"
        )

    lines = [
        "# ArtHarness 资产门禁报告",
        "",
        f"- **总资产数**：{summary['total_assets']}",
        f"- **溯源覆盖率**：{summary['provenance_coverage_pct']}%（{summary['with_provenance']} / {summary['total_assets']}）",
        f"- **状态分布**：{json.dumps(summary['status_counts'], ensure_ascii=False)}",
        "",
        "## 高频告警 / 失败规则",
        "",
    ]
    if summary["top_issue_rules"]:
        for rule_id, count in summary["top_issue_rules"]:
            lines.append(f"- `{rule_id}`：{count} 次")
    else:
        lines.append("- 暂无失败或警告规则")

    lines.extend(["", "## 资产明细", "", "| Asset ID | Type | Harness | Status | Provenance | Overrides |", "|---|---|---|---|---|---|"])
    for r in summary["assets"]:
        lines.append(
            f"| `{r['asset_id']}` | {r['asset_type']} | `{r['harness_ref']}` | "
            f"**{r['overall_status']}** | {'yes' if r['has_provenance'] else 'no'} | {r['override_count']} |"
        )
    return "\n".join(lines)


def evaluate_gold_set(
    manifest_path: Path,
    spec_path: Path,
    *,
    offline: bool = True,
) -> dict[str, Any]:
    spec = load_spec(spec_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = manifest.get("items", [])
    base_dir = manifest_path.parent

    agreed = 0
    false_positives = 0
    false_negatives = 0
    untested = 0
    rule_hits: Counter[str] = Counter()
    results: list[dict[str, Any]] = []

    for item in items:
        img_path = base_dir / item["file"]
        human = item["human_label"]
        verdict = evaluate_asset(
            img_path,
            spec,
            asset_type=item["asset_type"],
            asset_id=img_path.stem,
            spec_dir=spec_path.parent,
            offline=offline,
        )
        sys_status = verdict["overall_status"]
        if sys_status == "untested":
            untested += 1
        elif human == "pass" and sys_status in ("pass", "warn"):
            agreed += 1
        elif human == "reject" and sys_status == "fail":
            agreed += 1
        elif human == "pass" and sys_status == "fail":
            false_positives += 1
        elif human == "reject" and sys_status in ("pass", "warn"):
            false_negatives += 1

        for rr in verdict["rule_results"]:
            if rr["status"] in ("fail", "warn"):
                rule_hits[rr["rule_id"]] += 1

        results.append(
            {
                "file": item["file"],
                "asset_type": item["asset_type"],
                "human_label": human,
                "system_status": sys_status,
                "failed_rules": [r["rule_id"] for r in verdict["rule_results"] if r["status"] == "fail"],
            }
        )

    total = len(items)
    evaluated_decided = max(1, total - untested)
    return {
        "total_items": total,
        "untested_count": untested,
        "agreement_rate": round(agreed / evaluated_decided, 4) if total else 0.0,
        "false_positive_rate": round(false_positives / evaluated_decided, 4) if total else 0.0,
        "false_negative_rate": round(false_negatives / evaluated_decided, 4) if total else 0.0,
        "untested_rate": round(untested / total, 4) if total else 0.0,
        "rule_hit_counts": dict(rule_hits),
        "items": results,
    }
