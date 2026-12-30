from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .engine import evaluate_asset, load_spec
from .utils import find_asset_card, load_asset_card, repo_root


def _discover_asset_dirs(assets_dir: Path, *, include_history: bool = False) -> list[Path]:
    found: list[Path] = []
    if not assets_dir.exists():
        return found
    logical_roots: set[Path] = set()
    for card_path in sorted(assets_dir.rglob("asset.yaml")):
        lroot = card_path.parent
        logical_roots.add(lroot)
        card = load_asset_card(lroot) or {}
        rev_root = lroot / "revisions"
        if include_history and rev_root.exists():
            for rdir in sorted(p for p in rev_root.iterdir() if p.is_dir()):
                if (rdir / "provenance.json").exists() or (rdir / "verdict.json").exists():
                    found.append(rdir)
        elif isinstance(card.get("active_rev"), str):
            active = rev_root / card["active_rev"]
            if active.exists():
                found.append(active)
    for fname in ("provenance.json", "verdict.json"):
        for marker in assets_dir.rglob(fname):
            adir = marker.parent
            if adir not in found and not any(lr in adir.parents for lr in logical_roots):
                found.append(adir)
    return sorted(found)


def collect_project_summary(assets_dir: Path, *, include_history: bool = False) -> dict[str, Any]:
    asset_dirs = _discover_asset_dirs(assets_dir, include_history=include_history)
    status_counts: Counter[str] = Counter()
    rule_fail_counts: Counter[str] = Counter()
    extractor_durations: dict[str, list[float]] = {}
    with_provenance = 0
    with_verdict = 0
    rows: list[dict[str, Any]] = []

    first_pass_total = 0
    first_pass_passed = 0
    first_pass_passed_or_warn = 0

    by_tool_raw: dict[str, dict[str, int]] = {}
    by_batch_raw: dict[str, list[dict[str, Any]]] = {}
    metric_series: dict[str, list[float]] = {}

    for adir in asset_dirs:
        prov_path = adir / "provenance.json"
        vrd_path = adir / "verdict.json"
        prov = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else None
        vrd = json.loads(vrd_path.read_text(encoding="utf-8")) if vrd_path.exists() else None
        card_root, card = find_asset_card(adir)

        overall_status = vrd["overall_status"] if vrd else "untested"
        gen = (prov or {}).get("generator", {}) if isinstance(prov, dict) else {}
        tool = str(gen.get("tool") or "unknown")
        batch_id = gen.get("batch_id")
        attempt_index = gen.get("attempt_index")
        parent_asset_id = (prov or {}).get("parent_asset_id")
        is_first_pass = attempt_index == 1 or (attempt_index is None and parent_asset_id is None)

        if prov is not None:
            with_provenance += 1
        if vrd is not None:
            with_verdict += 1
            status_counts[overall_status] += 1
            for rr in vrd.get("rule_results", []):
                if rr["status"] in ("fail", "warn"):
                    rule_fail_counts[rr["rule_id"]] += 1
                extractor_durations.setdefault(rr["extractor"], []).append(float(rr.get("duration_ms", 0.0)))
                val = rr.get("actual_value")
                if isinstance(val, (int, float)) and not isinstance(val, bool) and rr.get("metric") in (
                    "median_ciede2000_to_palette", "ciede2000_to_palette", "clipped_black_ratio", "foreground_fill_ratio"
                ):
                    metric_series.setdefault(str(rr["metric"]), []).append(float(val))
        else:
            status_counts["untested"] += 1

        tool_bucket = by_tool_raw.setdefault(tool, {"total": 0, "first_pass_total": 0, "first_pass_passed": 0})
        tool_bucket["total"] += 1
        if is_first_pass:
            first_pass_total += 1
            tool_bucket["first_pass_total"] += 1
            if overall_status == "pass":
                first_pass_passed += 1
                first_pass_passed_or_warn += 1
                tool_bucket["first_pass_passed"] += 1
            elif overall_status == "warn":
                first_pass_passed_or_warn += 1

        if batch_id:
            by_batch_raw.setdefault(str(batch_id), []).append(
                {"attempt_index": attempt_index if attempt_index is not None else 1, "overall_status": overall_status}
            )

        revisions_hist: list[dict[str, Any]] = []
        if card and card_root is not None:
            act = card.get("active_rev")
            for item in card.get("revisions", []):
                rv_vrd = card_root / "revisions" / item["rev"] / "verdict.json"
                rv_st = json.loads(rv_vrd.read_text(encoding="utf-8")).get("overall_status", "untested") if rv_vrd.exists() else "untested"
                revisions_hist.append({**item, "active": item["rev"] == act, "overall_status": rv_st})

        rows.append({
            "asset_id": (vrd or prov or {}).get("asset_id", adir.name),
            "asset_type": (vrd or prov or {}).get("asset_type", "unknown"),
            "rev": adir.name if adir.parent.name == "revisions" else None,
            "lifecycle": (card or {}).get("lifecycle"),
            "stage": (card or {}).get("stage"),
            "tags": list((card or {}).get("tags", [])) if card else [],
            "revisions": revisions_hist,
            "harness_ref": (vrd or prov or {}).get("harness_ref", ""),
            "tool": tool, "batch_id": batch_id, "attempt_index": attempt_index,
            "overall_status": overall_status, "has_provenance": prov is not None,
            "override_count": len(vrd.get("human_overrides", [])) if vrd else 0,
        })

    total = len(asset_dirs)
    coverage = round((with_provenance / total) * 100.0, 1) if total > 0 else 0.0
    mean_durations = {k: round(sum(v) / len(v), 2) for k, v in sorted(extractor_durations.items()) if v}
    first_pass_stats = {
        "total_first_pass": first_pass_total, "passed_first_pass": first_pass_passed,
        "passed_or_warn_first_pass": first_pass_passed_or_warn,
        "first_pass_rate_pct": round((first_pass_passed / first_pass_total) * 100.0, 1) if first_pass_total > 0 else 0.0,
        "first_pass_or_warn_rate_pct": round((first_pass_passed_or_warn / first_pass_total) * 100.0, 1) if first_pass_total > 0 else 0.0,
    }
    by_tool = {
        t: {**stats, "first_pass_rate_pct": round((stats["first_pass_passed"] / stats["first_pass_total"]) * 100.0, 1) if stats["first_pass_total"] > 0 else 0.0}
        for t, stats in sorted(by_tool_raw.items())
    }
    by_batch = {
        bid: {
            "attempts": len(ordered := sorted(entries, key=lambda e: int(e["attempt_index"]))),
            "first_pass_succeeded": ordered[0]["overall_status"] == "pass",
            "final_status": ordered[-1]["overall_status"],
        }
        for bid, entries in sorted(by_batch_raw.items())
    }
    batch_consistency: dict[str, Any] = {}
    for m_name, vals in sorted(metric_series.items()):
        avg = sum(vals) / len(vals)
        std = (sum((x - avg) ** 2 for x in vals) / len(vals)) ** 0.5
        batch_consistency[m_name] = {"count": len(vals), "mean": round(avg, 3), "std": round(std, 3), "spread": round(max(vals) - min(vals), 3)}
    pal_std = max(
        batch_consistency.get("median_ciede2000_to_palette", {}).get("std", 0.0),
        batch_consistency.get("ciede2000_to_palette", {}).get("std", 0.0),
    )
    batch_consistency["high_style_variance"] = bool(pal_std > 6.0)

    return {
        "total_assets": total, "with_provenance": with_provenance, "with_verdict": with_verdict,
        "provenance_coverage_pct": coverage, "status_counts": dict(status_counts),
        "top_issue_rules": rule_fail_counts.most_common(10), "mean_extractor_ms": mean_durations,
        "first_pass_stats": first_pass_stats, "by_tool": by_tool, "by_batch": by_batch,
        "batch_consistency": batch_consistency, "assets": rows,
    }


def format_report(summary: dict[str, Any], fmt: str = "md") -> str:
    if fmt == "json":
        return json.dumps(summary, ensure_ascii=False, indent=2)

    fps = summary["first_pass_stats"]
    if fmt == "html":
        tpl = (repo_root() / "harness" / "templates" / "report-board.html").read_text(encoding="utf-8")
        safe_json = json.dumps(summary, ensure_ascii=False).replace("</", "<\\/")
        return tpl.replace("/*__ARTHARNESS_DATA__*/{}", safe_json, 1)

    lines = [
        "# ArtHarness 资产门禁报告", "",
        f"- **总资产数**：{summary['total_assets']}",
        f"- **溯源覆盖率**：{summary['provenance_coverage_pct']}%（{summary['with_provenance']} / {summary['total_assets']}）",
        f"- **一次通过率（P2）**：{fps['first_pass_rate_pct']}%（{fps['passed_first_pass']} / {fps['total_first_pass']}，含 warn：{fps['first_pass_or_warn_rate_pct']}%）",
        f"- **状态分布**：{json.dumps(summary['status_counts'], ensure_ascii=False)}",
        "", "## 批次横向一致性", "",
    ]
    bc = summary.get("batch_consistency", {})
    for k, v in bc.items():
        if isinstance(v, dict):
            lines.append(f"- `{k}`：n={v['count']}, mean={v['mean']}, std={v['std']}, spread={v['spread']}")
    lines.append(f"- **风格离散告警**：{'⚠️ high_style_variance' if bc.get('high_style_variance') else '正常'}")
    lines.extend(["", "## 分工具统计", ""])
    if summary["by_tool"]:
        for tool_name, stats in summary["by_tool"].items():
            lines.append(
                f"- `{tool_name}`：共 {stats['total']} 项，首次尝试 {stats['first_pass_total']} 项，"
                f"一次通过 {stats['first_pass_passed']} 项（{stats['first_pass_rate_pct']}%）"
            )
    else:
        lines.append("- 暂无工具数据")

    lines.extend(["", "## 高频告警 / 失败规则", ""])
    if summary["top_issue_rules"]:
        for rule_id, count in summary["top_issue_rules"]:
            lines.append(f"- `{rule_id}`：{count} 次")
    else:
        lines.append("- 暂无失败或警告规则")

    lines.extend(["", "## 资产明细", "", "| Asset ID | Type | Tool | Harness | Status | Provenance | Overrides |", "|---|---|---|---|---|---|---|"])
    for r in summary["assets"]:
        lines.append(
            f"| `{r['asset_id']}` | {r['asset_type']} | {r.get('tool', 'unknown')} | `{r['harness_ref']}` | "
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
    attribution_checked = 0
    attribution_hits = 0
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
        failed_ids = [r["rule_id"] for r in verdict["rule_results"] if r["status"] == "fail"]
        if sys_status == "untested":
            untested += 1
        elif human == "pass" and sys_status in ("pass", "warn"):
            agreed += 1
        elif human == "reject" and sys_status == "fail":
            agreed += 1
            expected_rules = [
                str(r) for r in item.get("failed_reasons", []) if str(r).startswith("G-")
            ]
            if expected_rules:
                attribution_checked += 1
                if set(expected_rules) & set(failed_ids):
                    attribution_hits += 1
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
                "failed_rules": failed_ids,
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
        "rule_attribution_accuracy": (
            round(attribution_hits / attribution_checked, 4) if attribution_checked > 0 else None
        ),
        "rule_attribution_checked": attribution_checked,
        "rule_hit_counts": dict(rule_hits),
        "items": results,
    }
