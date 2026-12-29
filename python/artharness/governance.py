from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .schemas import validate_catalog, validate_harness_spec

MAX_KERNEL_LOC = 5500

FORBIDDEN_PATHS = (
    "src",
    "package.json",
    "vite.config.ts",
    "python/artharness/server.py",
    "python/artharness/loop.py",
    "python/artharness/adapters",
)

FORBIDDEN_DEPS = (
    "fastapi",
    "uvicorn",
    "openai",
    "anthropic",
    "google-genai",
    "torch",
    "diffusers",
)

REQUIRED_AGENT_SECTIONS = (
    "## Role",
    "## Owns",
    "## Boundaries",
    "## Skills & Commands",
)


@dataclass
class GovernanceReport:
    ok: bool
    kernel_loc: int
    max_kernel_loc: int
    specs_checked: int
    catalogs_checked: int
    agents_checked: int
    skills_checked: int
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "kernel_loc": self.kernel_loc,
            "max_kernel_loc": self.max_kernel_loc,
            "specs_checked": self.specs_checked,
            "catalogs_checked": self.catalogs_checked,
            "agents_checked": self.agents_checked,
            "skills_checked": self.skills_checked,
            "errors": self.errors,
        }


def _parse_frontmatter(text: str) -> dict[str, Any] | None:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not match:
        return None
    data = yaml.safe_load(match.group(1))
    return data if isinstance(data, dict) else None


def run_self_check(repo_root: Path) -> GovernanceReport:
    """Validate low-code boundaries, YAML specs, JSON schemas, agent contracts, and skills."""
    root = repo_root.resolve()
    errors: list[str] = []

    # 1. Low-code & anti-bloat guardrails
    for rel in FORBIDDEN_PATHS:
        if (root / rel).exists():
            errors.append(f"forbidden_bloat_path: '{rel}' violates low-code harness boundary")

    pyproject_path = root / "pyproject.toml"
    if pyproject_path.exists():
        pyproject_text = pyproject_path.read_text(encoding="utf-8").lower()
        for dep in FORBIDDEN_DEPS:
            if re.search(rf'["\']{re.escape(dep)}\b', pyproject_text):
                errors.append(
                    f"forbidden_dependency: '{dep}' in pyproject.toml violates minimal kernel rule"
                )
    else:
        errors.append("missing_file: pyproject.toml")

    kernel_dir = root / "python" / "artharness"
    kernel_loc = 0
    if kernel_dir.exists():
        for py_file in sorted(kernel_dir.rglob("*.py")):
            kernel_loc += len(py_file.read_text(encoding="utf-8").splitlines())
    if kernel_loc > MAX_KERNEL_LOC:
        errors.append(
            f"low_code_budget_exceeded: python/artharness has {kernel_loc} LOC (max {MAX_KERNEL_LOC})"
        )

    # 2. JSON Schemas, YAML Specs & Catalogs
    schemas_dir = root / "harness" / "schemas"
    for schema_file in sorted(schemas_dir.glob("*.json")):
        try:
            json.loads(schema_file.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"invalid_schema:{schema_file.name}: {exc}")

    specs_checked = 0
    for spec_file in sorted((root / "harness" / "styles").glob("*.yaml")):
        specs_checked += 1
        data = yaml.safe_load(spec_file.read_text(encoding="utf-8"))
        spec_errs = validate_harness_spec(data)
        for err in spec_errs:
            errors.append(f"spec:{spec_file.name}: {err}")
    if specs_checked == 0:
        errors.append("missing_specs: no YAML files found in harness/styles/")

    catalogs_checked = 0
    for cat_file in sorted((root / "harness" / "catalog").glob("*.yaml")):
        catalogs_checked += 1
        data = yaml.safe_load(cat_file.read_text(encoding="utf-8"))
        cat_errs = validate_catalog(data)
        for err in cat_errs:
            errors.append(f"catalog:{cat_file.name}: {err}")

    # 3. Root AGENTS.md, Agent Contracts & Skills
    if not (root / "AGENTS.md").exists():
        errors.append("missing_file: AGENTS.md at repository root")

    agents_dir = root / "harness" / "agents"
    agents_checked = 0
    if not agents_dir.exists():
        errors.append("missing_dir: harness/agents/")
    else:
        for agent_file in sorted(agents_dir.glob("*.md")):
            agents_checked += 1
            body = agent_file.read_text(encoding="utf-8")
            for section in REQUIRED_AGENT_SECTIONS:
                if section not in body:
                    errors.append(
                        f"agent_contract:{agent_file.name}: missing required section '{section}'"
                    )
        if agents_checked == 0:
            errors.append("missing_agents: no agent contracts found in harness/agents/")

    skills_dir = root / ".agents" / "skills"
    skills_checked = 0
    if not skills_dir.exists():
        errors.append("missing_dir: .agents/skills/")
    else:
        for skill_subdir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            skill_md = skill_subdir / "SKILL.md"
            if not skill_md.exists():
                errors.append(f"skill:{skill_subdir.name}: missing SKILL.md")
                continue
            skills_checked += 1
            text = skill_md.read_text(encoding="utf-8")
            fm = _parse_frontmatter(text)
            if fm is None:
                errors.append(f"skill:{skill_subdir.name}: missing or invalid YAML frontmatter")
                continue
            name = str(fm.get("name", "")).strip()
            desc = str(fm.get("description", "")).strip()
            if not name:
                errors.append(f"skill:{skill_subdir.name}: frontmatter missing 'name'")
            elif name != skill_subdir.name:
                errors.append(
                    f"skill:{skill_subdir.name}: frontmatter name '{name}' != directory name"
                )
            if not desc:
                errors.append(f"skill:{skill_subdir.name}: frontmatter missing 'description'")
        if skills_checked == 0:
            errors.append("missing_skills: no skills found in .agents/skills/")

    return GovernanceReport(
        ok=len(errors) == 0,
        kernel_loc=kernel_loc,
        max_kernel_loc=MAX_KERNEL_LOC,
        specs_checked=specs_checked,
        catalogs_checked=catalogs_checked,
        agents_checked=agents_checked,
        skills_checked=skills_checked,
        errors=errors,
    )
