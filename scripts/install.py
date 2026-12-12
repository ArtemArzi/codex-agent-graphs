#!/usr/bin/env python3
"""Install and verify Codex workflows in WSL CLI and Codex Desktop homes."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any, Callable


REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"
AGENTS_ROOT = REPO_ROOT / "agents"
GRAPH_RUNTIME_ROOT = REPO_ROOT / "agent-graph-runtime"
GRAPH_RUNTIME_TARGET = "agent-graph-runtime"
GLOBAL_POLICY_SOURCE = REPO_ROOT / "policies" / "development-recovery.md"
DISCOVERY_POLICY_SOURCE = REPO_ROOT / "policies" / "large-codebase-discovery.md"
ORCHESTRATION_POLICY_SOURCE = REPO_ROOT / "policies" / "orchestration.md"
SKILLS = (
    "agent-introspection-debugging",
    "market-research",
    "production-audit",
    "verification-loop",
    "ai-regression-testing",
    "agentic-engineering",
    "blueprint",
    "configure-ecc",
    "continuous-agent-loop",
    "data-scraper-agent",
    "ecc-tools-cost-audit",
    "prompt-optimizer",
    "security-scan",
    "skill-stocktake",
    "token-budget-advisor",
    "writing-for-agents",
    "retro",
    "to-questionnaire",
    "pr",
    "grilling",
    "grill-me",
    "grill-with-docs",
    "domain-modeling",
    "codebase-design",
    "improve-codebase-architecture",
    "agent-graph-builder",
    "continuous-improvement",
    "development-recovery",
    "project-start",
    "cloud-project-copy",
    "research",
    "task-delivery",
    "chat-coordination",
    "software-factory",
    "deployment",
    "product-care",
    "website-standards",
    "web-measurement",
    "reliable-leads",
    "seo",
    "ai-search-visibility",
    "interface-clarity",
)
# Preserve host-specific availability; do not introduce this legacy browser
# workflow into a home that did not already select it.
OPTIONAL_EXISTING_SKILLS = ("playwright-interactive",)
UNCHECKED_PREIMAGE = object()
_routing_spec = importlib.util.spec_from_file_location("codex_model_routing", REPO_ROOT / "scripts/model_routing.py")
assert _routing_spec and _routing_spec.loader
routing = importlib.util.module_from_spec(_routing_spec)
_routing_spec.loader.exec_module(routing)
AGENT_ROLES = tuple(routing.load_policy()["roles"])
NATIVE_ROLES = {role for role, spec in routing.load_policy()["roles"].items() if "/native/" in spec["template"]}
BLOCK_START = "# BEGIN codex-agent-graphs: graph agents"
BLOCK_END = "# END codex-agent-graphs: graph agents"
LEGACY_BLOCK_START = "# BEGIN codex-agent-graphs: research agents"
LEGACY_BLOCK_END = "# END codex-agent-graphs: research agents"
POLICY_BLOCK_START = "<!-- BEGIN codex-development-recovery -->"
POLICY_BLOCK_END = "<!-- END codex-development-recovery -->"
DISCOVERY_POLICY_BLOCK_START = "<!-- BEGIN codex-large-codebase-discovery -->"
DISCOVERY_POLICY_BLOCK_END = "<!-- END codex-large-codebase-discovery -->"
ORCHESTRATION_POLICY_BLOCK_START = "<!-- BEGIN codex-orchestration -->"
ORCHESTRATION_POLICY_BLOCK_END = "<!-- END codex-orchestration -->"
# Only this audited unmarked policy may be adopted automatically. Unknown local
# edits are never removed just because they share a heading.
LEGACY_ORCHESTRATION_SHA256 = "1e0afaf5c6a78ca52ecb08e4c0262d1704a069e328e26377de947c86457b3da9"
MANAGED_RE = re.compile(
    rf"(?ms)^\s*(?:{re.escape(BLOCK_START)}|{re.escape(LEGACY_BLOCK_START)})\n.*?^\s*(?:{re.escape(BLOCK_END)}|{re.escape(LEGACY_BLOCK_END)})\n?"
)
POLICY_MANAGED_RE = re.compile(
    rf"(?ms)^[ \t]*{re.escape(POLICY_BLOCK_START)}[ \t]*\r?\n.*?"
    rf"^[ \t]*{re.escape(POLICY_BLOCK_END)}[ \t]*(?:\r?\n|$)"
)
DISCOVERY_POLICY_MANAGED_RE = re.compile(
    rf"(?ms)^[ \t]*{re.escape(DISCOVERY_POLICY_BLOCK_START)}[ \t]*\r?\n.*?"
    rf"^[ \t]*{re.escape(DISCOVERY_POLICY_BLOCK_END)}[ \t]*(?:\r?\n|$)"
)
ORCHESTRATION_POLICY_MANAGED_RE = re.compile(
    rf"(?ms)^[ \t]*{re.escape(ORCHESTRATION_POLICY_BLOCK_START)}[ \t]*\r?\n.*?"
    rf"^[ \t]*{re.escape(ORCHESTRATION_POLICY_BLOCK_END)}[ \t]*(?:\r?\n|$)"
)
EXCLUDED_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store"}


class InstallError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest(root: Path) -> dict[str, str]:
    if not root.is_dir():
        raise InstallError(f"Missing source directory: {root}")
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in EXCLUDED_NAMES for part in relative.parts):
            continue
        if path.is_symlink():
            raise InstallError(f"Symlinks are not allowed in install sources: {path}")
        if path.is_file():
            files[relative.as_posix()] = sha256_file(path)
    return files


def path_status(source: Path, target: Path) -> str:
    if not target.exists():
        return "missing"
    if target.is_symlink() or not target.is_dir():
        return "drift"
    return "in-sync" if manifest(source) == manifest(target) else "drift"


def file_status(source: Path, target: Path) -> str:
    if not target.exists():
        return "missing"
    if target.is_symlink() or not target.is_file():
        return "drift"
    return "in-sync" if sha256_file(source) == sha256_file(target) else "drift"


def role_descriptions() -> dict[str, str]:
    descriptions = {
        "improvement_verifier": "Whole-candidate improvement acceptor only at the global complex-engineering/material-risk threshold; simple results use block_reviewer.",
        "project_docs_auditor": "Legacy v2 Project Start drift auditor.",
        "project_docs_curator": "Legacy v2 Project Start factual updater.",
        "project_docs_verifier": "Whole-result documentation acceptor only at the global complex-engineering/material-risk threshold; ordinary document review uses block_reviewer.",
        "research_planner": "Optional deep-research decomposition helper.",
        "research_scout": "Optional read-only deep-research branch scout.",
        "research_synthesizer": "Optional deep-research evidence synthesizer.",
        "research_verifier": "Whole-report acceptor only for complex engineering research or materially high-risk decisions; ordinary research review uses block_reviewer.",
        "task_explorer": "Optional read-only Task Delivery codebase explorer.",
        "task_worker": "Optional bounded Task Delivery implementation worker.",
        "task_plan_reviewer": "Whole-plan acceptor only for complex engineering or materially high-risk work; ordinary plans use block_reviewer.",
        "task_result_reviewer": "Whole-result acceptor for complex engineering or materially high-risk work; simple engineering uses block_reviewer.",
        "task_risk_reviewer": "Focused risk reviewer supporting independent acceptance.",
    }
    for role in NATIVE_ROLES:
        descriptions[role] = tomllib.loads(routing.role_template(role).read_text(encoding="utf-8"))["description"]
    return descriptions


def managed_block(extras: dict[str, dict] | None = None) -> str:
    lines = [BLOCK_START]
    descriptions = role_descriptions()
    for role in AGENT_ROLES:
        lines.extend(
            [
                "",
                f"[agents.{role}]",
                f'description = "{descriptions[role]}"',
                f'config_file = "./agents/{role}.toml"',
            ]
        )
        for key, value in (extras or {}).get(role, {}).items():
            lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    lines.extend(["", BLOCK_END, ""])
    return "\n".join(lines)


def exact_unmarked_managed_block() -> str:
    block = managed_block()
    body = block.removeprefix(f"{BLOCK_START}\n")
    return body.removesuffix(f"\n{BLOCK_END}\n").strip()


LEGACY_DEEP_DESCRIPTION = 'Rare Astra deep reviewer for exceptionally complex whole outcomes, unresolved material uncertainty or explicit deep review requests; ordinary review uses Sol roles.'


def migrate_deep_description(text: str) -> str:
    """Only adopt the released description on a canonical native registration."""
    entry = tomllib.loads(text).get("agents", {}).get("deep_reviewer")
    if entry is None:
        return text
    if not isinstance(entry, dict) or entry.get("config_file") not in (
            "./agents/deep_reviewer.toml", "agents/deep_reviewer.toml"):
        raise InstallError("Unmanaged deep reviewer registration")
    description = role_descriptions()["deep_reviewer"]
    if entry.get("description") == LEGACY_DEEP_DESCRIPTION:
        return routing.rewrite_fields(text, ("agents", "deep_reviewer"), {"description": description})
    if entry.get("description") not in (None, description):
        raise InstallError("Unmanaged deep reviewer description")
    return text


def config_with_block(original: str) -> str:
    try:
        parsed = tomllib.loads(original)
    except tomllib.TOMLDecodeError as exc:
        raise InstallError(f"Invalid original config TOML: {exc}") from exc
    original = migrate_deep_description(original)
    extras = {role: {"nickname_candidates": spec["nickname_candidates"]}
              for role, spec in parsed.get("agents", {}).items()
              if role in AGENT_ROLES and isinstance(spec, dict) and "nickname_candidates" in spec}
    # Only standalone structural comments are markers, never prompt examples.
    markers = {BLOCK_START: BLOCK_END, LEGACY_BLOCK_START: LEGACY_BLOCK_END}
    opened = None
    removed: set[int] = set()
    seen = 0
    for number, line in routing._structural_lines(original):
        token = line.strip()
        if token in markers:
            if opened is not None or seen:
                raise InstallError("Duplicate or nested managed config block")
            opened = (number, markers[token])
            seen += 1
        elif token in markers.values():
            if opened is None or token != opened[1]:
                raise InstallError("Mismatched managed config block")
            removed.update(range(opened[0], number + 1))
            opened = None
        elif any(marker in line for marker in (*markers, *markers.values())):
            raise InstallError("Embedded managed config marker")
    if opened is not None:
        raise InstallError("Unclosed managed config block")
    without_managed = "".join(line for number, line in enumerate(original.splitlines(keepends=True))
                              if number not in removed).rstrip()
    exact_unmarked = exact_unmarked_managed_block()
    if BLOCK_START not in original and without_managed.count(exact_unmarked) == 1:
        without_unmarked = without_managed.replace(exact_unmarked, "", 1).rstrip()
        adopted = routing.config_defaults(without_unmarked).rstrip() + "\n\n" + managed_block(extras)
        try:
            tomllib.loads(adopted)
        except tomllib.TOMLDecodeError as exc:
            raise InstallError(f"Adopted managed config would be invalid TOML: {exc}") from exc
        return adopted
    # Desktop may serialize the same registered roles without our comment markers.
    # Adopt graph-role tables only when their public description and relative path match.
    remaining_entries = tomllib.loads(without_managed).get("agents", {})
    equivalent = {
        role for role, description in role_descriptions().items()
        if isinstance(entry := remaining_entries.get(role), dict)
        and entry.get("description") == description
        and entry.get("config_file") in (f"./agents/{role}.toml", f"agents/{role}.toml")
        and not set(entry) - {"description", "config_file", "nickname_candidates"}
    }
    try:
        without_managed, _ = routing.adopt_native_registrations(
            without_managed, equivalent | NATIVE_ROLES | set(routing.load_policy().get("retired_roles", {})))
    except ValueError as exc:
        raise InstallError(str(exc)) from exc
    remaining = tomllib.loads(without_managed)
    for role in AGENT_ROLES:
        if role in remaining.get("agents", {}):
            raise InstallError(f"Unmanaged config already defines [agents.{role}]")
    candidate = routing.config_defaults(without_managed).rstrip() + "\n\n" + managed_block(extras)
    try:
        tomllib.loads(candidate)
    except tomllib.TOMLDecodeError as exc:
        raise InstallError(f"Managed config would be invalid TOML: {exc}") from exc
    return candidate


def config_status(codex_home: Path) -> str:
    config = codex_home / "config.toml"
    if config.is_symlink():
        raise InstallError(f"Symlinked config.toml is not managed automatically: {config}")
    original = config.read_text(encoding="utf-8") if config.exists() else ""
    return "in-sync" if original == config_with_block(original) else ("missing" if not config.exists() else "drift")


def policy_block(source: Path, start: str, end: str) -> str:
    if not source.is_file() or source.is_symlink():
        raise InstallError(f"Invalid global policy source: {source}")
    policy = source.read_text(encoding="utf-8").strip()
    if not policy:
        raise InstallError(f"Empty global policy source: {source}")
    managed_markers = (
        POLICY_BLOCK_START,
        POLICY_BLOCK_END,
        DISCOVERY_POLICY_BLOCK_START,
        DISCOVERY_POLICY_BLOCK_END,
        ORCHESTRATION_POLICY_BLOCK_START,
        ORCHESTRATION_POLICY_BLOCK_END,
        routing.POLICY_START,
        routing.POLICY_END,
    )
    if any(marker in policy for marker in managed_markers):
        raise InstallError(f"Global policy source contains a managed marker: {source}")
    return f"{start}\n{policy}\n{end}\n"


def global_policy_block() -> str:
    return policy_block(GLOBAL_POLICY_SOURCE, POLICY_BLOCK_START, POLICY_BLOCK_END)


def discovery_policy_block() -> str:
    return policy_block(
        DISCOVERY_POLICY_SOURCE,
        DISCOVERY_POLICY_BLOCK_START,
        DISCOVERY_POLICY_BLOCK_END,
    )


def agents_with_policy(original: str) -> str:
    if ORCHESTRATION_POLICY_BLOCK_START not in original and "# Global Codex Orchestration Policy" in original:
        # The legacy block occupies the document prefix, ending at the first
        # managed block. Preserve all following instructions byte-for-byte here.
        boundary = original.find("<!-- BEGIN ")
        prior = original if boundary < 0 else original[:boundary]
        if hashlib.sha256(prior.rstrip().encode("utf-8")).hexdigest() != LEGACY_ORCHESTRATION_SHA256:
            raise InstallError("Unrecognized local orchestration policy; inspect drift before adoption")
        original = "" if boundary < 0 else original[boundary:]
    managed = (
        (
            "model-routing",
            routing.POLICY_START,
            routing.POLICY_END,
            re.compile(rf"(?ms)^[ \t]*{re.escape(routing.POLICY_START)}[ \t]*\r?\n.*?^[ \t]*{re.escape(routing.POLICY_END)}[ \t]*(?:\r?\n|$)"),
        ),
        (
            "orchestration",
            ORCHESTRATION_POLICY_BLOCK_START,
            ORCHESTRATION_POLICY_BLOCK_END,
            ORCHESTRATION_POLICY_MANAGED_RE,
        ),
        (
            "development-recovery",
            POLICY_BLOCK_START,
            POLICY_BLOCK_END,
            POLICY_MANAGED_RE,
        ),
        (
            "large-codebase-discovery",
            DISCOVERY_POLICY_BLOCK_START,
            DISCOVERY_POLICY_BLOCK_END,
            DISCOVERY_POLICY_MANAGED_RE,
        ),
    )
    without_managed = original
    for name, start, end, pattern in managed:
        start_count = without_managed.count(start)
        end_count = without_managed.count(end)
        if start_count != end_count or start_count > 1:
            raise InstallError(f"Malformed or duplicate managed {name} policy block")
        if start_count and len(list(pattern.finditer(without_managed))) != 1:
            raise InstallError(f"Malformed or embedded managed {name} policy block")
        without_managed = pattern.sub("", without_managed)
    without_managed = without_managed.rstrip()
    orchestration = policy_block(
        ORCHESTRATION_POLICY_SOURCE, ORCHESTRATION_POLICY_BLOCK_START, ORCHESTRATION_POLICY_BLOCK_END
    )
    model_policy = f"{routing.POLICY_START}\n{routing.render_policy()}{routing.POLICY_END}\n"
    blocks = f"{model_policy}\n{orchestration}\n{global_policy_block()}\n{discovery_policy_block()}"
    return f"{without_managed}\n\n{blocks}" if without_managed else blocks


def agents_policy_status(codex_home: Path) -> str:
    agents_file = codex_home / "AGENTS.md"
    if agents_file.is_symlink():
        raise InstallError(f"Symlinked AGENTS.md is not managed automatically: {agents_file}")
    original = agents_file.read_text(encoding="utf-8") if agents_file.exists() else ""
    return "in-sync" if original == agents_with_policy(original) else ("missing" if not agents_file.exists() else "drift")


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    identity = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False, prefix=f".{path.name}."
        ) as handle:
            temporary = Path(handle.name)
            stat = os.fstat(handle.fileno())
            identity = (stat.st_dev, stat.st_ino)
            handle.write(content)
        os.replace(temporary, path)
    except BaseException as failure:
        if temporary is not None:
            try:
                stat = temporary.lstat()
                if not temporary.is_symlink() and (stat.st_dev, stat.st_ino) == identity:
                    temporary.unlink()
                else:
                    failure.add_note(f"Retained changed temporary path: {temporary}")
            except FileNotFoundError:
                pass
            except OSError as cleanup_error:
                failure.add_note(f"Retained temporary path {temporary}: {cleanup_error}")
        raise


def backup_root(codex_home: Path) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return codex_home / "backups" / "agent-graphs" / f"{stamp}-{os.getpid()}"


def replace_directory(source: Path, target: Path, backup: Path, *,
                      expected_preimage: Any = UNCHECKED_PREIMAGE,
                      validate_staged: Callable[[], None] | None = None) -> str:
    status = path_status(source, target)
    if status == "in-sync":
        return status
    target.parent.mkdir(parents=True, exist_ok=True)
    staged = target.parent / f".{target.name}.graph-install-{os.getpid()}"
    if staged.exists():
        raise InstallError(f"Staging path already exists: {staged}")
    prior_moved = False
    try:
        shutil.copytree(source, staged, ignore=shutil.ignore_patterns(*EXCLUDED_NAMES))
        if manifest(source) != manifest(staged):
            raise InstallError(f"Staged copy failed verification: {source}")
        if validate_staged is not None:
            validate_staged()
        if expected_preimage is not UNCHECKED_PREIMAGE and directory_preimage(target) != expected_preimage:
            raise InstallError(f"Concurrent skill edit before replacement: {target}")
        if target.exists() or target.is_symlink():
            backup.parent.mkdir(parents=True, exist_ok=True)
            if validate_staged is not None:
                validate_staged()
            os.replace(target, backup)
            prior_moved = True
        os.replace(staged, target)
    except Exception:
        if staged.exists():
            shutil.rmtree(staged)
        if prior_moved and not target.exists() and backup.exists():
            os.replace(backup, target)
        raise
    return "installed"


def directory_preimage(path: Path) -> dict[str, str] | None:
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise InstallError(f"Unsafe skill/runtime target: {path}")
    return manifest(path) if path.exists() else None


def skills_preflight(codex_home: Path) -> list[dict[str, Any]]:
    """Only inspect owned skill/runtime surfaces, never model/auth settings."""
    for relative in ("skills", "backups", "backups/agent-graphs"):
        parent = codex_home / relative
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise InstallError(f"Unsafe install parent: {parent}")
    names = list(SKILLS) + [name for name in OPTIONAL_EXISTING_SKILLS
                            if (codex_home / "skills" / name).exists()
                            or (codex_home / "skills" / name).is_symlink()]
    sources = [("runtime", GRAPH_RUNTIME_TARGET, GRAPH_RUNTIME_ROOT)] + [
        ("skill", name, SKILLS_ROOT / name) for name in names]
    items = []
    for kind, name, source in sources:
        if source.is_symlink() or not source.is_dir():
            raise InstallError(f"Unsafe install source: {source}")
        relative = Path(name) if kind == "runtime" else Path("skills") / name
        before = directory_preimage(codex_home / relative)
        desired = manifest(source)
        items.append({"kind": kind, "name": name, "relative": relative,
                      "source": source, "desired": desired, "before": before,
                      "status": "missing" if before is None else "in-sync" if before == desired else "drift"})
    return items


def plan_skills_environment(codex_home: Path) -> dict[str, Any]:
    try:
        items = skills_preflight(codex_home)
        return {"status": "ok", "codex_home": str(codex_home), "scope": "skills-only",
                "items": [{key: item[key] for key in ("kind", "name", "status")} for item in items]}
    except (InstallError, OSError, ValueError) as exc:
        return {"status": "failed", "codex_home": str(codex_home), "scope": "skills-only", "issues": [str(exc)]}


def verify_skills_environment(codex_home: Path) -> dict[str, Any]:
    payload = plan_skills_environment(codex_home)
    if payload["status"] == "ok":
        payload["issues"] = [f"{item['kind']} {item['name']}: {item['status']}"
                             for item in payload["items"] if item["status"] != "in-sync"]
        if payload["issues"]:
            payload["status"] = "failed"
    return payload


@contextlib.contextmanager
def skills_install_lock(home: Path):
    home.mkdir(parents=True, exist_ok=True)
    lock = home / ".skills-install.lock"
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise InstallError(f"Another skill installer owns {lock}; preserve the lock and retry only after its owner finishes") from exc
    token = f"{os.getpid()}:{dt.datetime.now().isoformat()}"
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(token)
        yield
    finally:
        if not lock.is_symlink() and lock.is_file() and lock.read_text() == token:
            lock.unlink()


def install_skills_batch(homes: list[tuple[str, Path]]) -> list[dict[str, Any]]:
    """Preflight both homes, serialize writers and roll back only owned bytes."""
    plans = [(label, home, skills_preflight(home)) for label, home in homes]
    return apply_skills_plans(plans)


def apply_skills_plans(
    plans: list[tuple[str, Path, list[dict[str, Any]]]], *,
    validate: Callable[[list[dict[str, Any]]], None] | None = None,
    lock_roots: list[Path] | None = None,
    make_backup: Callable[[Path], Path] | None = None,
    rollback_allowed: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Apply prepared directory plans with the same CAS rollback as legacy skills."""
    touched: list[dict[str, Any]] = []
    environments: list[dict[str, Any]] = []
    with contextlib.ExitStack() as locks:
        roots = lock_roots if lock_roots is not None else [home for _, home, _ in plans]
        for home in sorted(set(roots), key=str):
            locks.enter_context(skills_install_lock(home))
        try:
            if validate is not None:
                validate(touched)
            for label, home, items in plans:
                backup = (make_backup or backup_root)(home)
                changes = []
                for item in items:
                    source, target = item["source"], home / item["relative"]
                    if validate is not None:
                        validate(touched)
                    if manifest(source) != item["desired"]:
                        raise InstallError(f"Concurrent install source edit: {source}")
                    if directory_preimage(target) != item["before"]:
                        raise InstallError(f"Concurrent skill edit: {target}")
                    replacement_options = {"expected_preimage": item["before"]}
                    if validate is not None:
                        replacement_options["validate_staged"] = lambda: validate(touched)
                    status = replace_directory(source, target, backup / item["relative"],
                                               **replacement_options)
                    if status == "installed":
                        touched.append({"target": target, "backup": backup / item["relative"],
                                        "before": item["before"], "desired": item["desired"]})
                    if directory_preimage(target) != item["desired"]:
                        raise InstallError(f"Installed skill readback failed: {target}")
                    changes.append({"kind": item["kind"], "name": item["name"], "status": status,
                                    "target": str(target)})
                environments.append({"status": "ok", "environment": label, "scope": "skills-only",
                                     "codex_home": str(home), "changes": changes,
                                     "backup": str(backup) if backup.exists() else None})
            if validate is not None:
                validate(touched)
            for _, home, items in plans:
                for item in items:
                    if manifest(item["source"]) != item["desired"] or directory_preimage(home / item["relative"]) != item["desired"]:
                        raise InstallError(f"Batch verification failed: {home / item['relative']}")
            return environments
        except (InstallError, OSError, ValueError) as exc:
            conflicts = []
            for item in reversed(touched):
                target, backup = item["target"], item["backup"]
                try:
                    if rollback_allowed is not None and not rollback_allowed():
                        conflicts.append(str(target))
                        continue
                    if directory_preimage(target) != item["desired"]:
                        conflicts.append(str(target))
                        continue
                    if item["before"] is not None and directory_preimage(backup) != item["before"]:
                        conflicts.append(str(target))
                        continue
                    rollback = target.parent / f".{target.name}.skills-rollback-{os.getpid()}"
                    if rollback.exists() or rollback.is_symlink():
                        conflicts.append(str(target))
                        continue
                    os.replace(target, rollback)
                    try:
                        if item["before"] is not None:
                            os.replace(backup, target)
                    except OSError:
                        os.replace(rollback, target)
                        raise
                    shutil.rmtree(rollback)
                except (InstallError, OSError):
                    conflicts.append(str(target))
            error = InstallError(f"Skills-only installation stopped: {exc}; " +
                                 (f"external edits preserved, rollback conflicts: {conflicts}" if conflicts else "owned writes rolled back"))
            error.partial_install = {"environments": environments, "rollback_conflicts": conflicts,
                                     "backups": sorted({str(item["backup"]) for item in touched})}
            raise error from exc


def replace_file(source: Path, target: Path, backup: Path) -> str:
    status = file_status(source, target)
    if status == "in-sync":
        return status
    target.parent.mkdir(parents=True, exist_ok=True)
    staged = target.parent / f".{target.name}.graph-install-{os.getpid()}"
    shutil.copy2(source, staged)
    if sha256_file(source) != sha256_file(staged):
        staged.unlink(missing_ok=True)
        raise InstallError(f"Staged file failed verification: {source}")
    prior_moved = False
    try:
        if target.exists() or target.is_symlink():
            backup.parent.mkdir(parents=True, exist_ok=True)
            os.replace(target, backup)
            prior_moved = True
        os.replace(staged, target)
    except Exception:
        staged.unlink(missing_ok=True)
        if prior_moved and not target.exists() and backup.exists():
            os.replace(backup, target)
        raise
    return "installed"


def generated_status(content: str, target: Path) -> str:
    if target.is_symlink():
        raise InstallError(f"Symlinked generated file is not managed automatically: {target}")
    if not target.exists():
        return "missing"
    if not target.is_file():
        raise InstallError(f"Generated target is not a regular file: {target}")
    return "in-sync" if target.read_text(encoding="utf-8") == content else "drift"


def replace_generated(content: str, target: Path, backup: Path) -> str:
    if generated_status(content, target) == "in-sync":
        return "in-sync"
    if target.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
    atomic_write(target, content)
    return "installed"


def generated_files(codex_home: Path) -> dict[Path, tuple[str, str]]:
    files = {Path(routing.POLICY_TARGET): ("routing-policy", routing.POLICY_PATH.read_text(encoding="utf-8"))}
    for role, description in role_descriptions().items():
        files[Path("agents") / f"{role}.toml"] = ("agent", routing.render_agent(role, description))
    for alias in routing.load_policy()["profile_aliases"]:
        path = Path(f"{alias}.config.toml")
        target = codex_home / path
        if target.is_symlink():
            raise InstallError(f"Symlinked profile is not managed automatically: {target}")
        original = target.read_text(encoding="utf-8") if target.exists() else ""
        try:
            candidate = routing.profile_candidate(original, alias)
        except ValueError as exc:
            raise InstallError(str(exc)) from exc
        files[path] = ("profile", candidate)
    return files


def validate_install_parents(codex_home: Path) -> None:
    # A linked parent can redirect otherwise regular targets outside this home.
    for relative in ("agents", "skills", "backups", "backups/agent-graphs"):
        parent = codex_home / relative
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise InstallError(f"Unsafe install parent: {parent}")


def isolated_glm_profile(profile: Path, overlay: dict[str, Any]) -> bool:
    """Only the independently configured OpenRouter profile owns these role files."""
    if (profile.name != "far-glm.config.toml" or overlay.get("model_provider") != "openrouter"
            or overlay.get("model") != "z-ai/glm-5.3-flash"):
        return False
    agents = overlay.get("agents", {})
    if not isinstance(agents, dict) or agents.get("default_subagent_model") != overlay["model"]:
        return False
    private = profile.parent / "profiles" / "far-glm"
    if private.resolve() != private:
        return False
    for role in routing.load_policy()["roles"]:
        if not isinstance(agents.get(role), dict):
            return False
    for entry in agents.values():
        if not isinstance(entry, dict):
            continue
        file = Path(entry.get("config_file", ""))
        if not file.resolve().is_relative_to(private) or not file.is_file():
            return False
        if tomllib.loads(file.read_text(encoding="utf-8")).get("model") != overlay["model"]:
            return False
    return True


def validate_routing_environment(codex_home: Path, *, routing_only: bool = False) -> None:
    validate_install_parents(codex_home)
    for role, retirement in routing.load_policy().get("retired_roles", {}).items():
        path = codex_home / "agents" / f"{role}.toml"
        if path.exists() or path.is_symlink():
            if path.is_symlink() or not path.is_file() or sha256_file(path) != retirement["sha256"]:
                raise InstallError(f"Retired role has unknown drift; preserve and inspect: {path}")
    known_profiles = set(routing.load_policy()["profile_aliases"])
    for profile in codex_home.glob("*.config.toml"):
        if profile.name.removesuffix(".config.toml") in known_profiles:
            continue
        if profile.is_symlink() or not profile.is_file():
            raise InstallError(f"Unmanaged profile is not a regular file: {profile}")
        try:
            overlay = tomllib.loads(profile.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InstallError(f"Cannot inspect unmanaged profile: {profile}") from exc
        if routing.has_routing_override(overlay):
            if routing_only and isolated_glm_profile(profile, overlay):
                continue
            raise InstallError(f"Unmanaged profile contains routing overrides: {profile}")


ROUTING_BASELINE = "model-routing.applied.sha256"


def routing_baseline(home: Path) -> str | None:
    target = home / ROUTING_BASELINE
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise InstallError(f"Invalid routing baseline: {target}")
    if not target.exists():
        return None
    value = target.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise InstallError(f"Invalid routing baseline digest: {target}")
    return value


def record_verified_routing(home: Path, backup: Path, previous: str | None) -> None:
    # Both entrypoints call this only after normal post-install verification.
    desired = sha256_file(routing.POLICY_PATH)
    if sha256_file(home / routing.POLICY_TARGET) != desired or routing_baseline(home) != previous:
        raise InstallError("Concurrent routing policy or baseline change")
    if previous != desired:
        replace_generated(desired + "\n", home / ROUTING_BASELINE, backup / ROUTING_BASELINE)


def routing_only_candidates(
    codex_home: Path, preimages: dict[Path, str] | None = None
) -> dict[Path, str]:
    """Render only model-routing surfaces; preserve root choices and all skills."""
    codex_home = codex_home.expanduser().resolve()
    validate_routing_environment(codex_home, routing_only=True)
    desired = routing.load_policy()

    def read_installed(relative: Path) -> str:
        content = (codex_home / relative).read_text(encoding="utf-8")
        if preimages is not None:
            preimages[relative] = content
        return content

    policy_file = codex_home / routing.POLICY_TARGET
    if policy_file.is_symlink() or not policy_file.is_file():
        raise InstallError(f"Missing or unsafe installed routing policy: {policy_file}")
    installed_text = read_installed(Path(routing.POLICY_TARGET))
    try:
        installed = tomllib.loads(installed_text)
    except tomllib.TOMLDecodeError as exc:
        raise InstallError(f"Invalid installed routing policy: {policy_file}") from exc
    prior_model = installed.get("auxiliary", {}).get("model")
    current_model = desired["auxiliary"]["model"]
    expected_prior = {**desired, "auxiliary": {**desired["auxiliary"], "model": prior_model}}
    recorded = routing_baseline(codex_home)
    installed_digest = hashlib.sha256(installed_text.encode()).hexdigest()
    known = json.loads((routing.POLICY_PATH.parent / "routing-preimages.json").read_text(encoding="utf-8"))
    if not isinstance(prior_model, str):
        raise InstallError("Missing prior auxiliary model")
    compatible_models = (current_model, "gpt-6.1-sol", "gpt-5.6-sol", "gpt-6-sol")
    legacy_policy = installed_text.replace(
        f'[auxiliary]\nmodel = "{prior_model}"', '[auxiliary]\nmodel = "gpt-6.1-sol"', 1
    )
    known_legacy = prior_model in compatible_models and (
        installed == expected_prior
        or hashlib.sha256(legacy_policy.encode()).hexdigest() in known["legacy_sol61"]
    )
    if installed_digest != recorded and installed_digest not in known["exact"] and not known_legacy:
        raise InstallError("Installed routing policy has unrelated drift")

    candidates: dict[Path, str] = {}
    descriptions = role_descriptions()
    for role, description in descriptions.items():
        relative = Path("agents") / f"{role}.toml"
        target = codex_home / relative
        if target.is_symlink() or not target.is_file():
            raise InstallError(f"Missing or unsafe installed role: {target}")
        rendered = routing.render_agent(role, description)
        previous = routing.render_agent(role, description, installed)
        original_role = read_installed(relative)
        # Model and effort must match the installed policy exactly, even for old releases.
        released_deep = False
        if role == "deep_reviewer" and original_role not in (previous, rendered):
            prefix = previous.removesuffix(routing.role_template(role).read_text(encoding="utf-8"))
            released_deep = (original_role.startswith(prefix) and
                             hashlib.sha256(original_role[len(prefix):].encode()).hexdigest()
                             == known.get("deep_reviewer_template_sha256"))
        if original_role not in (previous, rendered) and not released_deep:
            raise InstallError(f"Installed role has unrelated drift: {target}")
        candidates[relative] = rendered
    candidates[Path(routing.POLICY_TARGET)] = routing.POLICY_PATH.read_text(encoding="utf-8")

    agents_file = codex_home / "AGENTS.md"
    if agents_file.is_symlink() or not agents_file.is_file():
        raise InstallError(f"Missing or unsafe global AGENTS.md: {agents_file}")
    original_agents = read_installed(Path("AGENTS.md"))
    pattern = re.compile(
        rf"(?ms)^{re.escape(routing.POLICY_START)}\n.*?^{re.escape(routing.POLICY_END)}\n"
    )
    matches = list(pattern.finditer(original_agents))
    if len(matches) != 1:
        raise InstallError("Missing or duplicate model-routing AGENTS.md block")
    rendered_block = f"{routing.POLICY_START}\n{routing.render_policy()}{routing.POLICY_END}\n"
    previous_block = f"{routing.POLICY_START}\n{routing.render_policy(installed)}{routing.POLICY_END}\n"
    existing_block = matches[0].group()
    if existing_block not in (previous_block, rendered_block):
        raise InstallError("Global model-routing block has unrelated drift")
    candidates[Path("AGENTS.md")] = (
        original_agents[:matches[0].start()] + rendered_block + original_agents[matches[0].end():]
    )

    config_file = codex_home / "config.toml"
    if config_file.is_symlink() or not config_file.is_file():
        raise InstallError(f"Missing or unsafe config.toml: {config_file}")
    original_config = read_installed(Path("config.toml"))
    try:
        parsed = tomllib.loads(original_config)
    except tomllib.TOMLDecodeError as exc:
        raise InstallError(f"Invalid installed config.toml: {config_file}") from exc
    updated_config = migrate_deep_description(original_config)
    agents = tomllib.loads(updated_config).get("agents", {})
    for role, description in descriptions.items():
        entry = agents.get(role)
        if (not isinstance(entry, dict)
                or entry.get("config_file") not in (f"./agents/{role}.toml", f"agents/{role}.toml")
                or entry.get("description") != description
                or set(entry) - {"config_file", "description", "nickname_candidates"}):
            raise InstallError(f"Managed role registration has unrelated drift: {role}")
    if agents.get("default_subagent_model") not in (prior_model, current_model):
        raise InstallError("Unexpected default_subagent_model")
    if agents.get("default_subagent_reasoning_effort") not in (installed["auxiliary"]["effort"], desired["auxiliary"]["effort"]):
        raise InstallError("Unexpected default_subagent_reasoning_effort")
    hint = parsed.get("features", {}).get("multi_agent_v2", {}).get("usage_hint_text")
    new_hint = routing.usage_hint()
    old_hint = routing.usage_hint(installed)
    if hint not in (old_hint, new_hint):
        raise InstallError("Existing subagent usage hint has unrelated drift")
    if agents["default_subagent_model"] != current_model:
        updated_config = routing.rewrite_fields(
            updated_config, ("agents",), {"default_subagent_model": current_model}
        )
    if agents["default_subagent_reasoning_effort"] != desired["auxiliary"]["effort"]:
        updated_config = routing.rewrite_fields(
            updated_config, ("agents",), {"default_subagent_reasoning_effort": desired["auxiliary"]["effort"]}
        )
    if hint != new_hint:
        updated_config = routing.rewrite_fields(
            updated_config, ("features", "multi_agent_v2"), {"usage_hint_text": new_hint}
        )
    if parsed.get("model") in routing.LEGACY_ROOT_MODELS:
        updated_config = routing.rewrite_fields(updated_config, (), routing.root_settings(parsed, desired))
    candidates[Path("config.toml")] = updated_config
    return candidates


def plan_routing_environment(codex_home: Path) -> dict[str, Any]:
    codex_home = codex_home.expanduser().resolve()
    try:
        candidates = routing_only_candidates(codex_home)
        items = [
            {"kind": "routing", "name": str(relative),
             "status": generated_status(content, codex_home / relative)}
            for relative, content in candidates.items()
        ]
        return {"status": "ok", "codex_home": str(codex_home), "items": items}
    except (InstallError, OSError, ValueError) as exc:
        return {"status": "failed", "codex_home": str(codex_home), "issues": [str(exc)]}


def verify_routing_environment(codex_home: Path) -> dict[str, Any]:
    result = plan_routing_environment(codex_home)
    if result["status"] == "ok":
        result["issues"] = [
            f"{item['name']}: {item['status']}" for item in result["items"]
            if item["status"] != "in-sync"
        ]
        if result["issues"]:
            result["status"] = "failed"
    return result


def install_routing_environment(codex_home: Path, *, selected_root: tuple[str, str] | None = None) -> dict[str, Any]:
    codex_home = codex_home.expanduser().resolve()
    previous_baseline = routing_baseline(codex_home)
    preimages: dict[Path, str] = {}
    candidates = routing_only_candidates(codex_home, preimages=preimages)
    if selected_root is not None:
        model, effort = selected_root
        if model not in routing.load_policy()["manual_root_models"] or effort not in routing.ROOT_EFFORTS:
            raise InstallError("Unsupported explicit root selection")
        path = Path("config.toml")
        current = tomllib.loads(candidates[path])
        changes = {k: v for k, v in (("model", model), ("model_reasoning_effort", effort))
                   if current.get(k) != v}
        if changes:
            candidates[path] = routing.rewrite_fields(candidates[path], (), changes)
    if set(preimages) != set(candidates):
        raise InstallError("Routing preimage capture is incomplete")
    backup = backup_root(codex_home)
    touched: list[tuple[Path, str, str]] = []
    changes: list[dict[str, str]] = []
    try:
        for relative, content in candidates.items():
            target = codex_home / relative
            before = preimages[relative]
            if target.read_text(encoding="utf-8") != before:
                raise InstallError(f"Concurrent edit before write: {target}")
            if before == content:
                status = "in-sync"
            else:
                touched.append((target, before, content))
                status = replace_generated(content, target, backup / relative)
                if target.read_text(encoding="utf-8") != content:
                    raise InstallError(f"Write verification failed: {target}")
            changes.append({"kind": "routing", "name": str(relative), "status": status})
        verification = verify_routing_environment(codex_home)
        if verification["status"] != "ok":
            raise InstallError(f"Routing verification failed: {verification['issues']}")
        record_verified_routing(codex_home, backup, previous_baseline)
        return {"codex_home": str(codex_home), "changes": changes,
                "backup": str(backup) if backup.exists() else None}
    except (InstallError, OSError, ValueError) as exc:
        conflicts = []
        for target, before, content in reversed(touched):
            if not target.exists() or target.is_symlink():
                conflicts.append(str(target))
                continue
            current = target.read_text(encoding="utf-8")
            if current == content:
                atomic_write(target, before)
            elif current != before:
                conflicts.append(str(target))
        error = InstallError(
            f"Routing installation stopped for {codex_home}: {exc}"
            + (f"; rollback conflicts: {conflicts}" if conflicts else "; owned writes rolled back")
        )
        error.partial_install = {"codex_home": str(codex_home), "changes": changes,
                                 "backup": str(backup) if backup.exists() else None}
        raise error from exc


def preflight_environment(codex_home: Path) -> tuple[str, str, str, str]:
    codex_home = codex_home.expanduser().resolve()
    validate_routing_environment(codex_home)
    manifest(GRAPH_RUNTIME_ROOT)
    for skill in SKILLS:
        manifest(SKILLS_ROOT / skill)
    for role in AGENT_ROLES:
        source = routing.role_template(role)
        if not source.is_file() or source.is_symlink():
            raise InstallError(f"Invalid agent source: {source}")
        try:
            tomllib.loads(source.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise InstallError(f"Invalid agent TOML {source}: {exc}") from exc
    for relative, (_, content) in generated_files(codex_home).items():
        generated_status(content, codex_home / relative)
    config = codex_home / "config.toml"
    if config.is_symlink():
        raise InstallError(f"Symlinked config.toml is not managed automatically: {config}")
    original = config.read_text(encoding="utf-8") if config.exists() else ""
    candidate = config_with_block(original)
    agents_file = codex_home / "AGENTS.md"
    if agents_file.is_symlink():
        raise InstallError(f"Symlinked AGENTS.md is not managed automatically: {agents_file}")
    agents_original = agents_file.read_text(encoding="utf-8") if agents_file.exists() else ""
    agents_candidate = agents_with_policy(agents_original)
    return original, candidate, agents_original, agents_candidate


def retire_agents(codex_home: Path, backup: Path) -> list[dict[str, str]]:
    """Archive only a pinned obsolete role, outside active discovery."""
    validate_routing_environment(codex_home)
    changes = []
    for role in routing.load_policy().get("retired_roles", {}):
        target = codex_home / "agents" / f"{role}.toml"
        if not target.exists():
            continue
        archived = backup / "retired-agents" / target.name
        archived.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(target), archived)
        changes.append({"kind": "retired-agent", "name": role, "status": "retired", "target": str(target)})
    return changes


def install_environment(codex_home: Path) -> dict[str, Any]:
    codex_home = codex_home.expanduser().resolve()
    previous_baseline = routing_baseline(codex_home)
    original, candidate, agents_original, agents_candidate = preflight_environment(codex_home)
    config = codex_home / "config.toml"
    agents_file = codex_home / "AGENTS.md"
    backup = backup_root(codex_home)
    changes: list[dict[str, str]] = []
    try:
        runtime_target = codex_home / GRAPH_RUNTIME_TARGET
        runtime_status = replace_directory(
            GRAPH_RUNTIME_ROOT,
            runtime_target,
            backup / GRAPH_RUNTIME_TARGET,
        )
        changes.append(
            {
                "kind": "runtime",
                "name": GRAPH_RUNTIME_TARGET,
                "status": runtime_status,
                "target": str(runtime_target),
            }
        )
        for skill in SKILLS:
            source = SKILLS_ROOT / skill
            target = codex_home / "skills" / skill
            status = replace_directory(source, target, backup / "skills" / skill)
            changes.append({"kind": "skill", "name": skill, "status": status, "target": str(target)})
        for relative, (kind, content) in generated_files(codex_home).items():
            target = codex_home / relative
            status = replace_generated(content, target, backup / relative)
            changes.append({"kind": kind, "name": relative.stem, "status": status, "target": str(target)})

        changes.extend(retire_agents(codex_home, backup))

        if candidate == original:
            config_change = "in-sync"
        else:
            if config.exists() and config.read_text(encoding="utf-8") != original:
                raise InstallError("Concurrent config edit before install; preserve the external edit")
            if config.exists():
                config_backup = backup / "config.toml"
                config_backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(config, config_backup)
            atomic_write(config, candidate)
            config_change = "installed"
        changes.append({"kind": "config", "name": "managed-agent-block", "status": config_change, "target": str(config)})

        if agents_candidate == agents_original:
            policy_change = "in-sync"
        else:
            if agents_file.exists():
                agents_backup = backup / "AGENTS.md"
                agents_backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(agents_file, agents_backup)
            atomic_write(agents_file, agents_candidate)
            policy_change = "installed"
        changes.append(
            {
                "kind": "policy",
                "name": "managed-global-policies",
                "status": policy_change,
                "target": str(agents_file),
            }
        )
        verification = verify_environment(codex_home)
        if verification["status"] != "ok":
            raise InstallError(f"Post-install verification failed for {codex_home}: {verification['issues']}")
        record_verified_routing(codex_home, backup, previous_baseline)
        backup_used = backup.exists()
        return {
            "codex_home": str(codex_home),
            "changes": changes,
            "backup": str(backup) if backup_used else None,
        }

    except (OSError, ValueError, InstallError) as exc:
        for change in changes:
            if change["kind"] == "retired-agent":
                target = Path(change["target"])
                archived = backup / "retired-agents" / target.name
                if not target.exists() and archived.is_file():
                    shutil.copy2(archived, target)
        error = InstallError(f"Installation stopped for {codex_home}: {exc}")
        error.partial_install = {"codex_home": str(codex_home), "changes": changes,
                                 "backup": str(backup) if backup.exists() else None}
        raise error from exc


def verify_environment(codex_home: Path) -> dict[str, Any]:
    codex_home = codex_home.expanduser().resolve()
    try:
        validate_routing_environment(codex_home)
    except InstallError as exc:
        return {"status": "failed", "codex_home": str(codex_home), "issues": [str(exc)], "items": []}
    issues: list[str] = []
    statuses: list[dict[str, str]] = []
    for role in routing.load_policy().get("retired_roles", {}):
        status = "drift" if (codex_home / "agents" / f"{role}.toml").exists() else "in-sync"
        statuses.append({"kind": "retired-agent", "name": role, "status": status})
        if status != "in-sync":
            issues.append(f"retired agent {role}: still active")
    runtime_status = path_status(GRAPH_RUNTIME_ROOT, codex_home / GRAPH_RUNTIME_TARGET)
    statuses.append(
        {"kind": "runtime", "name": GRAPH_RUNTIME_TARGET, "status": runtime_status}
    )
    if runtime_status != "in-sync":
        issues.append(f"runtime {GRAPH_RUNTIME_TARGET}: {runtime_status}")
    for skill in SKILLS:
        status = path_status(SKILLS_ROOT / skill, codex_home / "skills" / skill)
        statuses.append({"kind": "skill", "name": skill, "status": status})
        if status != "in-sync":
            issues.append(f"skill {skill}: {status}")
    try:
        for relative, (kind, content) in generated_files(codex_home).items():
            status = generated_status(content, codex_home / relative)
            statuses.append({"kind": kind, "name": relative.stem, "status": status})
            if status != "in-sync":
                issues.append(f"{kind} {relative}: {status}")
    except (ValueError, InstallError) as exc:
        issues.append(str(exc))
    try:
        status = config_status(codex_home)
    except InstallError as exc:
        status = "conflict"
        issues.append(str(exc))
    statuses.append({"kind": "config", "name": "managed-agent-block", "status": status})
    if status != "in-sync" and not any("Unmanaged config" in issue for issue in issues):
        issues.append(f"config managed-agent-block: {status}")
    try:
        policy_status = agents_policy_status(codex_home)
    except InstallError as exc:
        policy_status = "conflict"
        issues.append(str(exc))
    statuses.append({"kind": "policy", "name": "managed-global-policies", "status": policy_status})
    if policy_status != "in-sync" and not any("managed" in issue and "policy block" in issue for issue in issues):
        issues.append(f"policy managed-global-policies: {policy_status}")
    return {
        "status": "ok" if not issues else "failed",
        "codex_home": str(codex_home),
        "issues": issues,
        "items": statuses,
    }


def plan_environment(codex_home: Path) -> dict[str, Any]:
    codex_home = codex_home.expanduser().resolve()
    try:
        validate_routing_environment(codex_home)
    except InstallError as exc:
        return {"codex_home": str(codex_home), "items": [
            {"kind": "environment", "name": "routing-preflight", "status": "conflict", "error": str(exc)}]}
    items: list[dict[str, str]] = [
        {
            "kind": "runtime",
            "name": GRAPH_RUNTIME_TARGET,
            "status": path_status(GRAPH_RUNTIME_ROOT, codex_home / GRAPH_RUNTIME_TARGET),
        }
    ]
    for role in routing.load_policy().get("retired_roles", {}):
        items.append({"kind": "retired-agent", "name": role,
                      "status": "drift" if (codex_home / "agents" / f"{role}.toml").exists() else "in-sync"})
    for skill in SKILLS:
        items.append(
            {
                "kind": "skill",
                "name": skill,
                "status": path_status(SKILLS_ROOT / skill, codex_home / "skills" / skill),
            }
        )
    try:
        for relative, (kind, content) in generated_files(codex_home).items():
            items.append({"kind": kind, "name": relative.stem, "status": generated_status(content, codex_home / relative)})
    except (ValueError, InstallError) as exc:
        items.append({"kind": "routing", "name": "generated-files", "status": "conflict", "error": str(exc)})
    try:
        config = config_status(codex_home)
    except InstallError:
        config = "conflict"
    items.append({"kind": "config", "name": "managed-agent-block", "status": config})
    try:
        policy = agents_policy_status(codex_home)
    except InstallError:
        policy = "conflict"
    items.append({"kind": "policy", "name": "managed-global-policies", "status": policy})
    return {"codex_home": str(codex_home), "items": items}


def detect_desktop_home() -> Path | None:
    candidates = sorted(Path("/mnt/c/Users").glob("*/.codex/config.toml")) if Path("/mnt/c/Users").is_dir() else []
    if len(candidates) == 1:
        return candidates[0].parent
    repo_parts = REPO_ROOT.parts
    if len(repo_parts) >= 5 and repo_parts[:4] == ("/", "mnt", "c", "Users"):
        candidate = Path(*repo_parts[:5]) / ".codex"
        if candidate.is_dir():
            return candidate
    return None


def selected_homes(args: argparse.Namespace, *, preserve_aliases: bool = False) -> list[tuple[str, Path]]:
    use_all = args.all or (not args.wsl and not args.desktop)
    homes: list[tuple[str, Path]] = []
    if use_all or args.wsl:
        homes.append(("wsl", Path(args.wsl_home).expanduser()))
    if use_all or args.desktop:
        desktop = Path(args.desktop_home).expanduser() if args.desktop_home else detect_desktop_home()
        if desktop is None:
            raise InstallError("Could not auto-detect Desktop CODEX_HOME; pass --desktop-home")
        homes.append(("desktop", desktop))
    if preserve_aliases:
        return [(label, Path(os.path.abspath(home))) for label, home in homes]
    unique: list[tuple[str, Path]] = []
    seen: set[Path] = set()
    for label, home in homes:
        resolved = home.resolve()
        if resolved not in seen:
            unique.append((label, resolved))
            seen.add(resolved)
    return unique


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("action", choices=("plan", "install", "verify"))
    command.add_argument("--all", action="store_true", help="Target both WSL and Desktop")
    scopes = command.add_mutually_exclusive_group()
    scopes.add_argument("--routing-only", action="store_true", help="Upgrade managed model families while preserving skills and manual root effort")
    scopes.add_argument("--skills-only", action="store_true", help="Update maintained skills/runtime only; preserve profiles, models, config, roles, policies and credentials")
    scopes.add_argument("--storage-only", action="store_true", help="Apply only reviewed disk lifecycle file changes and the orchestration block")
    command.add_argument("--pack", choices=("business-automation", "agent-lifecycle", "business-model", "marketing-cycle", "interface-design", "video-production"), help="Select one shared skill pack (requires --skills-only)")
    command.add_argument("--business-root", "--skill-root", dest="business_root", type=Path, help="Shared modern skill root for --pack; --business-root remains compatible")
    command.add_argument("--wsl", action="store_true", help="Target WSL only")
    command.add_argument("--desktop", action="store_true", help="Target Desktop only")
    command.add_argument("--wsl-home", default=str(Path.home() / ".codex"))
    command.add_argument("--desktop-home")
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    environments: list[dict[str, Any]] = []
    try:
        if args.pack and not args.skills_only:
            raise InstallError("--pack requires --skills-only")
        if args.business_root is not None and not args.pack:
            raise InstallError("--business-root/--skill-root requires --pack")
        homes = selected_homes(args, preserve_aliases=bool(args.pack or args.storage_only))
        if args.storage_only:
            spec = importlib.util.spec_from_file_location("codex_storage_install", REPO_ROOT / "scripts/storage_install.py")
            assert spec and spec.loader
            storage = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(storage)
            class StoragePrimitives:
                def __getattr__(self, name):
                    return globals()[name]
            payload = storage.run(args.action, homes, root=REPO_ROOT, api=StoragePrimitives())
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 1 if payload["status"] == "failed" else 0
        if args.pack:
            spec = importlib.util.spec_from_file_location("codex_business_pack", REPO_ROOT / "scripts/business_pack.py")
            assert spec and spec.loader
            business = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(business)
            # Look up primitives dynamically, including test/failure-injection patches.
            class Primitives:
                def __getattr__(self, name):
                    return globals()[name]
            environments = [business.run(args.action, homes, args.business_root, api=Primitives(), pack_id=args.pack)]
        if not args.pack and args.action == "install":
            for _, home in homes:
                if args.skills_only:
                    skills_preflight(home)
                elif args.routing_only:
                    routing_only_candidates(home)
                else:
                    preflight_environment(home)
        if not args.pack and args.skills_only and args.action == "install":
            environments = install_skills_batch(homes)
        for label, home in ([] if args.pack or (args.skills_only and args.action == "install") else homes):
            if args.skills_only:
                payload = plan_skills_environment(home) if args.action == "plan" else verify_skills_environment(home)
            elif args.routing_only:
                if args.action == "plan":
                    payload = plan_routing_environment(home)
                elif args.action == "install":
                    payload = install_routing_environment(home)
                else:
                    payload = verify_routing_environment(home)
            elif args.action == "plan":
                payload = plan_environment(home)
            elif args.action == "install":
                payload = install_environment(home)
            else:
                payload = verify_environment(home)
            payload["environment"] = label
            environments.append(payload)
        failed = any(payload.get("status") == "failed" or
                     any(item.get("status") == "conflict" for item in payload.get("items", []))
                     for payload in environments)
        response = {
            "status": "failed" if failed else "ok",
            "summary": f"{args.action} completed for {len(environments)} environment(s)",
            "next_actions": [] if not failed else ["Inspect the reported conflict; an unrelated isolated model profile may use --skills-only without changing routing. Do not retry unchanged conditions."],
            "artifacts": [str(REPO_ROOT)],
            "data": {"environments": environments},
        }
    except (InstallError, OSError, ValueError) as exc:
        response = {
            "status": "failed",
            "summary": str(exc),
            "details": getattr(exc, "__notes__", []),
            "next_actions": ["Fix the reported install condition and retry"],
            "artifacts": [str(REPO_ROOT)],
            "data": {"environments": environments, "partial_install": getattr(exc, "partial_install", None)},
        }
        print(json.dumps(response, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(response, ensure_ascii=False, indent=2))
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
