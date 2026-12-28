from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .adapters import PreGateError, compile_3d_handoff, compile_prompt
from .delivery import build_delivery_bundle, evaluate_engine_import_gate
from .engine import append_human_override, load_spec
from .report import collect_project_summary
from .schemas import validate_harness_spec


class OverrideRequest(BaseModel):
    reviewer: str
    decision: str
    reason: str


class CompilePromptRequest(BaseModel):
    spec_path: str
    tool: str
    asset_type: str
    subject: str
    seed: int | None = None
    rework_adjustments: list[str] | None = None


class Compile3dHandoffRequest(BaseModel):
    spec_path: str
    tool: str
    asset_type: str
    parent_2d_path: str | None = None
    subject: str = ""


class VerifyImportRequest(BaseModel):
    target_path: str
    engine: str = "godot"
    spec_path: str | None = None
    strict: bool = True
    require_implicit_label: bool = False


def _find_verdict_path(assets_dir: Path, asset_id: str) -> Path | None:
    if not assets_dir.exists():
        return None
    for vrd_path in assets_dir.rglob("verdict.json"):
        try:
            data = json.loads(vrd_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("asset_id") == asset_id:
            return vrd_path
    return None


def create_app(root_dir: Path | None = None) -> FastAPI:
    root = (root_dir or Path.cwd()).resolve()
    app = FastAPI(title="ArtHarness Local API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "root": str(root), "version": "0.1.0"}

    @app.get("/api/specs")
    def list_specs() -> dict[str, Any]:
        specs_dir = root / "harness" / "styles"
        items: list[dict[str, Any]] = []
        if specs_dir.exists():
            for path in sorted(specs_dir.glob("*.yaml")):
                try:
                    data = yaml.safe_load(path.read_text(encoding="utf-8"))
                    errors = validate_harness_spec(data) if isinstance(data, dict) else ["invalid yaml"]
                    items.append(
                        {
                            "path": str(path.relative_to(root)),
                            "id": data.get("id") if isinstance(data, dict) else path.stem,
                            "name": data.get("name") if isinstance(data, dict) else path.stem,
                            "version": data.get("version") if isinstance(data, dict) else "",
                            "status": data.get("status") if isinstance(data, dict) else "draft",
                            "valid": len(errors) == 0,
                            "errors": errors,
                            "spec": data if isinstance(data, dict) else None,
                        }
                    )
                except Exception as exc:
                    items.append(
                        {
                            "path": str(path.relative_to(root)),
                            "id": path.stem,
                            "name": path.stem,
                            "version": "",
                            "status": "draft",
                            "valid": False,
                            "errors": [str(exc)],
                            "spec": None,
                        }
                    )
        return {"specs": items}

    @app.get("/api/assets")
    def list_assets() -> dict[str, Any]:
        assets_dir = root / "assets"
        discovered: dict[Path, dict[str, Any]] = {}
        if assets_dir.exists():
            for prov_path in sorted(assets_dir.rglob("provenance.json")):
                entry = discovered.setdefault(prov_path.parent, {"dir": str(prov_path.parent.relative_to(root))})
                entry["provenance"] = json.loads(prov_path.read_text(encoding="utf-8"))
            for vrd_path in sorted(assets_dir.rglob("verdict.json")):
                entry = discovered.setdefault(vrd_path.parent, {"dir": str(vrd_path.parent.relative_to(root))})
                entry["verdict"] = json.loads(vrd_path.read_text(encoding="utf-8"))

        items: list[dict[str, Any]] = []
        for entry in discovered.values():
            prov = entry.get("provenance")
            vrd = entry.get("verdict")
            items.append(
                {
                    "asset_id": (vrd or prov or {}).get("asset_id", Path(entry["dir"]).name),
                    "asset_type": (vrd or prov or {}).get("asset_type", "unknown"),
                    "harness_ref": (vrd or prov or {}).get("harness_ref", ""),
                    "dir": entry["dir"],
                    "provenance": prov,
                    "verdict": vrd,
                }
            )
        return {"assets": items}

    @app.get("/api/catalog")
    def get_catalog() -> dict[str, Any]:
        cat_dir = root / "harness" / "catalog"
        tools: list[dict[str, Any]] = []
        references: list[dict[str, Any]] = []
        if (cat_dir / "tools.yaml").exists():
            data = yaml.safe_load((cat_dir / "tools.yaml").read_text(encoding="utf-8"))
            tools = data.get("items", []) if isinstance(data, dict) else []
        if (cat_dir / "references.yaml").exists():
            data = yaml.safe_load((cat_dir / "references.yaml").read_text(encoding="utf-8"))
            references = data.get("items", []) if isinstance(data, dict) else []
        return {"tools": tools, "references": references}

    @app.get("/api/report")
    def get_report() -> dict[str, Any]:
        return collect_project_summary(root / "assets")

    @app.post("/api/compile-prompt")
    def post_compile_prompt(payload: CompilePromptRequest) -> dict[str, Any]:
        spec_path = (root / payload.spec_path).resolve()
        if root not in spec_path.parents and spec_path != root:
            raise HTTPException(status_code=400, detail="spec_path must reside inside project root")
        if not spec_path.exists():
            raise HTTPException(status_code=404, detail=f"Spec not found: {payload.spec_path}")
        try:
            spec = load_spec(spec_path)
            compiled = compile_prompt(
                spec,
                tool=payload.tool,
                asset_type=payload.asset_type,
                subject=payload.subject,
                seed=payload.seed,
                rework_adjustments=payload.rework_adjustments,
                spec_dir=spec_path.parent,
            )
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "compiled": compiled.to_dict()}

    @app.post("/api/compile-3d-handoff")
    def post_compile_3d_handoff(payload: Compile3dHandoffRequest) -> dict[str, Any]:
        spec_path = (root / payload.spec_path).resolve()
        if root not in spec_path.parents and spec_path != root:
            raise HTTPException(status_code=400, detail="spec_path must reside inside project root")
        if not spec_path.exists():
            raise HTTPException(status_code=404, detail=f"Spec not found: {payload.spec_path}")

        parent_2d: Path | None = None
        if payload.parent_2d_path:
            candidate = (root / payload.parent_2d_path).resolve()
            if root not in candidate.parents and candidate != root:
                raise HTTPException(
                    status_code=400, detail="parent_2d_path must reside inside project root"
                )
            parent_2d = candidate

        try:
            spec = load_spec(spec_path)
            handoff = compile_3d_handoff(
                spec,
                tool=payload.tool,
                asset_type=payload.asset_type,
                parent_2d=parent_2d,
                subject=payload.subject,
                spec_dir=spec_path.parent,
            )
        except PreGateError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "handoff": handoff}

    @app.post("/api/assets/{asset_id}/override")
    def post_override(asset_id: str, payload: OverrideRequest) -> dict[str, Any]:
        vrd_path = _find_verdict_path(root / "assets", asset_id)
        if vrd_path is None:
            raise HTTPException(status_code=404, detail=f"verdict.json not found for asset_id={asset_id}")
        try:
            updated = append_human_override(
                vrd_path,
                reviewer=payload.reviewer,
                decision=payload.decision,
                reason=payload.reason,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "verdict": updated}

    @app.post("/api/verify-import")
    def post_verify_import(payload: VerifyImportRequest) -> dict[str, Any]:
        target = (root / payload.target_path).resolve()
        if root not in target.parents and target != root:
            raise HTTPException(status_code=400, detail="target_path must reside inside project root")

        spec = None
        if payload.spec_path:
            spec_path = (root / payload.spec_path).resolve()
            if root not in spec_path.parents and spec_path != root:
                raise HTTPException(status_code=400, detail="spec_path must reside inside project root")
            if not spec_path.exists():
                raise HTTPException(status_code=404, detail=f"Spec not found: {payload.spec_path}")
            try:
                spec = load_spec(spec_path)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        try:
            result = evaluate_engine_import_gate(
                target,
                target_engine=payload.engine,
                spec=spec,
                strict=payload.strict,
                require_implicit_label=payload.require_implicit_label,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "gate": result}

    @app.get("/api/delivery-preview")
    def get_delivery_preview(engine: str = "godot") -> dict[str, Any]:
        try:
            manifest = build_delivery_bundle(
                root / "assets",
                output_dir=None,
                target_engine=engine,
                dry_run=True,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "manifest": manifest}

    return app
