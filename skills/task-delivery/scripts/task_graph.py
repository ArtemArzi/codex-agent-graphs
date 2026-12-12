#!/usr/bin/env python3
"""Small deterministic control layer for model-first Task Delivery work."""

from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import task_delivery as legacy  # noqa: E402
import task_delivery_snapshot as snapshots  # noqa: E402


GRAPH_PATH = SKILL_DIR / "graph.json"
RUNS_REL = Path(".agent-graphs/task-delivery-runs")
HANDOFFS_REL = Path(".agent-graphs/task-delivery-handoffs")
STATE_NAME = "state.json"
WORK_NAME = "task.json"
VERIFY_NAME = "verification.json"
LOCK_NAME = ".state.lock"
SLICES_DIR = "slices"
SLICE_PACKET_NAME = "packet.json"
SLICE_BASELINE_NAME = "baseline.json"
SLICE_ACCEPTANCE_NAME = "root-acceptance.json"
CONTEXT_CHECKPOINT_NAME = "context-checkpoint.json"
TASK_CHECKPOINT_NAME = "task-checkpoint.json"
SCOPE_AMENDMENTS_DIR = "scope-amendments"
MODES = {"plan", "implement", "full"}
PROFILES = {"light", "standard", "complex", "critical"}
PROFILE_RANK = {"light": 0, "standard": 1, "complex": 2, "critical": 3}
IMPLEMENTATION_STRATEGIES = {"root-only", "delegated-sequential", "delegated-parallel"}
IMPLEMENTATION_STRATEGY_REQUESTS = {"auto", "root-only", "delegated-sequential"}
WORKER_STATUSES = {"done", "done_with_concerns", "needs_context", "blocked"}
ALLOWED_ROLES = {
    "task_explorer",
    "task_worker",
    "task_plan_reviewer",
    "task_result_reviewer",
    "task_risk_reviewer",
    "research_planner",
    "research_scout",
    "research_synthesizer",
    "research_verifier",
}
REVIEW_CONTRACT_VERSION = "3.10.0"
RESEARCH_RECEIPT_VERSION = "3.11.0"
REVIEW_CONTRACT_VERSIONS = {REVIEW_CONTRACT_VERSION, RESEARCH_RECEIPT_VERSION}
WHOLE_REVIEW_PROFILES = {"complex", "critical"}
LEGACY_ACTIVE_GRAPH_IDENTITIES = {
    ("3.10.0", "bd7d17bb574bd9c3e375d5948e27ac59c4e5900b822c02277a41691cb842c172"),
    ("3.9.2", "ec0c66842a0779b87e9de3e53a6ef3c68a80f8f727ce0eccbb7a717007070a4c"),
    ("3.0.0", "b2a735ff751a88a21175ea7fcfd0f9d0960f53abe540373360180a5ca14fdf3a"),
    ("3.1.0", "a9d10724ff236fe787540d4f8c0e3dcb18f66e989e4d57bfc0a0683bff999d46"),
    ("3.2.0", "4317362f02d843470cfa3bc063cb861577bec09c9b98bd78126dd12bb8bb2bb1"),
    ("3.3.0", "07b19482bca36d54ace9a3cc470e76e421b2b1c14f0ee123c90a7792af79b7e8"),
    ("3.4.0", "208d0b08c4b4e3298add4802414d18ee97cb71f8f7bcfdb9dd97c1ab67894d1d"),
    ("3.5.0", "7e9b2b4c3a9051f8f09a69ea89d359836181a6cbd77391e326c74f0480d9e7b2"),
    ("3.6.0", "ffe9580e03ce2aa76a9947e30e016f0d3d58d1a34a77ac534f59ab083e4653ec"),
    ("3.7.0", "cae9219d58295caf00c2d702134047f11fe8cdfb9409b957068a81d90f77657a"),
    ("3.8.0", "e85e31327b1e370332bf2e65f2d4f6f1776e459072dafbd0ba9f9099830eeb76"),
    ("3.9.0", "b8d70db20b6ebc57ea1fcb1258bfce9a22eab02089c9c9c4f1d2b1e8b1b75112"),
    ("3.9.1", "a7bf37b8e79edaefa345dbf6401eb8d34dbdfdd2deaacc0d73d69e286af0b713"),
}
SLICE_CONTRACT_VERSIONS = {"3.3.0", "3.4.0", "3.5.0", "3.6.0", "3.7.0", "3.8.0", "3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}
STAGED_SLICE_CONTRACT_VERSIONS = {"3.4.0", "3.5.0", "3.6.0", "3.7.0", "3.8.0", "3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}
NORMALIZED_PLAN_DIGEST_VERSIONS = {"3.6.0", "3.7.0", "3.8.0", "3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}


def adaptive_delegation(state: dict[str, Any]) -> bool:
    return state.get("graph_version") in {"3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}


def uses_code_first_contract(state: dict[str, Any]) -> bool:
    # Pin behavior by release, not by whichever graph happens to be installed.
    return state.get("graph_version") in {"3.8.0", "3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}


def slice_estimate(state: dict[str, Any]) -> int:
    # In 3.8 and earlier this same state field remains a hard per-run bound.
    return int(state.get("slice_budget", 2))


class GraphError(RuntimeError):
    """A safe, actionable Task Delivery graph error."""


class GraphProvenanceError(GraphError):
    """Unsupported controller identity; its state must remain untouched."""


def failure_result(exc: Exception) -> dict[str, Any]:
    health = isinstance(exc, (OSError, KeyError, ValueError, GraphProvenanceError))
    if health:
        kind = "controller-provenance" if isinstance(exc, GraphProvenanceError) else "controller-health"
        actions = [
            "Не повторяй ту же команду без нового evidence: максимум одна bounded controller repair.",
            "Продолжай разрешённую локальную задачу через native workflow, сохраняя scope, approvals и pending obligations.",
            "Если state валидно загружается и доступно для записи, используй control-degrade; иначе сохрани native handoff вне state. Не объявляй controller completion PASS.",
        ]
    else:
        kind = "contract-or-authority"
        actions = [
            "Scope, authorization и receipt checks остаются fail closed; восстанови подлинное evidence или получи необходимое новое решение.",
            "Не переписывай graph identity, digest или obligations ради PASS. Controller-only repair допускает максимум одну попытку, затем native handoff в пределах действительных полномочий.",
        ]
    return result("failed", str(exc), next_actions=actions, data={
        "failure_class": kind,
        "read_only_filesystem": isinstance(exc, OSError) and exc.errno == errno.EROFS,
    })


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def result(
    status: str,
    summary: str,
    *,
    next_actions: list[str] | None = None,
    artifacts: list[str] | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "summary": summary,
        "next_actions": next_actions or [],
        "artifacts": artifacts or [],
        "data": data or {},
    }


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise GraphError(f"Файл не найден: {path}") from exc
    except json.JSONDecodeError as exc:
        raise GraphError(f"Некорректный JSON в {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise GraphError(f"Ожидался JSON-объект: {path}")
    return value


def sha256_file(path: Path) -> str:
    return snapshots.hash_file(path)


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(value)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_bytes(path: Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(value)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def graph_contract() -> dict[str, Any]:
    graph = load_json(GRAPH_PATH)
    if graph.get("schema_version") != 2 or graph.get("graph_id") != "task-delivery":
        raise GraphError("Task Delivery graph должен использовать schema_version 2.")
    if set(graph.get("routes", {})) != MODES:
        raise GraphError("Task Delivery graph должен содержать plan, implement и full.")
    if set(graph.get("profiles", {})) != PROFILES:
        raise GraphError("Task Delivery graph должен содержать четыре профиля риска.")
    whole_reviews = int(graph["graph_version"] in REVIEW_CONTRACT_VERSIONS)
    if graph["profiles"] != {
        "light": {"plan_reviewers": 0, "result_reviewers": 0},
        "standard": {"plan_reviewers": 0, "result_reviewers": 0},
        "complex": {"plan_reviewers": whole_reviews, "result_reviewers": whole_reviews},
        "critical": {"plan_reviewers": whole_reviews, "result_reviewers": 1},
    }:
        raise GraphError("Task Delivery profile review policy должна быть risk-triggered.")
    for mode in MODES:
        route = graph["routes"][mode]
        if route.get("entry") != "work" or route.get("terminal") != "complete":
            raise GraphError(f"Некорректные entry/terminal для {mode}.")
        if set(route.get("nodes", {})) != {"work", "verify", "complete"}:
            raise GraphError(f"Маршрут {mode} должен иметь только work, verify, complete.")
    work_policy = graph.get("work_policy")
    if (
        not isinstance(work_policy, dict)
        or work_policy.get("schema_version") != 2
        or work_policy.get("fast_path") != "root-only"
        or work_policy.get("capability_discovery") != "need-based"
        or work_policy.get("agent_admission") != "independent-work-only"
        or work_policy.get("review_admission") != "risk-or-uncertainty-only"
        or work_policy.get("progress_updates") != "state-change-only"
        or work_policy.get("documentation_followup") != "impact-gated"
        or work_policy.get("explicit_user_override") != "bounded"
        or work_policy.get("loop_guards", {}).get("duplicate_agent_scope") != "forbidden"
        or work_policy.get("loop_guards", {}).get("same_scope_retry") != "new-evidence-required"
        or work_policy.get("loop_guards", {}).get("repair_start") != "first-false-assumption-required"
        or work_policy.get("loop_guards", {}).get("no_new_evidence") != "stop-at-budget"
        or work_policy.get("budgets", {}).get("max_agent_starts") is not None
        or work_policy.get("budgets", {}).get("max_no_new_evidence_iterations") != 2
    ):
        raise GraphError("Task Delivery graph содержит неверную work efficiency policy.")
    execution = graph.get("execution_policy", {})
    if (
        execution.get("default_tier") != "skill-only"
        or set(execution.get("tiers", {}))
        != {"skill-only", "tracked", "verified"}
    ):
        raise GraphError("Task Delivery graph содержит неверные adaptive execution tiers.")
    control = graph.get("control_plane_policy", {})
    if control != {
        "schema_version": 1,
        "task_priority": "code-first",
        "controller_role": "checkpoint-and-completion-boundary",
        "protocol_failure": "degrade-control-not-task",
        "max_protocol_repairs_before_degrade": 1,
        "human_interrupt": "authority-or-high-risk-only",
        "project_context_before_controller_detail": True,
        "multiple_unfinished_tasks": "independent-per-task",
        "verified_completion_requires_healthy_control": True,
    }:
        raise GraphError("Task Delivery graph содержит неверную code-first control-plane policy.")
    if graph.get("retirement_policy") != {
        "schema_version": 1,
        "terminal_status": "retired",
        "success": False,
        "authority": "explicit-user",
        "preserve_raw_state": True,
        "artifact_lifecycle": "hold",
    }:
        raise GraphError("Task Delivery graph содержит неверную retirement policy.")
    mcp_policy = graph.get("mcp_policy")
    if (
        not isinstance(mcp_policy, dict)
        or mcp_policy.get("discovery") != "when-relevant"
        or mcp_policy.get("relevant_use") != "required"
        or mcp_policy.get("receipt_prefix") != "mcp:"
        or mcp_policy.get("fallback_prefix") != "mcp:fallback:"
        or mcp_policy.get("not_applicable_prefix") != "mcp:not-applicable:"
        or not isinstance(mcp_policy.get("selection_order"), list)
    ):
        raise GraphError("Task Delivery graph содержит неверную conditional MCP policy.")
    delegation = graph.get("delegation_policy")
    limits = graph.get("limits", {})
    if (
        not isinstance(delegation, dict)
        or delegation.get("default_strategy") != "adaptive"
        or delegation.get("profile_preference")
        != {
            "light": "root-only",
            "standard": "root-only",
            "complex": "root-only",
            "critical": "root-only",
        }
        or delegation.get("explicit_slice_request") != "staged-work-not-agent-request"
        or set(delegation.get("strategies", [])) != IMPLEMENTATION_STRATEGIES
        or set(delegation.get("worker_statuses", [])) != WORKER_STATUSES
        or delegation.get("budget_accounting")
        != "advisory-total-hard-concurrency"
        or delegation.get("admission") != "independent-benefit-exceeds-handoff-cost"
        or delegation.get("capacity_exhausted") != "continue-root-preserve-review-requirements"
        or delegation.get("root_integration")
        != "allowed-within-reviewed-scope-and-declared-tests"
        or delegation.get("parallel_write_isolation") != "worktree-required"
        or delegation.get("parallel_write_enabled") is not False
        or delegation.get("default_slice_estimate") != 2
        or "max_slices_per_run" in limits
        or "max_explicit_slices_per_run" in limits
        or "max_agents_per_run" in limits
        or limits.get("max_parallel_agents") != 2
        or limits.get("max_verification_repair_slices") != 1
        or not isinstance(limits.get("max_selected_skills_per_slice"), int)
        or limits["max_selected_skills_per_slice"] < 1
    ):
        raise GraphError("Task Delivery graph содержит неверную delegation policy.")
    context_policy = graph.get("context_policy")
    if context_policy != {
        "checkpoint_schema_version": 1,
        "checkpoint_after": "slice-accept",
        "rehydrate_before": "next-slice",
        "task_checkpoint_after": "explicit-suspend",
        "task_switching": "suspend-without-review",
        "resume_source": "checkpoint-plus-repository",
        "host_compact": "optional",
        "global_hook_required": False,
    }:
        raise GraphError("Task Delivery graph содержит неверную context policy.")
    test_policy = graph.get("test_policy")
    if (
        not isinstance(test_policy, dict)
        or test_policy.get("packet_schema_version") != 2
        or test_policy.get("check_identity") != "sha256-command-purpose"
        or set(test_policy.get("impact_actions", []))
        != {"reuse", "update", "add", "not-applicable"}
        or set(test_policy.get("impact_levels", []))
        != {"unit", "integration", "e2e", "static", "other"}
        or set(test_policy.get("required_impact_levels", [])) != {"unit", "integration", "e2e"}
        or test_policy.get("root_replay_minimum_per_slice") != 1
        or test_policy.get("deferred_final_checks") != "exact-union-by-check-id"
    ):
        raise GraphError("Task Delivery graph содержит неверную staged-test policy.")
    amendment = graph.get("scope_amendment_policy")
    if (
        not isinstance(amendment, dict)
        or amendment.get("allowed_authority") != "root-technical"
        or amendment.get("review_effect") != "preserve-reviewed-base-through-digest-chain"
        or not isinstance(amendment.get("protected_prefixes"), list)
        or not isinstance(amendment.get("protected_names"), list)
        or limits.get("max_root_technical_amendments") != 2
        or limits.get("max_paths_per_scope_amendment") != 2
    ):
        raise GraphError("Task Delivery graph содержит неверную scope-amendment policy.")
    return graph


def root_path(raw: str) -> Path:
    root = Path(raw).expanduser().resolve()
    if not root.is_dir():
        raise GraphError(f"Корень проекта не найден: {root}")
    return root


def relative_path(root: Path, raw: str | Path) -> str:
    candidate = Path(raw).expanduser()
    path = candidate.resolve(strict=False) if candidate.is_absolute() else (root / candidate).resolve(strict=False)
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError as exc:
        raise GraphError(f"Путь выходит за корень проекта: {raw}") from exc
    try:
        snapshots.safe_join_no_symlinks(root, relative)
    except snapshots.SnapshotError as exc:
        raise GraphError(str(exc)) from exc
    return relative


def task_state_path(root: Path, task_id: str) -> Path:
    try:
        return legacy.state_file(root, legacy.validate_task_id(task_id))
    except legacy.TaskError as exc:
        raise GraphError(str(exc)) from exc


def run_path(raw: str) -> Path:
    path = Path(raw).expanduser().resolve()
    if not path.is_dir() or not (path / STATE_NAME).is_file():
        raise GraphError(f"Не найден Task Delivery run: {path}")
    return path


@contextlib.contextmanager
def state_lock(run_dir: Path, wait_seconds: float = 5.0, stale_seconds: int = 120) -> Iterator[None]:
    lock = run_dir / LOCK_NAME
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            try:
                raw = lock.read_text(encoding="utf-8")
                match = re.search(r"pid=(\d+)", raw)
                pid = int(match.group(1)) if match else -1
                age = time.time() - lock.stat().st_mtime
            except (FileNotFoundError, OSError, ValueError):
                continue
            if age > stale_seconds and not legacy.process_alive(pid):
                lock.unlink(missing_ok=True)
                continue
            if time.monotonic() >= deadline:
                raise GraphError(f"Run занят другим процессом: {run_dir}")
            time.sleep(0.05)
    try:
        os.write(descriptor, f"pid={os.getpid()} at={now()}\n".encode("utf-8"))
        os.close(descriptor)
        yield
    finally:
        lock.unlink(missing_ok=True)


def runner_command() -> str:
    return f"python3 {shlex.quote(str(Path(__file__).resolve()))}"


def plan_relative(root: Path, raw: str | None, task_id: str, mode: str) -> str:
    if raw:
        relative = relative_path(root, raw)
    else:
        relative = f"docs/tasks/{task_id}/PLAN.md"
    if Path(relative).suffix.lower() != ".md":
        raise GraphError("План должен быть Markdown-файлом внутри проекта.")
    path = snapshots.safe_join_no_symlinks(root, relative)
    if mode == "implement" and not path.is_file():
        raise GraphError("Режим implement требует точный существующий --plan.")
    return relative


def plan_template(task_id: str, title: str, outcome: str) -> str:
    return f"""# {title}

Status: DRAFT
Task ID: {task_id}

<!-- task-delivery:plan:start -->
## Outcome

{outcome}

## Research basis

- Internal: PENDING
- External: PENDING or NOT NEEDED with reason

## Engineering standard

- Canonical guide: PENDING or N/A with reason
- Applicable rules and commands: PENDING

## Architecture conformity

- Governing project documents/sections and revision: PENDING
- Affected modules, public contracts, data ownership and dependencies: PENDING
- Applicable constraints and how this solution respects them: PENDING
- Architecture changes and rationale, or unchanged with reason: PENDING
- Constraint -> check -> expected result; implemented/planned/review-only: PENDING
- Context to pass to implementers and reviewers: PENDING

## Acceptance

- PENDING

## Implementation plan

1. PENDING

## Tests

- PENDING

## Stop conditions

- PENDING

## Scope

<!-- task-delivery:scope
PENDING
-->
<!-- task-delivery:plan:end -->

## Plan review

PENDING

## Delivery result

PENDING
"""


def plan_contract_text(path: Path, *, graph_version: str | None = None) -> str:
    text = path.read_text(encoding="utf-8")
    start = "<!-- task-delivery:plan:start -->"
    end = "<!-- task-delivery:plan:end -->"
    if start in text or end in text:
        if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
            raise GraphError("Некорректные границы task-delivery:plan в плане.")
        contract = text[text.index(start) + len(start) : text.index(end)]
        version = graph_version or graph_contract()["graph_version"]
        if version in NORMALIZED_PLAN_DIGEST_VERSIONS:
            if contract.startswith("\r\n"):
                contract = contract[2:]
            elif contract.startswith("\n"):
                contract = contract[1:]
        return contract
    return text


def plan_digest(path: Path, *, graph_version: str | None = None) -> str:
    return hashlib.sha256(
        plan_contract_text(path, graph_version=graph_version).encode("utf-8")
    ).hexdigest()


def validate_plan(path: Path, *, graph_version: str | None = None) -> tuple[str, list[str]]:
    if path.is_symlink() or not path.is_file():
        raise GraphError(f"План должен быть обычным существующим файлом: {path}")
    contract = plan_contract_text(path, graph_version=graph_version)
    text_value = path.read_text(encoding="utf-8")
    version = graph_version or graph_contract()["graph_version"]
    if version in {"3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}:
        validate_scope_markers(text_value, contract)
    placeholders = [token for token in ("PENDING", "TODO", "{{") if token in contract]
    if placeholders:
        raise GraphError("Контракт плана содержит незаполненные маркеры: " + ", ".join(placeholders))
    try:
        scope = snapshots.parse_scope(text_value)
    except snapshots.SnapshotError as exc:
        raise GraphError(str(exc)) from exc
    return plan_digest(path, graph_version=graph_version), scope


def validate_scope_markers(text_value: str, contract: str) -> None:
    # Count openers as well as complete blocks: a second malformed block must
    # not silently disappear from the scope parser.
    opener = r"<!--\s*task-delivery:scope\b"
    block = r"<!--\s*task-delivery:scope\s*\n.*?\n\s*-->"
    matches = list(re.finditer(block, text_value, flags=re.DOTALL))
    if len(re.findall(opener, text_value)) != 1 or len(matches) != 1:
        raise GraphError("План требует ровно один однозначный task-delivery:scope block.")
    if matches[0].group() not in contract:
        raise GraphError("Scope block должен находиться внутри hashed task-delivery:plan region.")


def scope_roots(paths: Any) -> list[str]:
    values = strings(paths, "reviewed scope", allow_empty=False)
    normalized = sorted({snapshots.safe_relative(item).as_posix().rstrip("/") for item in values})
    if "." in normalized:
        raise GraphError("Reviewed scope не может охватывать весь repository.")
    return [item for item in normalized if not any(
        item.startswith(parent + "/") for parent in normalized if parent != item
    )]


def validate_scope_authority(
    state: dict[str, Any], run_dir: Path, digest: str, scope: list[str]
) -> None:
    """Compare selection authority, never edited file hashes, with captured review.

    Draft full/plan runs have no review authority until a work receipt, packet
    or technical amendment exists. Legacy admission manifests retain directory
    entries, so their minimal roots conservatively recover effective selection.
    """
    candidates: list[tuple[str, list[str]]] = []
    admission = state.get("scope_authority")
    if admission is not None:
        if not isinstance(admission, dict):
            raise GraphError("Scope authority повреждена.")
        candidates.append((hex_digest(admission.get("plan_digest"), "scope authority digest"),
                           scope_roots(admission.get("scope"))))
    if state["mode"] == "implement":
        prior = state.get("task_state_snapshot", {}).get("checkpoints", {}).get("plan-review", {})
        if prior:
            if prior.get("verdict") != "pass":
                raise GraphError("Scope authority требует сохранённый approved plan review.")
            captured = prior.get("scope")
            if captured is None:
                captured_manifest = prior.get("review_scope_manifest")
                if not isinstance(captured_manifest, dict) or not captured_manifest:
                    raise GraphError("Legacy scope authority не восстанавливается; сохрани state и native handoff.")
                captured = list(captured_manifest)
            candidates.append((hex_digest(prior.get("plan_digest"), "review digest"), scope_roots(captured)))
        elif admission is None:
            raise GraphError("Legacy implement admission scope authority неоднозначна; сохрани state и native handoff.")
    for work in state.get("nodes", {}).get("work", {}).get("receipts", []):
        path = Path(str(work.get("path", "")))
        if not path.is_file() or sha256_file(path) != work.get("sha256"):
            raise GraphError("Scope authority work receipt изменился.")
        candidates.append((hex_digest(work.get("plan_digest"), "work review digest"), scope_roots(work.get("scope"))))
    chain = validate_amendment_chain(state, run_dir, current_digest=digest)
    for amendment in chain["receipts"]:
        candidates.append((amendment["before_digest"], scope_roots(amendment.get("before_scope"))))
    for record in state.get("slices", {}).values():
        path = Path(str(record.get("packet_path", "")))
        if not path.is_file() or sha256_file(path) != record.get("packet_sha256"):
            raise GraphError("Scope authority slice packet изменился.")
        packet = load_json(path)
        captured = packet.get("plan_scope")
        if captured is None:
            # Old packets captured a digest but not selection. Recover only if
            # the exact digest binds a unique contained scope (or its amendment).
            matching = [a["before_scope"] for a in chain["receipts"]
                        if a["before_digest"] == packet.get("plan_digest")]
            if matching:
                captured = matching[0]
            elif packet.get("plan_digest") == digest:
                plan = snapshots.safe_join_no_symlinks(Path(state["root"]), state["plan_path"])
                validate_scope_markers(plan.read_text(encoding="utf-8"),
                                       plan_contract_text(plan, graph_version=state.get("graph_version")))
                captured = scope
            else:
                raise GraphError("Legacy packet scope authority неоднозначна; сохрани state и native handoff.")
        candidates.append((hex_digest(packet.get("plan_digest"), "packet review digest"), scope_roots(captured)))
    expected = scope_roots(scope)
    for reviewed_digest, captured in candidates:
        cursor = reviewed_digest
        for amendment in chain["receipts"]:
            if amendment["before_digest"] == cursor:
                if scope_roots(amendment["before_scope"]) != captured:
                    raise GraphError("Scope amendment не совпадает с reviewed scope authority.")
                captured = scope_roots(amendment["after_scope"])
                cursor = amendment["after_digest"]
        if cursor != digest or captured != expected:
            raise GraphError("Effective scope изменился после review/admission; требуется authorized scope amendment или новый review.")


def exclusions(plan: str) -> list[str]:
    return [
        plan,
        ".agent-graphs",
        ".codex/task-delivery",
        ".project-start/state.json",
        ".project-start/.state.lock",
    ]


def manifest(root: Path, plan: str) -> dict[str, dict[str, Any]]:
    return snapshots.repo_manifest(root, exclusions(plan))


def requires_whole_review(state: dict[str, Any]) -> bool:
    return state.get("graph_version") in REVIEW_CONTRACT_VERSIONS and state.get("profile") in WHOLE_REVIEW_PROFILES


def profile_requires_verify(mode: str, profile: str, confidence: str = "high") -> bool:
    if confidence == "low":
        return True
    if mode == "plan":
        return False
    return profile == "critical"


def strings(value: Any, name: str, *, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise GraphError(f"{name} должен быть списком непустых строк.")
    if not allow_empty and not value:
        raise GraphError(f"{name} не должен быть пустым.")
    return value


def objects(value: Any, name: str, *, allow_empty: bool = True) -> list[dict[str, Any]]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise GraphError(f"{name} должен быть списком объектов.")
    if not allow_empty and not value:
        raise GraphError(f"{name} не должен быть пустым.")
    return value


def meaningful(value: Any, name: str, minimum: int = 8) -> str:
    text = str(value or "").strip()
    if len(text) < minimum:
        raise GraphError(f"{name} должен быть содержательным.")
    return text


def hex_digest(value: Any, name: str) -> str:
    text = str(value or "")
    if not re.fullmatch(r"[0-9a-f]{64}", text):
        raise GraphError(f"{name} должен быть SHA-256.")
    return text


def normalize_repo_paths(
    root: Path,
    value: Any,
    name: str,
    *,
    allow_empty: bool = True,
    require_files: bool = False,
) -> list[str]:
    raw_paths = strings(value, name, allow_empty=allow_empty)
    normalized: list[str] = []
    for raw in raw_paths:
        try:
            relative = snapshots.safe_relative(raw).as_posix().rstrip("/")
            path = snapshots.safe_join_no_symlinks(root, relative)
        except snapshots.SnapshotError as exc:
            raise GraphError(str(exc)) from exc
        if relative in {"", "."}:
            raise GraphError(f"{name} не может содержать корень репозитория.")
        if require_files and (path.is_symlink() or not path.is_file()):
            raise GraphError(f"{name} ссылается не на обычный файл: {relative}")
        normalized.append(relative)
    if len(set(normalized)) != len(normalized):
        raise GraphError(f"{name} не должен содержать дубликаты.")
    return normalized


def project_engineering_standard(root: Path) -> dict[str, str] | None:
    state_path = root / ".project-start/state.json"
    if not state_path.is_file():
        return None
    value = load_json(state_path)
    graph_v3 = value.get("graph_v3")
    if not isinstance(graph_v3, dict) or graph_v3.get("status") != "operational":
        return None
    coverage = graph_v3.get("coverage")
    if not isinstance(coverage, dict):
        return None
    raw = coverage.get("engineering_standard")
    if raw is None:
        return None
    relative = normalize_repo_paths(
        root,
        [raw],
        "Project Start coverage.engineering_standard",
        allow_empty=False,
        require_files=True,
    )[0]
    canonical = graph_v3.get("canonical_docs")
    if not isinstance(canonical, list) or relative not in canonical:
        raise GraphError(
            "Project Start engineering standard отсутствует в canonical_docs."
        )
    return {
        "path": relative,
        "sha256": sha256_file(snapshots.safe_join_no_symlinks(root, relative)),
    }


def validate_engineering_standard(
    state: dict[str, Any],
    artifact: dict[str, Any],
    plan_path: Path,
) -> dict[str, Any] | None:
    expected = state.get("engineering_standard")
    if not isinstance(expected, dict):
        return None
    path = expected.get("path")
    digest = expected.get("sha256")
    if not isinstance(path, str) or not isinstance(digest, str):
        raise GraphError("Task Delivery state содержит повреждённый engineering standard.")
    actual_path = snapshots.safe_join_no_symlinks(Path(state["root"]), path)
    if not actual_path.is_file() or sha256_file(actual_path) != digest:
        raise GraphError(
            "Canonical engineering standard изменился после init; нужен свежий plan/run."
        )
    if path not in plan_contract_text(plan_path):
        raise GraphError(
            "План должен явно сослаться на canonical engineering standard."
        )
    receipt = artifact.get("engineering_standard")
    if not isinstance(receipt, dict):
        raise GraphError("task.json требует engineering_standard receipt.")
    if (
        receipt.get("path") != path
        or receipt.get("sha256") != digest
        or receipt.get("status") != "applied"
    ):
        raise GraphError(
            "task.json engineering_standard должен быть applied и связан с exact path/digest."
        )
    exceptions = strings(
        receipt.get("exceptions", []),
        "engineering_standard.exceptions",
    )
    return {
        "path": path,
        "sha256": digest,
        "status": "applied",
        "exceptions": exceptions,
    }


def path_allowed(path: str, allowed: list[str]) -> bool:
    return any(path == prefix or path.startswith(prefix.rstrip("/") + "/") for prefix in allowed)


def paths_overlap(left: str, right: str) -> bool:
    return path_allowed(left, [right]) or path_allowed(right, [left])


def slice_id(value: Any) -> str:
    text = str(value or "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", text):
        raise GraphError("slice_id должен содержать 2-64 строчные буквы, цифры или дефисы.")
    return text


def slice_directory(run_dir: Path, identifier: str) -> Path:
    return run_dir / SLICES_DIR / slice_id(identifier)


def check_identity(command: str, purpose: str) -> str:
    canonical = json.dumps(
        {"command": command.strip(), "purpose": purpose.strip()},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_checks(value: Any, name: str, *, allow_empty: bool = True) -> list[dict[str, str]]:
    raw = objects(value, name, allow_empty=allow_empty)
    normalized: list[dict[str, str]] = []
    identities: set[str] = set()
    for item in raw:
        command = meaningful(item.get("command"), f"{name}.command", 3)
        purpose = meaningful(item.get("purpose"), f"{name}.purpose", 3)
        identifier = check_identity(command, purpose)
        supplied = item.get("check_id")
        if supplied is not None and supplied != identifier:
            raise GraphError(f"{name}.check_id не совпадает с canonical command/purpose.")
        if identifier in identities:
            raise GraphError(f"{name} не должен содержать повторный check_id.")
        identities.add(identifier)
        normalized.append({"check_id": identifier, "command": command, "purpose": purpose})
    return normalized


def normalize_legacy_checks(value: Any, name: str, *, allow_empty: bool = True) -> list[dict[str, str]]:
    raw = objects(value, name, allow_empty=allow_empty)
    return [
        {
            "command": meaningful(item.get("command"), f"{name}.command", 3),
            "purpose": meaningful(item.get("purpose"), f"{name}.purpose", 3),
        }
        for item in raw
    ]


def validate_test_impact(root: Path, value: Any, owned: list[str]) -> list[dict[str, Any]]:
    policy = graph_contract()["test_policy"]
    raw = objects(value, "test_impact", allow_empty=False)
    normalized: list[dict[str, Any]] = []
    levels_seen: set[str] = set()
    for item in raw:
        level = item.get("level")
        action = item.get("action")
        if level not in policy["impact_levels"] or action not in policy["impact_actions"]:
            raise GraphError("test_impact требует допустимые level и action.")
        if level in levels_seen:
            raise GraphError("test_impact допускает одну классификацию на test level.")
        levels_seen.add(level)
        reason = meaningful(item.get("reason"), f"test_impact {level}.reason")
        paths = normalize_repo_paths(root, item.get("paths", []), f"test_impact {level}.paths")
        if action == "not-applicable":
            if paths:
                raise GraphError("not-applicable test impact не должен содержать paths.")
        else:
            if not paths:
                raise GraphError(f"test_impact {level}:{action} требует test paths.")
            outside = snapshots.outside_scope(paths, owned)
            if outside:
                raise GraphError("Test paths должны входить в slice ownership: " + ", ".join(outside))
            if action in {"reuse", "update"}:
                for relative in paths:
                    path = snapshots.safe_join_no_symlinks(root, relative)
                    if path.is_symlink() or not path.is_file():
                        raise GraphError(f"test_impact {action} требует существующий файл: {relative}")
            if action == "add":
                for relative in paths:
                    path = snapshots.safe_join_no_symlinks(root, relative)
                    if path.exists() or path.is_symlink():
                        raise GraphError(f"test_impact add требует новый отсутствующий путь: {relative}")
        normalized.append({"level": level, "action": action, "paths": paths, "reason": reason})
    missing = set(policy["required_impact_levels"]).difference(levels_seen)
    if missing:
        raise GraphError("test_impact должен классифицировать unit, integration и e2e: " + ", ".join(sorted(missing)))
    return normalized


def validate_test_records(
    value: Any,
    name: str,
    *,
    require_pass: bool,
    include_check_id: bool = True,
) -> list[dict[str, Any]]:
    records = objects(value, name)
    normalized: list[dict[str, Any]] = []
    identities: set[str] = set()
    for item in records:
        command = meaningful(item.get("command"), f"{name}.command", 3)
        purpose = meaningful(item.get("purpose"), f"{name}.purpose", 3)
        status = item.get("status")
        exit_code = item.get("exit_code")
        if status not in {"passed", "failed", "not-run"} or not isinstance(exit_code, int):
            raise GraphError(f"{name} требует status passed|failed|not-run и целый exit_code.")
        if require_pass and (status != "passed" or exit_code != 0):
            raise GraphError(f"{name} должен содержать только прошедшие проверки.")
        identifier = check_identity(command, purpose)
        supplied = item.get("check_id")
        if include_check_id:
            if supplied is not None and supplied != identifier:
                raise GraphError(f"{name}.check_id не совпадает с canonical command/purpose.")
            if identifier in identities:
                raise GraphError(f"{name} не должен содержать повторный check_id.")
            identities.add(identifier)
        record = {
            "command": command,
            "purpose": purpose,
            "status": status,
            "exit_code": exit_code,
        }
        if include_check_id:
            record["check_id"] = identifier
        normalized.append(record)
    return normalized


def validate_capability_context(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise GraphError("capability_context должен быть объектом.")
    limit = int(graph_contract()["limits"]["max_selected_skills_per_slice"])
    skills = objects(value.get("skills", []), "capability_context.skills")
    if len(skills) > limit:
        raise GraphError(f"Slice допускает не более {limit} выбранных skills.")
    normalized_skills: list[dict[str, Any]] = []
    names: set[str] = set()
    for item in skills:
        name = str(item.get("name") or "")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", name) or name in names:
            raise GraphError("Каждый selected skill требует уникальное переносимое имя.")
        reason = meaningful(item.get("reason"), f"skill {name}.reason")
        required = item.get("required")
        if not isinstance(required, bool):
            raise GraphError(f"skill {name}.required должен быть boolean.")
        names.add(name)
        normalized_skills.append({"name": name, "reason": reason, "required": required})
    mcp = objects(value.get("mcp", []), "capability_context.mcp")
    normalized_mcp: list[dict[str, str]] = []
    receipts: set[str] = set()
    for item in mcp:
        receipt = str(item.get("receipt") or "")
        mode = item.get("mode")
        if (
            not receipt.startswith("mcp:")
            or receipt.startswith("mcp:fallback:")
            or len(receipt) < 6
            or receipt in receipts
        ):
            raise GraphError("MCP context требует уникальный receipt mcp:<server>.")
        if mode not in {"provided", "call-required"}:
            raise GraphError("MCP context mode должен быть provided или call-required.")
        if mode == "call-required" and receipt.startswith("mcp:fallback:"):
            raise GraphError("MCP fallback нельзя требовать как worker call.")
        receipts.add(receipt)
        normalized_mcp.append(
            {"receipt": receipt, "mode": mode, "purpose": meaningful(item.get("purpose"), "mcp purpose")}
        )
    return {"skills": normalized_skills, "mcp": normalized_mcp}


def validate_worker_capabilities(packet: dict[str, Any], receipt: dict[str, Any], status: str) -> list[dict[str, str]]:
    used = objects(receipt.get("capabilities_used", []), "capabilities_used")
    normalized: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in used:
        kind = item.get("kind")
        name = str(item.get("name") or "")
        state = item.get("status")
        if kind not in {"skill", "mcp"} or not name or (kind, name) in seen:
            raise GraphError("capabilities_used требует уникальные kind/name.")
        allowed = {"applied", "unavailable", "skipped"} if kind == "skill" else {"consumed", "called", "unavailable"}
        if state not in allowed:
            raise GraphError(f"Некорректный capability status для {kind}:{name}.")
        seen.add((kind, name))
        normalized.append(
            {"kind": kind, "name": name, "status": state, "evidence": meaningful(item.get("evidence"), "capability evidence")}
        )
    by_key = {(item["kind"], item["name"]): item["status"] for item in normalized}
    for skill in packet["capability_context"]["skills"]:
        if ("skill", skill["name"]) not in by_key:
            raise GraphError(f"Worker не отчитался о selected skill: {skill['name']}")
    for mcp in packet["capability_context"]["mcp"]:
        if ("mcp", mcp["receipt"]) not in by_key:
            raise GraphError(f"Worker не отчитался о MCP context: {mcp['receipt']}")
    if status in {"done", "done_with_concerns"}:
        for skill in packet["capability_context"]["skills"]:
            if skill["required"] and by_key.get(("skill", skill["name"])) != "applied":
                raise GraphError(f"Worker не применил обязательный skill: {skill['name']}")
        for mcp in packet["capability_context"]["mcp"]:
            actual = by_key.get(("mcp", mcp["receipt"]))
            expected = {"called"} if mcp["mode"] == "call-required" else {"called", "consumed"}
            if actual not in expected:
                raise GraphError(f"Worker не использовал обязательный MCP context: {mcp['receipt']}")
    return normalized


def validate_amendment_chain(
    state: dict[str, Any], run_dir: Path, *, current_digest: str | None = None
) -> dict[str, Any]:
    records = state.get("scope_amendments", [])
    if not isinstance(records, list):
        raise GraphError("Scope amendment registry повреждён.")
    if not records:
        digest = current_digest or plan_digest(
            snapshots.safe_join_no_symlinks(Path(state["root"]), state["plan_path"]),
            graph_version=state.get("graph_version"),
        )
        return {"base_digest": digest, "effective_digest": digest, "receipts": []}
    cursor: str | None = None
    validated: list[dict[str, Any]] = []
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise GraphError("Scope amendment registry содержит не объект.")
        expected_path = run_dir / SCOPE_AMENDMENTS_DIR / f"{index:02d}.json"
        path = Path(str(record.get("path", "")))
        if path.resolve(strict=False) != expected_path.resolve(strict=False):
            raise GraphError("Scope amendment receipt имеет неожиданный путь.")
        if not path.is_file() or sha256_file(path) != record.get("sha256"):
            raise GraphError("Scope amendment receipt изменился после record.")
        artifact = load_json(path)
        if artifact.get("schema_version") != 1 or artifact.get("authority") != "root-technical":
            raise GraphError("Scope amendment receipt имеет неподдерживаемый contract.")
        meaningful(artifact.get("plan_review_receipt"), "amendment.plan_review_receipt", 6)
        before = hex_digest(artifact.get("before_digest"), "amendment.before_digest")
        after = hex_digest(artifact.get("after_digest"), "amendment.after_digest")
        if cursor is not None and before != cursor:
            raise GraphError("Scope amendment digest chain разорван.")
        if record.get("before_digest") != before or record.get("after_digest") != after:
            raise GraphError("Scope amendment registry не совпадает с receipt.")
        before_scope = scope_roots(artifact.get("before_scope"))
        after_scope = scope_roots(artifact.get("after_scope"))
        added = scope_roots(artifact.get("added_paths"))
        if after_scope != scope_roots(before_scope + added):
            raise GraphError("Scope amendment paths не совпадают с immutable added_paths.")
        if validated and before_scope != scope_roots(validated[-1]["after_scope"]):
            raise GraphError("Scope amendment selection chain разорван.")
        cursor = after
        validated.append(artifact)
    effective = current_digest or plan_digest(
        snapshots.safe_join_no_symlinks(Path(state["root"]), state["plan_path"]),
        graph_version=state.get("graph_version"),
    )
    if cursor != effective:
        raise GraphError("Текущий план не совпадает с effective scope-amendment digest.")
    return {
        "base_digest": validated[0]["before_digest"],
        "effective_digest": effective,
        "receipts": validated,
    }


def reviewed_digest_is_effective(
    state: dict[str, Any], run_dir: Path, reviewed_digest: Any, current_digest: str
) -> bool:
    if reviewed_digest == current_digest:
        return True
    chain = validate_amendment_chain(state, run_dir, current_digest=current_digest)
    return chain["base_digest"] == reviewed_digest and chain["effective_digest"] == current_digest


def verification_repair_work_sha(state: dict[str, Any]) -> str | None:
    if state.get("current") != "work" or state.get("status") != "running":
        return None
    receipts = state.get("nodes", {}).get("verify", {}).get("receipts", [])
    if not isinstance(receipts, list) or not receipts:
        return None
    latest = receipts[-1]
    if not isinstance(latest, dict) or latest.get("outcome") != "failed":
        return None
    return hex_digest(latest.get("work_sha256"), "verification repair work_sha256")


def load_context_checkpoint(state: dict[str, Any], run_dir: Path) -> tuple[dict[str, Any], str]:
    context = state.get("context")
    if not isinstance(context, dict):
        raise GraphError("Run context registry повреждён.")
    path = run_dir / CONTEXT_CHECKPOINT_NAME
    expected = context.get("latest_checkpoint_sha256")
    if not isinstance(expected, str) or not path.is_file() or sha256_file(path) != expected:
        raise GraphError("Latest context checkpoint отсутствует или изменился.")
    checkpoint = load_json(path)
    if (
        checkpoint.get("schema_version") != graph_contract()["context_policy"]["checkpoint_schema_version"]
        or checkpoint.get("run_id") != state["run_id"]
        or checkpoint.get("task_id") != state["task_id"]
        or checkpoint.get("graph_version") != state["graph_version"]
    ):
        raise GraphError("Context checkpoint связан с другим Task Delivery run.")
    current_plan = snapshots.safe_join_no_symlinks(Path(state["root"]), state["plan_path"])
    current_plan_digest = plan_digest(
        current_plan, graph_version=state.get("graph_version")
    )
    _, current_scope = validate_plan(current_plan, graph_version=state.get("graph_version"))
    validate_scope_authority(state, run_dir, current_plan_digest, current_scope)
    if checkpoint.get("plan_digest") != current_plan_digest:
        raise GraphError("Context checkpoint связан с другим plan digest.")
    validate_amendment_chain(state, run_dir, current_digest=current_plan_digest)
    expected_amendments = [item["sha256"] for item in state.get("scope_amendments", [])]
    if checkpoint.get("scope_amendment_receipts") != expected_amendments:
        raise GraphError("Context checkpoint не совпадает с immutable scope amendment chain.")
    if scope_roots(checkpoint.get("plan_scope")) != scope_roots(current_scope):
        raise GraphError("Context checkpoint не совпадает с reviewed scope authority.")
    current_repository_digest = snapshots.manifest_digest(
        manifest(Path(state["root"]), state["plan_path"])
    )
    if checkpoint.get("repository_digest") != current_repository_digest:
        raise GraphError("Repository изменился после accepted context checkpoint.")
    return checkpoint, expected


def register_slice(run_dir: Path, draft_path: Path) -> dict[str, Any]:
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
            efficiency_contract = (
                uses_code_first_contract(state)
            )
            if not staged_contract and state.get("graph_version") != "3.3.0":
                raise GraphError("Slice delegation недоступен для этой legacy Task Delivery версии.")
            if state["status"] != "running" or state["current"] != "work":
                raise GraphError("Slice можно зарегистрировать только внутри готового work.")
            if state["mode"] == "plan":
                raise GraphError("Режим plan не запускает implementation workers.")
            if (
                state["profile"] == "light"
                and state.get("implementation_strategy_request")
                != "delegated-sequential"
            ):
                raise GraphError("Профиль light использует root-only implementation.")
            if state.get("implementation_strategy_request") == "root-only":
                raise GraphError("Run явно закреплён за root-only implementation.")
            if staged_contract:
                accepted = [item for item in state.get("slices", {}).values() if item.get("status") == "accepted"]
                if accepted:
                    _, checkpoint_sha = load_context_checkpoint(state, run_dir)
                    if state.get("context", {}).get("rehydrated_checkpoint_sha256") != checkpoint_sha:
                        raise GraphError("Перед следующим slice выполни context-rehydrate для latest checkpoint.")
            draft = load_json(draft_path.resolve())
            expected_schema = graph_contract()["test_policy"]["packet_schema_version"] if staged_contract else 1
            if draft.get("schema_version") != expected_schema:
                raise GraphError(f"Slice draft требует schema_version {expected_schema}.")
            identifier = slice_id(draft.get("slice_id"))
            strategy = draft.get("strategy")
            if strategy not in {"delegated-sequential", "delegated-parallel"}:
                raise GraphError("Slice strategy должна быть delegated-sequential или delegated-parallel.")
            policy = graph_contract()["delegation_policy"]
            if strategy == "delegated-parallel" and not policy["parallel_write_enabled"]:
                raise GraphError("Parallel write slices отключены до проверяемой worktree isolation.")
            records = state.setdefault("slices", {})
            if identifier in records:
                raise GraphError(f"Slice уже зарегистрирован: {identifier}")
            successful_unaccepted = [
                name
                for name, item in records.items()
                if item.get("worker_status") in {"done", "done_with_concerns"}
                and item.get("status") != "accepted"
            ]
            if staged_contract and successful_unaccepted:
                raise GraphError(
                    "Перед следующим slice root обязан выполнить slice-accept: "
                    + ", ".join(sorted(successful_unaccepted))
                )
            repair_work_sha = verification_repair_work_sha(state) if staged_contract else None
            repair_for = draft.get("repair_for_work_sha256")
            repair_records = [
                item for item in records.values() if item.get("repair_for_work_sha256") is not None
            ]
            normal_records = [
                item for item in records.values() if item.get("repair_for_work_sha256") is None
            ]
            if repair_work_sha is not None:
                if state.get("implementation_strategy") != "delegated-sequential":
                    raise GraphError("Verifier repair slice допустим только для уже delegated candidate.")
                if repair_for != repair_work_sha:
                    raise GraphError(
                        "Verifier repair slice требует exact repair_for_work_sha256 rejected candidate."
                    )
                if len(repair_records) >= int(
                    graph_contract()["limits"]["max_verification_repair_slices"]
                ):
                    raise GraphError("Превышен отдельный лимит verifier repair slices.")
            else:
                if repair_for is not None:
                    raise GraphError("repair_for_work_sha256 допустим только после verifier reject.")
                unresolved = [
                    name
                    for name, item in records.items()
                    if item.get("worker_status") in {"needs_context", "blocked"}
                    and not any(
                        Path(str(successor.get("packet_path", ""))).is_file()
                        and load_json(Path(successor["packet_path"])).get("supersedes") == name
                        for successor in records.values()
                    )
                ]
                if staged_contract and unresolved and draft.get("supersedes") != unresolved[-1]:
                    raise GraphError(
                        "Следующий normal slice обязан supersedes exact unresolved slice: "
                        + unresolved[-1]
                    )
                if not adaptive_delegation(state) and len(normal_records) >= slice_estimate(state):
                    raise GraphError("Превышен лимит normal slice packets для одного run.")
            current_strategy = state.get("implementation_strategy", "root-only")
            if current_strategy not in {"root-only", strategy}:
                raise GraphError("Нельзя смешивать implementation strategies внутри одного run.")
            if strategy == "delegated-sequential" and any(item.get("status") == "ready" for item in records.values()):
                raise GraphError("Delegated-sequential допускает только один активный slice.")
            plan_path = snapshots.safe_join_no_symlinks(root, state["plan_path"])
            digest, scope = validate_plan(
                plan_path, graph_version=state.get("graph_version")
            )
            validate_scope_authority(state, run_dir, digest, scope)
            if state["mode"] == "implement":
                prior = state.get("task_state_snapshot", {}).get("checkpoints", {}).get("plan-review")
                if (
                    not isinstance(prior, dict)
                    or not reviewed_digest_is_effective(state, run_dir, prior.get("plan_digest"), digest)
                    or prior.get("verdict") != "pass"
                ):
                    raise GraphError("Implement slice требует точный сохранённый plan review.")
                if requires_whole_review(state) and not checkpoint_plan_reviewer(prior):
                    raise GraphError("Complex/critical implement slice требует independent plan review.")
                plan_review = {"mode": "reused", "receipt": "task-state:plan-review"}
            else:
                raw_review = draft.get("plan_review")
                if not isinstance(raw_review, dict):
                    raise GraphError("Full slice draft требует plan_review до делегации.")
                review_mode = raw_review.get("mode")
                review_receipt = meaningful(raw_review.get("receipt"), "plan_review.receipt", 6)
                allowed_review_modes = {"self", "independent"}
                if review_mode not in allowed_review_modes:
                    raise GraphError("Full slice plan_review mode должен быть self или independent.")
                if (
                    requires_whole_review(state)
                    or (not uses_code_first_contract(state) and state["profile"] in WHOLE_REVIEW_PROFILES)
                ) and (
                    review_mode != "independent" or review_receipt == "root:self-review"
                ):
                    raise GraphError("Complex/critical slice требует independent plan review до worker.")
                plan_review = {"mode": review_mode, "receipt": review_receipt}
            root_only_amendment_receipts: list[str] = []
            for amendment in state.get("scope_amendments", []):
                amendment_path = Path(str(amendment.get("path", "")))
                if not amendment_path.is_file() or sha256_file(amendment_path) != amendment.get("sha256"):
                    raise GraphError("Scope amendment receipt изменился перед slice-create.")
                amendment_artifact = load_json(amendment_path)
                if amendment_artifact.get("review_source") == "root-only-full":
                    root_only_amendment_receipts.append(
                        meaningful(
                            amendment_artifact.get("plan_review_receipt"),
                            "root-only amendment review receipt",
                            6,
                        )
                    )
            if any(receipt != plan_review["receipt"] for receipt in root_only_amendment_receipts):
                raise GraphError(
                    "Delegated packet должен сохранить exact review receipt root-only scope amendment."
                )
            owned = normalize_repo_paths(root, draft.get("owned_paths"), "owned_paths", allow_empty=False)
            outside_plan = snapshots.outside_scope(owned, scope)
            if outside_plan:
                raise GraphError("Slice ownership выходит за scope плана: " + ", ".join(outside_plan))
            excluded = normalize_repo_paths(root, draft.get("excluded_paths", []), "excluded_paths")
            overlap = sorted({f"{left} ↔ {right}" for left in owned for right in excluded if paths_overlap(left, right)})
            if overlap:
                raise GraphError("owned_paths пересекаются с excluded_paths: " + ", ".join(overlap))
            must_read = normalize_repo_paths(root, draft.get("must_read"), "must_read", allow_empty=False, require_files=True)
            engineering_standard = state.get("engineering_standard")
            if isinstance(engineering_standard, dict):
                standard_path = str(engineering_standard.get("path") or "")
                standard_file = snapshots.safe_join_no_symlinks(root, standard_path)
                if (
                    not standard_file.is_file()
                    or sha256_file(standard_file) != engineering_standard.get("sha256")
                ):
                    raise GraphError(
                        "Canonical engineering standard изменился до slice-create."
                    )
                if standard_path not in must_read:
                    must_read.append(standard_path)
            snapshots_read = [
                {"path": relative, "sha256": sha256_file(snapshots.safe_join_no_symlinks(root, relative))}
                for relative in must_read
            ]
            known_facts = objects(draft.get("known_facts", []), "known_facts")
            normalized_facts: list[dict[str, str]] = []
            for fact in known_facts:
                source = normalize_repo_paths(root, [fact.get("source")], "known_facts.source", require_files=True)[0]
                normalized_facts.append(
                    {"fact": meaningful(fact.get("fact"), "known fact"), "source": source}
                )
            stop_questions = strings(draft.get("stop_questions", []), "stop_questions")
            acceptance = strings(draft.get("acceptance"), "acceptance", allow_empty=False)
            if staged_contract:
                test_impact = validate_test_impact(root, draft.get("test_impact"), owned)
                slice_checks = normalize_checks(draft.get("slice_checks"), "slice_checks", allow_empty=False)
                deferred_final_checks = normalize_checks(
                    draft.get("deferred_final_checks", []), "deferred_final_checks"
                )
                e2e_impact = next(item for item in test_impact if item["level"] == "e2e")
                if e2e_impact["action"] != "not-applicable" and not deferred_final_checks:
                    raise GraphError(
                        "Applicable E2E impact требует хотя бы один deferred_final_check для финального flow."
                    )
            else:
                test_impact = []
                slice_checks = normalize_legacy_checks(
                    draft.get("verification_commands"), "verification_commands", allow_empty=False
                )
                deferred_final_checks = []
            objective = meaningful(draft.get("objective"), "slice objective", 12)
            capability_context = validate_capability_context(draft.get("capability_context", {}))
            supersedes = draft.get("supersedes")
            retry_evidence: str | None = None
            if supersedes is not None:
                supersedes = slice_id(supersedes)
                previous = records.get(supersedes)
                if not previous or previous.get("worker_status") not in {"needs_context", "blocked"}:
                    raise GraphError("supersedes должен ссылаться на needs_context или blocked slice.")
                if efficiency_contract:
                    retry_evidence = meaningful(
                        draft.get("retry_evidence"),
                        "retry_evidence для same-scope successor",
                        12,
                    )
            baseline = manifest(root, state["plan_path"])
            target_dir = slice_directory(run_dir, identifier)
            baseline_path = target_dir / SLICE_BASELINE_NAME
            packet = {
                "schema_version": expected_schema,
                "slice_id": identifier,
                "strategy": strategy,
                "plan_digest": digest,
                "plan_scope": scope,
                "base_repo_digest": snapshots.manifest_digest(baseline),
                "objective": objective,
                "plan_review": plan_review,
                "owned_paths": owned,
                "excluded_paths": excluded,
                "must_read": snapshots_read,
                "engineering_standard": engineering_standard,
                "known_facts": normalized_facts,
                "stop_questions": stop_questions,
                "acceptance": acceptance,
                **(
                    {
                        "test_impact": test_impact,
                        "slice_checks": slice_checks,
                        "deferred_final_checks": deferred_final_checks,
                        "context_checkpoint": (
                            {
                                "path": str(run_dir / CONTEXT_CHECKPOINT_NAME),
                                "sha256": state.get("context", {}).get("latest_checkpoint_sha256"),
                            }
                            if state.get("context", {}).get("latest_checkpoint_sha256")
                            else None
                        ),
                    }
                    if staged_contract
                    else {"verification_commands": slice_checks}
                ),
                "capability_context": capability_context,
                "supersedes": supersedes,
                **({"retry_evidence": retry_evidence} if retry_evidence else {}),
                **({"repair_for_work_sha256": repair_work_sha} if repair_work_sha else {}),
                "created_at": now(),
            }
            packet_path = target_dir / SLICE_PACKET_NAME
            try:
                target_dir.mkdir(parents=True, exist_ok=False)
                atomic_json(baseline_path, baseline)
                atomic_json(packet_path, packet)
                packet_sha = sha256_file(packet_path)
                record = {
                    "slice_id": identifier,
                    "strategy": strategy,
                    "status": "ready",
                    "packet_path": str(packet_path),
                    "packet_sha256": packet_sha,
                    "baseline_path": str(baseline_path),
                    "base_repo_digest": packet["base_repo_digest"],
                    "worker_status": None,
                    "receipt_path": None,
                    "receipt_sha256": None,
                    "repair_for_work_sha256": repair_work_sha,
                    "created_at": packet["created_at"],
                }
                records[identifier] = record
                state["implementation_strategy"] = strategy
                save_run(run_dir, state)
            except Exception:
                records.pop(identifier, None)
                packet_path.unlink(missing_ok=True)
                baseline_path.unlink(missing_ok=True)
                with contextlib.suppress(OSError):
                    target_dir.rmdir()
                raise
    return result(
        "ready",
        "Slice packet зафиксирован; передай worker точный path и SHA-256.",
        artifacts=[str(packet_path), str(baseline_path)],
        data={"slice_id": identifier, "packet": str(packet_path), "packet_sha256": packet_sha},
    )


def validate_worker_test_changes(
    root: Path,
    packet: dict[str, Any],
    receipt: dict[str, Any],
    changed: list[str],
    status: str,
) -> list[dict[str, Any]]:
    raw = objects(receipt.get("test_changes"), "test_changes", allow_empty=False)
    by_level: dict[str, dict[str, Any]] = {}
    for item in raw:
        level = item.get("level")
        action = item.get("action")
        if not isinstance(level, str) or level in by_level:
            raise GraphError("test_changes требует уникальный test level.")
        paths = normalize_repo_paths(root, item.get("paths", []), f"test_changes {level}.paths")
        by_level[level] = {"level": level, "action": action, "paths": paths}
    expected = {item["level"]: item for item in packet["test_impact"]}
    if set(by_level) != set(expected):
        raise GraphError("Worker test_changes должен покрыть точный test_impact packet.")
    normalized: list[dict[str, Any]] = []
    for level, impact in expected.items():
        actual = by_level[level]
        if actual["action"] != impact["action"] or actual["paths"] != impact["paths"]:
            raise GraphError(f"Worker test_changes не совпадает с packet для {level}.")
        if (
            status in {"done", "done_with_concerns"}
            and impact["action"] in {"add", "update"}
            and any(path not in changed for path in impact["paths"])
        ):
            raise GraphError(f"Worker обязан изменить объявленные {level} tests для action {impact['action']}.")
        if (
            status in {"done", "done_with_concerns"}
            and impact["action"] == "reuse"
            and any(path in changed for path in impact["paths"])
        ):
            raise GraphError(f"Worker изменил {level} test, объявленный reuse; используй action update.")
        normalized.append(actual)
    return normalized


def record_slice(run_dir: Path, identifier: str, receipt_path: Path) -> dict[str, Any]:
    identifier = slice_id(identifier)
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
            if not staged_contract and state.get("graph_version") != "3.3.0":
                raise GraphError("Worker receipts недоступны для этой legacy Task Delivery версии.")
            if state["status"] != "running" or state["current"] != "work":
                raise GraphError("Worker receipt можно записать только внутри work.")
            record = state.get("slices", {}).get(identifier)
            if not record or record.get("status") != "ready":
                raise GraphError("Slice не найден или уже имеет receipt.")
            packet_path = Path(record["packet_path"])
            baseline_path = Path(record["baseline_path"])
            if sha256_file(packet_path) != record["packet_sha256"]:
                raise GraphError("Slice packet изменился после регистрации.")
            packet = load_json(packet_path)
            baseline = snapshots.load_manifest(baseline_path)
            if snapshots.manifest_digest(baseline) != record["base_repo_digest"]:
                raise GraphError("Slice baseline изменился после регистрации.")
            current_plan = snapshots.safe_join_no_symlinks(root, state["plan_path"])
            if (
                plan_digest(current_plan, graph_version=state.get("graph_version"))
                != packet["plan_digest"]
            ):
                raise GraphError("План изменился после выдачи slice packet; создай новый packet.")
            current_digest, current_scope = validate_plan(current_plan, graph_version=state.get("graph_version"))
            validate_scope_authority(state, run_dir, current_digest, current_scope)
            receipt = load_json(receipt_path.resolve())
            expected_schema = graph_contract()["test_policy"]["packet_schema_version"] if staged_contract else 1
            if receipt.get("schema_version") != expected_schema or slice_id(receipt.get("slice_id")) != identifier:
                raise GraphError(f"Worker receipt требует schema_version {expected_schema} и точный slice_id.")
            if receipt.get("packet_sha256") != record["packet_sha256"]:
                raise GraphError("Worker receipt связан с другим slice packet.")
            worker_receipt = meaningful(receipt.get("worker_receipt"), "worker_receipt", 6)
            status = receipt.get("status")
            if status not in WORKER_STATUSES:
                raise GraphError("Worker status должен быть done|done_with_concerns|needs_context|blocked.")
            changed = snapshots.changed_paths(baseline, manifest(root, state["plan_path"]))
            declared = normalize_repo_paths(root, receipt.get("changed_paths", []), "changed_paths")
            if sorted(declared) != changed:
                raise GraphError("Worker changed_paths не совпадает с дельтой slice baseline.")
            outside = snapshots.outside_scope(changed, packet["owned_paths"])
            if outside:
                raise GraphError("Worker изменил пути вне slice ownership: " + ", ".join(outside[:20]))
            if status in {"done", "done_with_concerns"} and not changed:
                raise GraphError("Завершённый implementation slice требует фактическую дельту.")
            if staged_contract and status in {"needs_context", "blocked"} and changed:
                raise GraphError(
                    "needs_context/blocked slice не может оставлять непринятую дельту; "
                    "worker должен откатить только собственные edits по pre-edit patch, сохранив user baseline."
                )
            tests = validate_test_records(
                receipt.get("tests", []),
                "worker tests",
                require_pass=status in {"done", "done_with_concerns"},
                include_check_id=staged_contract,
            )
            if status in {"done", "done_with_concerns"}:
                assigned = packet["slice_checks"] if staged_contract else packet["verification_commands"]
                if staged_contract:
                    expected = {item["check_id"] for item in assigned}
                    actual = {item["check_id"] for item in tests if item["status"] == "passed"}
                else:
                    expected = {(item["command"], item["purpose"]) for item in assigned}
                    actual = {
                        (item["command"], item["purpose"])
                        for item in tests
                        if item["status"] == "passed"
                    }
                missing = expected - actual
                if missing:
                    raise GraphError("Worker не выполнил назначенные slice checks.")
            concerns = strings(receipt.get("concerns", []), "concerns")
            risks = strings(receipt.get("residual_risks", []), "residual_risks")
            if status == "done" and concerns:
                raise GraphError("Статус done не должен скрывать concerns; используй done_with_concerns.")
            if status == "done_with_concerns" and not concerns:
                raise GraphError("done_with_concerns требует непустой concerns.")
            context_request = str(receipt.get("context_request") or "").strip()
            blocker = str(receipt.get("blocker") or "").strip()
            if status == "needs_context" and len(context_request) < 8:
                raise GraphError("needs_context требует содержательный context_request.")
            if status == "blocked" and len(blocker) < 8:
                raise GraphError("blocked требует содержательный blocker.")
            artifacts = normalize_repo_paths(root, receipt.get("artifacts", []), "artifacts")
            for relative in artifacts:
                if not snapshots.safe_join_no_symlinks(root, relative).exists():
                    raise GraphError(f"Worker artifact не существует: {relative}")
            discoveries = objects(receipt.get("discoveries", []), "discoveries")
            normalized_discoveries: list[dict[str, str]] = []
            for discovery in discoveries:
                source = normalize_repo_paths(
                    root, [discovery.get("source")], "discoveries.source", require_files=True
                )[0]
                normalized_discoveries.append(
                    {"fact": meaningful(discovery.get("fact"), "discovery fact"), "source": source}
                )
            test_changes = (
                validate_worker_test_changes(root, packet, receipt, changed, status) if staged_contract else []
            )
            deferred = (
                normalize_checks(receipt.get("deferred_final_checks", []), "worker deferred_final_checks")
                if staged_contract
                else []
            )
            if staged_contract and deferred != packet["deferred_final_checks"]:
                raise GraphError("Worker deferred_final_checks не совпадают с packet.")
            canonical = {
                "schema_version": expected_schema,
                "slice_id": identifier,
                "packet_sha256": record["packet_sha256"],
                "worker_receipt": worker_receipt,
                "status": status,
                "summary": meaningful(receipt.get("summary"), "worker summary", 12),
                "changed_paths": changed,
                "tests": tests,
                **(
                    {"test_changes": test_changes, "deferred_final_checks": deferred}
                    if staged_contract
                    else {}
                ),
                "artifacts": artifacts,
                "capabilities_used": validate_worker_capabilities(packet, receipt, status),
                "concerns": concerns,
                "residual_risks": risks,
                "discoveries": normalized_discoveries,
                "context_request": context_request or None,
                "blocker": blocker or None,
                "recorded_at": now(),
            }
            target = slice_directory(run_dir, identifier) / "worker-receipt.json"
            atomic_json(target, canonical)
            record.update(
                {
                    "status": "recorded",
                    "worker_status": status,
                    "worker_receipt": worker_receipt,
                    "receipt_path": str(target),
                    "receipt_sha256": sha256_file(target),
                    "changed_paths": changed,
                    "recorded_at": canonical["recorded_at"],
                }
            )
            terminal_unsuccessful = False
            if staged_contract and status in {"needs_context", "blocked"}:
                normal_count = sum(
                    item.get("repair_for_work_sha256") is None
                    for item in state.get("slices", {}).values()
                )
                failure_chain = 1
                predecessor = packet.get("supersedes")
                while predecessor:
                    previous = state.get("slices", {}).get(predecessor)
                    if not previous or previous.get("worker_status") not in {
                        "needs_context",
                        "blocked",
                    }:
                        break
                    failure_chain += 1
                    previous_packet = load_json(Path(previous["packet_path"]))
                    predecessor = previous_packet.get("supersedes")
                terminal_unsuccessful = (
                    record.get("repair_for_work_sha256") is not None
                    or failure_chain
                    >= int(
                        graph_contract()["work_policy"]["budgets"][
                            "max_no_new_evidence_iterations"
                        ]
                    )
                    or (not adaptive_delegation(state) and normal_count >= slice_estimate(state))
                )
                if terminal_unsuccessful:
                    state["status"] = "blocked"
                    state["nodes"]["work"]["status"] = "failed"
                    state["node_retries"]["work"] = graph_contract()["limits"]["max_node_retries"]
            save_run(run_dir, state)
    if terminal_unsuccessful:
        return result(
            "blocked",
            "Последний допустимый slice завершился без принятой дельты; нужен новый reviewed run, а не скрытый обход лимита.",
            artifacts=[str(target)],
            data={
                "slice_id": identifier,
                "status": status,
                "packet_sha256": record["packet_sha256"],
                "receipt_sha256": record["receipt_sha256"],
            },
        )
    return result(
        "recorded",
        f"Worker receipt зафиксирован со статусом {status}; root обязан проверить реальный diff.",
        artifacts=[str(target)],
        data={
            "slice_id": identifier,
            "status": status,
            "packet_sha256": record["packet_sha256"],
            "receipt_sha256": record["receipt_sha256"],
        },
    )

def write_context_checkpoint(state: dict[str, Any], run_dir: Path, *, next_objective: str) -> tuple[Path, str]:
    root = Path(state["root"])
    plan_path = snapshots.safe_join_no_symlinks(root, state["plan_path"])
    digest, scope = validate_plan(
        plan_path, graph_version=state.get("graph_version")
    )
    validate_scope_authority(state, run_dir, digest, scope)
    accepted: list[dict[str, Any]] = []
    deferred_by_id: dict[str, dict[str, str]] = {}
    verified_discoveries: list[dict[str, str]] = []
    for identifier, record in sorted(state.get("slices", {}).items()):
        if record.get("status") != "accepted":
            continue
        packet_path = Path(record["packet_path"])
        receipt_path = Path(record["receipt_path"])
        acceptance_path = Path(record["acceptance_path"])
        if (
            not packet_path.is_file()
            or sha256_file(packet_path) != record["packet_sha256"]
            or not receipt_path.is_file()
            or sha256_file(receipt_path) != record["receipt_sha256"]
            or not acceptance_path.is_file()
            or sha256_file(acceptance_path) != record["acceptance_sha256"]
        ):
            raise GraphError(f"Accepted slice artifacts изменились: {identifier}")
        packet = load_json(packet_path)
        acceptance = load_json(acceptance_path)
        for check in packet.get("deferred_final_checks", []):
            existing = deferred_by_id.get(check["check_id"])
            if existing is not None and existing != check:
                raise GraphError("Deferred final check identity conflict.")
            deferred_by_id[check["check_id"]] = check
        verified_discoveries.extend(acceptance.get("verified_discoveries", []))
        accepted.append(
            {
                "slice_id": identifier,
                "packet_sha256": record["packet_sha256"],
                "receipt_sha256": record["receipt_sha256"],
                "acceptance_sha256": record["acceptance_sha256"],
                "changed_paths": record.get("changed_paths", []),
                "root_tests": acceptance["tests"],
            }
        )
    if not accepted:
        raise GraphError("Context checkpoint требует хотя бы один accepted slice.")
    chain = validate_amendment_chain(state, run_dir, current_digest=digest)
    accepted_paths = {path for item in accepted for path in item["changed_paths"]}
    checkpoint = {
        "schema_version": graph_contract()["context_policy"]["checkpoint_schema_version"],
        "run_id": state["run_id"],
        "task_id": state["task_id"],
        "graph_version": state["graph_version"],
        "plan_path": state["plan_path"],
        "plan_digest": digest,
        "reviewed_base_digest": chain["base_digest"],
        "baseline_repo_digest": state["baseline_repo_digest"],
        "repository_digest": snapshots.manifest_digest(manifest(root, state["plan_path"])),
        "accepted_slices": accepted,
        "accepted_changed_paths": sorted(accepted_paths),
        "plan_scope": sorted(scope),
        "verified_discoveries": verified_discoveries,
        "deferred_final_checks": [deferred_by_id[key] for key in sorted(deferred_by_id)],
        "next_objective": meaningful(next_objective, "next_objective", 12),
        "scope_amendment_receipts": [item["sha256"] for item in state.get("scope_amendments", [])],
        "created_at": now(),
    }
    path = run_dir / CONTEXT_CHECKPOINT_NAME
    atomic_json(path, checkpoint)
    digest_value = sha256_file(path)
    state["context"] = {
        "latest_checkpoint_path": str(path),
        "latest_checkpoint_sha256": digest_value,
        "rehydrated_checkpoint_sha256": None,
        "rehydrated_at": None,
    }
    return path, digest_value


def accept_slice(run_dir: Path, identifier: str, acceptance_path: Path) -> dict[str, Any]:
    identifier = slice_id(identifier)
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state.get("graph_version") not in STAGED_SLICE_CONTRACT_VERSIONS:
                raise GraphError("slice-accept доступен только для staged Task Delivery runs.")
            if state["status"] != "running" or state["current"] != "work":
                raise GraphError("Slice acceptance можно записать только внутри work.")
            record = state.get("slices", {}).get(identifier)
            if not record or record.get("status") != "recorded":
                raise GraphError("Slice не имеет готового immutable worker receipt.")
            if record.get("worker_status") not in {"done", "done_with_concerns"}:
                raise GraphError("Root может принять только done или done_with_concerns slice.")
            packet = load_json(Path(record["packet_path"]))
            receipt = load_json(Path(record["receipt_path"]))
            current_plan = snapshots.safe_join_no_symlinks(root, state["plan_path"])
            if packet.get("plan_digest") != plan_digest(
                current_plan, graph_version=state.get("graph_version")
            ):
                raise GraphError("План изменился после выдачи slice packet; создай новый packet.")
            current_digest, current_scope = validate_plan(current_plan, graph_version=state.get("graph_version"))
            validate_scope_authority(state, run_dir, current_digest, current_scope)
            draft = load_json(acceptance_path.resolve())
            if draft.get("schema_version") != 1 or slice_id(draft.get("slice_id")) != identifier:
                raise GraphError("Root acceptance требует schema_version 1 и точный slice_id.")
            if (
                draft.get("packet_sha256") != record["packet_sha256"]
                or draft.get("receipt_sha256") != record["receipt_sha256"]
            ):
                raise GraphError("Root acceptance связан с другим packet или worker receipt.")
            expected_verdict = (
                "accepted_with_concerns"
                if record["worker_status"] == "done_with_concerns"
                else "accepted"
            )
            if draft.get("verdict") != expected_verdict:
                raise GraphError("Root acceptance verdict не соответствует worker status.")
            verified_paths = normalize_repo_paths(
                root,
                draft.get("verified_changed_paths"),
                "verified_changed_paths",
                allow_empty=False,
            )
            if sorted(verified_paths) != sorted(record.get("changed_paths", [])):
                raise GraphError("Root acceptance должен проверить точные worker changed_paths.")
            tests = validate_test_records(draft.get("tests"), "root acceptance tests", require_pass=True)
            assigned_ids = {item["check_id"] for item in packet["slice_checks"]}
            replayed = {item["check_id"] for item in tests}.intersection(assigned_ids)
            if len(replayed) < graph_contract()["test_policy"]["root_replay_minimum_per_slice"]:
                raise GraphError("Root acceptance должен повторить хотя бы один exact slice check.")
            resolution = strings(draft.get("concerns_resolution", []), "concerns_resolution")
            if record["worker_status"] == "done_with_concerns" and not resolution:
                raise GraphError("Принятие concerns требует явное concerns_resolution.")
            discoveries = objects(draft.get("verified_discoveries", []), "verified_discoveries")
            available = receipt.get("discoveries", [])
            normalized_discoveries: list[dict[str, str]] = []
            for discovery in discoveries:
                candidate = {
                    "fact": meaningful(discovery.get("fact"), "verified discovery fact"),
                    "source": normalize_repo_paths(
                        root,
                        [discovery.get("source")],
                        "verified discovery source",
                        require_files=True,
                    )[0],
                }
                if candidate not in available:
                    raise GraphError("Root acceptance может подтвердить только worker discovery из receipt.")
                normalized_discoveries.append(candidate)
            canonical = {
                "schema_version": 1,
                "slice_id": identifier,
                "packet_sha256": record["packet_sha256"],
                "receipt_sha256": record["receipt_sha256"],
                "verdict": expected_verdict,
                "verified_changed_paths": verified_paths,
                "tests": tests,
                "verified_discoveries": normalized_discoveries,
                "concerns_resolution": resolution,
                "next_objective": meaningful(draft.get("next_objective"), "next_objective", 12),
                "accepted_at": now(),
            }
            target = slice_directory(run_dir, identifier) / SLICE_ACCEPTANCE_NAME
            checkpoint_file = run_dir / CONTEXT_CHECKPOINT_NAME
            old_checkpoint_text = (
                checkpoint_file.read_text(encoding="utf-8") if checkpoint_file.is_file() else None
            )
            old_record = json.loads(json.dumps(record))
            old_context = json.loads(json.dumps(state.get("context", {})))
            try:
                atomic_json(target, canonical)
                record.update(
                    {
                        "status": "accepted",
                        "acceptance_path": str(target),
                        "acceptance_sha256": sha256_file(target),
                        "accepted_at": canonical["accepted_at"],
                    }
                )
                checkpoint_path, checkpoint_sha = write_context_checkpoint(
                    state, run_dir, next_objective=canonical["next_objective"]
                )
                save_run(run_dir, state)
            except Exception:
                state["slices"][identifier] = old_record
                state["context"] = old_context
                target.unlink(missing_ok=True)
                if old_checkpoint_text is None:
                    checkpoint_file.unlink(missing_ok=True)
                else:
                    atomic_text(checkpoint_file, old_checkpoint_text)
                raise
    return result(
        "accepted",
        "Slice принят root; context checkpoint зафиксирован и требует rehydrate перед следующим slice.",
        artifacts=[str(target), str(checkpoint_path)],
        data={
            "slice_id": identifier,
            "acceptance_sha256": record["acceptance_sha256"],
            "checkpoint_sha256": checkpoint_sha,
        },
    )


def rehydrate_context(run_dir: Path) -> dict[str, Any]:
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state.get("graph_version") not in STAGED_SLICE_CONTRACT_VERSIONS:
                raise GraphError("context-rehydrate доступен только для staged Task Delivery runs.")
            if state["status"] != "running" or state["current"] != "work":
                raise GraphError("Context можно rehydrate только внутри work.")
            checkpoint, digest_value = load_context_checkpoint(state, run_dir)
            state["context"]["rehydrated_checkpoint_sha256"] = digest_value
            state["context"]["rehydrated_at"] = now()
            save_run(run_dir, state)
    return result(
        "rehydrated",
        "Verified Task Delivery checkpoint загружен для следующего slice.",
        artifacts=[str(run_dir / CONTEXT_CHECKPOINT_NAME)],
        data={
            "checkpoint_sha256": digest_value,
            "plan_digest": checkpoint["plan_digest"],
            "accepted_slices": checkpoint["accepted_slices"],
            "verified_discoveries": checkpoint["verified_discoveries"],
            "deferred_final_checks": checkpoint["deferred_final_checks"],
            "next_objective": checkpoint["next_objective"],
        },
    )


def amend_scope(run_dir: Path, draft_path: Path) -> dict[str, Any]:
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state.get("graph_version") not in STAGED_SLICE_CONTRACT_VERSIONS:
                raise GraphError("scope-amend доступен только для staged Task Delivery runs.")
            if state["status"] != "running" or state["current"] != "work" or state["mode"] == "plan":
                raise GraphError("Technical scope amendment доступен только внутри implementation work.")
            if any(
                item.get("status") == "ready"
                or (
                    item.get("status") == "recorded"
                    and item.get("worker_status") in {"done", "done_with_concerns"}
                )
                for item in state.get("slices", {}).values()
            ):
                raise GraphError("Нельзя менять scope при активном незавершённом slice packet.")
            records = state.setdefault("scope_amendments", [])
            limit = int(graph_contract()["limits"]["max_root_technical_amendments"])
            if len(records) >= limit:
                raise GraphError("Превышен лимит root-technical scope amendments.")
            draft = load_json(draft_path.resolve())
            if draft.get("schema_version") != 1 or draft.get("authority") != "root-technical":
                raise GraphError("scope-amend требует schema_version 1 и authority root-technical.")
            impacts = draft.get("impacts")
            required_impacts = {
                "outcome_changed",
                "acceptance_changed",
                "public_contract_changed",
                "data_or_security_changed",
                "external_state_changed",
                "risk_profile_changed",
            }
            if (
                not isinstance(impacts, dict)
                or set(impacts) != required_impacts
                or any(value is not False for value in impacts.values())
            ):
                raise GraphError("Consequential scope amendment требует user decision и новый reviewed plan run.")
            added = normalize_repo_paths(root, draft.get("added_paths"), "added_paths", allow_empty=False)
            if len(added) > int(graph_contract()["limits"]["max_paths_per_scope_amendment"]):
                raise GraphError("Technical scope amendment допускает не более двух bounded paths.")
            policy = graph_contract()["scope_amendment_policy"]
            protected_prefixes = policy["protected_prefixes"]
            protected_names = {name.casefold() for name in policy["protected_names"]}
            for relative in added:
                parts = Path(relative).parts
                basename = Path(relative).name
                folded_parts = tuple(part.casefold() for part in parts)
                folded_relative = relative.casefold()
                candidate = snapshots.safe_join_no_symlinks(root, relative)
                if (
                    path_allowed(folded_relative, [prefix.casefold() for prefix in protected_prefixes])
                    or any(
                        part in {
                            ".git",
                            ".codex",
                            ".agent-graphs",
                            "migrate",
                            "migration",
                            "migrations",
                            "secrets",
                        }
                        for part in folded_parts
                    )
                    or any(
                        left == ".github" and right == "workflows"
                        for left, right in zip(folded_parts, folded_parts[1:])
                    )
                    or basename.casefold() in protected_names
                    or basename.casefold().startswith(".env.")
                ):
                    raise GraphError(f"Protected path требует user decision и новый reviewed plan: {relative}")
                if candidate.exists() and (candidate.is_symlink() or not candidate.is_file()):
                    raise GraphError(f"Technical scope amendment допускает только exact file paths: {relative}")
                if not candidate.exists() and (not candidate.parent.is_dir() or "." not in basename):
                    raise GraphError(f"Новый technical scope path должен быть bounded file внутри существующего parent: {relative}")
            evidence = normalize_repo_paths(
                root,
                draft.get("evidence_paths"),
                "evidence_paths",
                allow_empty=False,
                require_files=True,
            )
            reason = meaningful(draft.get("reason"), "scope amendment reason", 16)
            plan_path = snapshots.safe_join_no_symlinks(root, state["plan_path"])
            text_value = plan_path.read_text(encoding="utf-8")
            before_digest, before_scope = validate_plan(
                plan_path, graph_version=state.get("graph_version")
            )
            validate_scope_authority(state, run_dir, before_digest, before_scope)
            review_receipt = meaningful(
                draft.get("plan_review_receipt"), "scope amendment plan_review_receipt", 6
            )
            review_bound = False
            review_source: str | None = None
            if state["mode"] == "implement":
                prior_review = state.get("task_state_snapshot", {}).get("checkpoints", {}).get("plan-review")
                review_bound = (
                    isinstance(prior_review, dict)
                    and reviewed_digest_is_effective(state, run_dir, prior_review.get("plan_digest"), before_digest)
                    and prior_review.get("verdict") == "pass"
                    and review_receipt == "task-state:plan-review"
                )
                if review_bound:
                    review_source = "task-state"
            elif (
                state["mode"] == "full"
                and state.get("implementation_strategy", "root-only") == "root-only"
                and not state.get("slices")
            ):
                review_bound = (
                    review_receipt == "root:self-review"
                    if state["profile"] in {"light", "standard"}
                    else review_receipt.startswith("/")
                )
                if review_bound:
                    review_source = "root-only-full"
            if not review_bound:
                for item in state.get("slices", {}).values():
                    packet_path = Path(str(item.get("packet_path", "")))
                    if not packet_path.is_file() or sha256_file(packet_path) != item.get("packet_sha256"):
                        continue
                    packet = load_json(packet_path)
                    packet_review = packet.get("plan_review", {})
                    if (
                        packet.get("plan_digest") == before_digest
                        and packet_review.get("receipt") == review_receipt
                    ):
                        review_bound = True
                        review_source = "slice-packet"
                        break
            if not review_bound:
                raise GraphError(
                    "Technical scope amendment требует exact reviewed base receipt; иначе нужен новый plan review."
                )
            redundant = [path for path in added if path_allowed(path, before_scope)]
            if redundant:
                raise GraphError("added_paths уже входят в plan scope: " + ", ".join(redundant))
            broad = [path for path in added if any(path_allowed(existing, [path]) for existing in before_scope)]
            if broad:
                raise GraphError("Technical scope amendment не может расширять reviewed file до parent tree: " + ", ".join(broad))
            match = re.search(r"(<!--\s*task-delivery:scope\s*\n)(.*?)(\n\s*-->)", text_value, flags=re.DOTALL)
            if not match:
                raise GraphError("PLAN.md не содержит машинный scope block.")
            after_scope = sorted(set(before_scope).union(added))
            replacement = match.group(1) + "\n".join(after_scope) + match.group(3)
            updated = text_value[: match.start()] + replacement + text_value[match.end() :]
            descriptor, temporary = tempfile.mkstemp(prefix=".scope-amend.", dir=plan_path.parent)
            temporary_path = Path(temporary)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    handle.write(updated)
                after_digest, verified_scope = validate_plan(
                    temporary_path, graph_version=state.get("graph_version")
                )
            finally:
                temporary_path.unlink(missing_ok=True)
            if verified_scope != after_scope or after_digest == before_digest:
                raise GraphError("Scope amendment не создал ожидаемый plan identity.")
            artifact = {
                "schema_version": 1,
                "authority": "root-technical",
                "review_effect": "preserved",
                "before_digest": before_digest,
                "after_digest": after_digest,
                "before_scope": before_scope,
                "after_scope": after_scope,
                "plan_review_receipt": review_receipt,
                "review_source": review_source,
                "added_paths": added,
                "reason": reason,
                "evidence": [
                    {
                        "path": relative,
                        "sha256": sha256_file(snapshots.safe_join_no_symlinks(root, relative)),
                    }
                    for relative in evidence
                ],
                "impacts": impacts,
                "recorded_at": now(),
            }
            target = run_dir / SCOPE_AMENDMENTS_DIR / f"{len(records) + 1:02d}.json"
            has_accepted = any(item.get("status") == "accepted" for item in state.get("slices", {}).values())
            checkpoint_file = run_dir / CONTEXT_CHECKPOINT_NAME
            old_checkpoint_text: str | None = None
            previous_objective: str | None = None
            if has_accepted:
                previous, _ = load_context_checkpoint(state, run_dir)
                previous_objective = previous["next_objective"]
                old_checkpoint_text = checkpoint_file.read_text(encoding="utf-8")
            appended = False
            try:
                atomic_text(plan_path, updated)
                actual_digest, actual_scope = validate_plan(
                    plan_path, graph_version=state.get("graph_version")
                )
                if actual_digest != after_digest or actual_scope != after_scope:
                    raise GraphError("Scope amendment plan write не совпал с validated draft.")
                atomic_json(target, artifact)
                records.append(
                    {
                        "path": str(target),
                        "sha256": sha256_file(target),
                        "before_digest": before_digest,
                        "after_digest": after_digest,
                    }
                )
                appended = True
                validate_amendment_chain(state, run_dir, current_digest=after_digest)
                if has_accepted:
                    checkpoint_path, checkpoint_sha = write_context_checkpoint(
                        state, run_dir, next_objective=str(previous_objective)
                    )
                else:
                    checkpoint_path = None
                    checkpoint_sha = None
                save_run(run_dir, state)
            except Exception:
                if appended:
                    records.pop()
                atomic_text(plan_path, text_value)
                target.unlink(missing_ok=True)
                if old_checkpoint_text is not None:
                    atomic_text(checkpoint_file, old_checkpoint_text)
                raise
    artifacts = [str(target), str(plan_path)]
    if checkpoint_path is not None:
        artifacts.append(str(checkpoint_path))
    return result(
        "amended",
        "Safe technical scope amendment recorded without a user approval prompt.",
        artifacts=artifacts,
        data={
            "before_digest": before_digest,
            "after_digest": after_digest,
            "added_paths": added,
            "checkpoint_sha256": checkpoint_sha,
        },
    )


def validate_mcp_capabilities(capabilities: list[str]) -> None:
    policy = graph_contract()["mcp_policy"]
    prefix = policy["receipt_prefix"]
    fallback_prefix = policy["fallback_prefix"]
    not_applicable_prefix = policy["not_applicable_prefix"]
    receipts = [item for item in capabilities if item.startswith(prefix)]
    if not receipts:
        raise GraphError(
            "capabilities требует MCP receipt: mcp:<server>, mcp:fallback:<reason> "
            "либо mcp:not-applicable:<reason>."
        )
    used: list[str] = []
    fallbacks: list[str] = []
    not_applicable: list[str] = []
    for receipt in receipts:
        if receipt.startswith(not_applicable_prefix):
            reason = receipt[len(not_applicable_prefix) :]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{7,}", reason):
                raise GraphError("MCP not-applicable требует содержательный machine-readable reason.")
            not_applicable.append(receipt)
            continue
        if receipt.startswith(fallback_prefix):
            reason = receipt[len(fallback_prefix) :]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{7,}", reason):
                raise GraphError("MCP fallback требует содержательный machine-readable reason.")
            fallbacks.append(receipt)
            continue
        server = receipt[len(prefix) :]
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", server)
            or server in {"fallback", "discovery", "none", "not-needed"}
        ):
            raise GraphError(f"Некорректный MCP server receipt: {receipt}")
        used.append(receipt)
    if used and fallbacks:
        raise GraphError("MCP fallback нельзя записывать вместе с успешным MCP server receipt.")
    if not_applicable and (used or fallbacks):
        raise GraphError("MCP not-applicable нельзя смешивать с MCP use или fallback.")
    if len(not_applicable) > 1:
        raise GraphError("Локальная задача требует только одну MCP not-applicable квитанцию.")


def validate_agents(
    value: Any,
    *,
    slice_contract: bool,
    worker_limit: int | None,
    efficiency_contract: bool,
    max_agents: int | None,
    bounded_review_role: bool = False,
) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise GraphError("agents должен быть списком.")
    if max_agents is not None and len(value) > max_agents:
        raise GraphError("Превышен общий лимит агентов Task Delivery.")
    normalized: list[dict[str, Any]] = []
    receipts: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            raise GraphError("Каждый agent receipt должен быть объектом.")
        role = item.get("role")
        phase = item.get("phase")
        receipt = item.get("receipt")
        outcome = item.get("outcome")
        allowed_role = role in ALLOWED_ROLES or (bounded_review_role and role == "block_reviewer")
        if not allowed_role or phase not in {"research", "plan-review", "implementation", "result-review"}:
            raise GraphError("Agent receipt содержит неизвестную роль или фазу.")
        if role == "block_reviewer" and phase != "result-review":
            raise GraphError("block_reviewer требует phase=result-review.")
        if not isinstance(receipt, str) or len(receipt.strip()) < 6 or receipt in receipts:
            raise GraphError("Agent receipt должен быть уникальным и содержательным.")
        if role == "task_worker" and slice_contract:
            if phase != "implementation" or outcome not in WORKER_STATUSES:
                raise GraphError("task_worker требует phase=implementation и точный worker status.")
            worker_fields = {
                "slice_id": slice_id(item.get("slice_id")),
                "packet_sha256": hex_digest(item.get("packet_sha256"), "agent.packet_sha256"),
                "receipt_sha256": hex_digest(item.get("receipt_sha256"), "agent.receipt_sha256"),
            }
        else:
            if outcome not in {"used", "pass", "completed"}:
                raise GraphError("Agent outcome должен быть used, pass или completed.")
            worker_fields = {}
        receipts.add(receipt)
        normalized.append(
            {"role": role, "phase": phase, "receipt": receipt, "outcome": outcome, **worker_fields}
        )
    workers = sum(item["role"] == "task_worker" for item in normalized)
    explorers = sum(item["role"] == "task_explorer" for item in normalized)
    if (worker_limit is not None and workers > worker_limit) or (max_agents is not None and explorers > 2):
        raise GraphError(
            "Task Delivery превысил bounded worker/explorer budget этого run."
        )
    if efficiency_contract:
        for role in (
            "task_plan_reviewer",
            "task_result_reviewer",
            "task_risk_reviewer",
        ):
            if sum(item["role"] == role for item in normalized) > 1:
                raise GraphError(
                    f"Efficiency contract допускает не более одного {role} без отдельного deep-review режима."
                )
    return normalized


def validate_documentation_impact(value: Any, *, current_contract: bool) -> dict[str, str]:
    if not current_contract:
        summary = meaningful(value, "documentation_impact", 8)
        return {"class": "semantic", "summary": summary}
    if not isinstance(value, dict):
        raise GraphError(
            "documentation_impact требует object с class none|factual|semantic и summary."
        )
    impact_class = value.get("class")
    if impact_class not in {"none", "factual", "semantic"}:
        raise GraphError("documentation_impact.class должен быть none, factual или semantic.")
    summary = meaningful(value.get("summary"), "documentation_impact.summary", 8)
    return {"class": impact_class, "summary": summary}


def _check_research_url(url: Any) -> None:
    if not isinstance(url, str) or re.search(r"[\s\x00-\x1f\x7f\\\\]", url):
        raise GraphError("research receipt requires an HTTP(S) URL without whitespace.")
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        port = parsed.port
        labels = host.rstrip(".").encode("idna").decode("ascii").lower().split(".")
    except (ValueError, UnicodeError) as exc:
        raise GraphError("Invalid research receipt URL.") from exc
    if (parsed.scheme not in {"http", "https"} or parsed.username is not None
            or port == 0 or parsed.netloc.endswith(":") or len(labels) < 2 or labels[-1] == "invalid"
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)):
        raise GraphError("research receipt requires a source URL without embedded credentials.")


def _check_completed_research(root: Path, receipt: dict[str, Any], report: Path) -> None:
    run_id = receipt.get("run_id")
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{16}", run_id):
        raise GraphError("Invalid Research run_id in research receipt.")
    state_file = snapshots.safe_join_no_symlinks(root, f".agent-graphs/research-runs/{run_id}/state.json")
    if not state_file.is_file():
        raise GraphError("Missing Research state for research receipt.")
    state = load_json(state_file)
    if (state.get("graph_id") != "research" or state.get("schema_version") != 2
            or state.get("run_id") != run_id or state.get("workspace") != str(root)
            or state.get("output") != str(report) or state.get("status") != "completed"
            or state.get("current") != "complete"):
        raise GraphError("Research run is incomplete or does not match the research receipt.")
    nodes = state.get("nodes")
    terminal = nodes.get("complete") if isinstance(nodes, dict) else None
    records = terminal.get("receipts") if isinstance(terminal, dict) else None
    last = records[-1] if isinstance(records, list) and records else None
    if (not isinstance(last, dict) or terminal.get("status") != "succeeded"
            or last.get("outcome") != "succeeded" or last.get("artifact") != str(report)
            or last.get("source_artifact") != str(report) or last.get("artifact_sha256") != receipt["sha256"]):
        raise GraphError("Research completion does not match the research receipt.")


def _check_research_receipt(receipt: Any, root: Path | None, *, admission: bool) -> None:
    if not isinstance(receipt, dict):
        raise GraphError("External research requires a structured receipt.")
    finding = receipt.get("finding")
    if not isinstance(finding, str) or not any(c.isalpha() for c in finding):
        raise GraphError("research receipt requires a written finding.")
    kind = receipt.get("kind")
    if kind == "source" and set(receipt) == {"kind", "url", "finding"}:
        _check_research_url(receipt["url"])
        return
    fields = {"kind", "path", "sha256", "finding"}
    if kind == "research":
        fields.add("run_id")
    if kind not in ("research", "source") or set(receipt) != fields or root is None:
        raise GraphError("Provide a source URL, a project file or a completed Research receipt.")
    relative, digest = receipt["path"], receipt["sha256"]
    if (not isinstance(relative, str) or not relative.strip() or "\x00" in relative
            or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)):
        raise GraphError("research receipt requires a project path and SHA-256.")
    root = root.resolve()
    try:
        report = snapshots.safe_join_no_symlinks(root, relative)
        if kind == "research" and admission:
            _check_completed_research(root, receipt, report)
        if not report.is_file() or sha256_file(report) != digest:
            raise GraphError("File differs from the research receipt.")
    except (snapshots.SnapshotError, OSError, UnicodeError) as exc:
        raise GraphError("Unsafe or unreadable research receipt path.") from exc


def validate_research(value: Any, *, root: Path | None = None,
                      graph_version: str = RESEARCH_RECEIPT_VERSION, admission: bool = True) -> None:
    if not isinstance(value, dict):
        raise GraphError("research должен быть объектом.")
    strings(value.get("internal"), "research.internal", allow_empty=False)
    external = value.get("external")
    if not isinstance(external, dict) or external.get("status") not in ("not-needed", "used"):
        raise GraphError("research.external требует status not-needed|used.")
    if graph_version == RESEARCH_RECEIPT_VERSION:
        if external["status"] == "used":
            _check_research_receipt(external.get("receipt"), root, admission=admission)
        elif not isinstance(external.get("reason"), str) or len(external["reason"].strip()) < 8:
            raise GraphError("Отказ от внешнего research требует причину.")
        return
    if external["status"] == "used" and len(str(external.get("receipt", "")).strip()) < 6:
        raise GraphError("Использованный внешний research требует receipt.")
    if external["status"] == "not-needed" and len(str(external.get("reason", "")).strip()) < 8:
        raise GraphError("Отказ от внешнего research требует причину.")


def validate_tests(value: Any, mode: str, *, staged_contract: bool) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise GraphError("tests должен быть списком.")
    if mode == "plan":
        if staged_contract and value:
            raise GraphError("Plan mode не должен объявлять выполненные implementation tests.")
        return []
    if not value:
        raise GraphError("Реализация требует хотя бы одну фактически выполненную проверку.")
    return validate_test_records(
        value,
        "tests",
        require_pass=True,
        include_check_id=staged_contract,
    )


def review_receipts(agents: list[dict[str, Any]], role: str) -> list[str]:
    return [item["receipt"] for item in agents if item["role"] == role and item["outcome"] == "pass"]


def checkpoint_plan_reviewer(prior: dict[str, Any]) -> str | None:
    identity = prior.get("reviewer_receipt")
    if (
        prior.get("mode") == "independent"
        and prior.get("reviewer_role") == "task_plan_reviewer"
        and isinstance(identity, str) and len(identity.strip()) >= 6
        and identity != "root:self-review"
    ):
        return identity
    return None


def validate_separate_risk_review(artifact: dict[str, Any], agents: list[dict[str, Any]]) -> str | None:
    risk = artifact.get("risk_review")
    if not isinstance(risk, dict) or "separate_risk" not in risk:
        raise GraphError("Critical реализация требует risk_review с описанием coverage и separate_risk.")
    for field in ("coverage", "separate_risk"):
        value = risk.get(field)
        if field == "separate_risk" and value is None:
            continue
        if not isinstance(value, str) or len(value.strip()) < 12:
            raise GraphError(f"risk_review.{field} требует содержательное описание.")
    independent = [
        agent["receipt"] for agent in agents
        if agent["role"] == "task_risk_reviewer" and agent["phase"] == "result-review" and agent["outcome"] == "pass"
    ]
    if risk["separate_risk"] is None:
        if any(agent["role"] == "task_risk_reviewer" for agent in agents):
            raise GraphError("task_risk_reviewer требует определённый separate_risk.")
        return None
    if len(independent) != 1 or independent[0] == "root:self-review":
        raise GraphError("Отдельный риск требует положительный task_risk_reviewer receipt.")
    return independent[0]


def validate_slice_acceptance(
    state: dict[str, Any],
    run_dir: Path,
    implementation: dict[str, Any],
    agents: list[dict[str, Any]],
    changed: list[str],
    task_tests: list[dict[str, Any]],
) -> dict[str, Any]:
    strategy = implementation.get("strategy")
    if strategy not in IMPLEMENTATION_STRATEGIES:
        raise GraphError("implementation.strategy должен быть root-only|delegated-sequential|delegated-parallel.")
    declared_slices = objects(implementation.get("slices", []), "implementation.slices")
    records = state.get("slices", {})
    if not isinstance(records, dict):
        raise GraphError("Run slice registry повреждён.")
    workers = [item for item in agents if item["role"] == "task_worker"]
    if state["mode"] == "plan":
        if strategy != "root-only" or declared_slices or records or workers:
            raise GraphError("Режим plan не допускает implementation slices или task_worker.")
        return {"strategy": strategy, "accepted_slices": []}
    if strategy == "root-only":
        if declared_slices or records or workers:
            raise GraphError("root-only implementation не должен содержать slice artifacts или task_worker.")
        request = state.get("implementation_strategy_request", "auto")
        preferred = state.get("implementation_strategy_preferred", "root-only")
        if request == "delegated-sequential":
            raise GraphError("Явный запрос на реализацию слайсами запрещает root-only completion.")
        if request == "auto" and preferred == "delegated-sequential":
            meaningful(
                implementation.get("delegation_reason"),
                "implementation.delegation_reason для adaptive root-only",
                12,
            )
        return {"strategy": strategy, "accepted_slices": []}
    if state.get("implementation_strategy_request") == "root-only":
        raise GraphError("Run явно закреплён за root-only implementation.")
    if strategy == "delegated-parallel":
        raise GraphError("delegated-parallel остаётся fail-closed до проверяемой worktree isolation.")
    if state.get("implementation_strategy") != strategy:
        raise GraphError("task.json strategy не совпадает с зарегистрированной strategy run.")
    staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
    allowed_record_statuses = {"recorded", "accepted"} if staged_contract else {"recorded"}
    if any(item.get("status") not in allowed_record_statuses for item in records.values()):
        raise GraphError("Все зарегистрированные slices должны иметь immutable worker receipt.")
    if staged_contract and any(
        item.get("worker_status") in {"done", "done_with_concerns"}
        and item.get("status") != "accepted"
        for item in records.values()
    ):
        raise GraphError("Каждый successful staged slice требует immutable root acceptance до final work.")
    by_slice = {item["slice_id"]: item for item in workers}
    if len(by_slice) != len(workers):
        raise GraphError("Каждый task_worker должен ссылаться на уникальный slice_id.")
    if set(by_slice) != set(records):
        raise GraphError("Agent receipts должны покрывать все и только зарегистрированные slices.")
    for identifier, record in records.items():
        worker = by_slice[identifier]
        if (
            worker["receipt"] != record.get("worker_receipt")
            or worker["outcome"] != record.get("worker_status")
            or worker["packet_sha256"] != record.get("packet_sha256")
            or worker["receipt_sha256"] != record.get("receipt_sha256")
        ):
            raise GraphError(f"Agent receipt не совпадает с immutable slice record: {identifier}")
        packet_path = Path(record["packet_path"])
        receipt_path = Path(record["receipt_path"])
        if (
            not packet_path.is_file()
            or sha256_file(packet_path) != record["packet_sha256"]
            or not receipt_path.is_file()
            or sha256_file(receipt_path) != record["receipt_sha256"]
        ):
            raise GraphError(f"Slice artifacts изменились после record: {identifier}")
        packet = load_json(packet_path)
        packet_review = packet.get("plan_review", {})
        if packet_review.get("mode") == "independent" and packet_review.get("receipt") not in review_receipts(
            agents, "task_plan_reviewer"
        ):
            raise GraphError(f"Slice plan-review receipt отсутствует в task.json agents: {identifier}")
    if staged_contract:
        for identifier, record in records.items():
            if record.get("worker_status") not in {"needs_context", "blocked"}:
                continue
            resolved = False
            for successor_id, successor in records.items():
                if successor_id == identifier or successor.get("status") != "accepted":
                    continue
                successor_packet = load_json(Path(successor["packet_path"]))
                if successor_packet.get("supersedes") == identifier:
                    resolved = True
                    break
            if not resolved:
                raise GraphError(
                    f"Unsuccessful slice {identifier} должен быть разрешён accepted superseding slice."
                )
    accepted: list[dict[str, Any]] = []
    accepted_ids: set[str] = set()
    deferred_by_id: dict[str, dict[str, str]] = {}
    for item in declared_slices:
        identifier = slice_id(item.get("slice_id"))
        if identifier in accepted_ids or identifier not in records:
            raise GraphError("implementation.slices содержит неизвестный или повторный slice_id.")
        record = records[identifier]
        if record.get("worker_status") not in {"done", "done_with_concerns"}:
            raise GraphError("Root может принять только done или done_with_concerns slice.")
        if item.get("packet_sha256") != record["packet_sha256"] or item.get("receipt_sha256") != record["receipt_sha256"]:
            raise GraphError("Root acceptance связан с другим packet или worker receipt.")
        if staged_contract:
            if record.get("status") != "accepted":
                raise GraphError("Staged Task Delivery требует отдельный slice-accept до итогового task.json.")
            if item.get("acceptance_sha256") != record.get("acceptance_sha256"):
                raise GraphError("task.json связан с другим root acceptance receipt.")
            acceptance_path = Path(str(record.get("acceptance_path", "")))
            expected_path = slice_directory(run_dir, identifier) / SLICE_ACCEPTANCE_NAME
            if acceptance_path.resolve(strict=False) != expected_path.resolve(strict=False):
                raise GraphError("Root acceptance имеет неожиданный путь.")
            if not acceptance_path.is_file() or sha256_file(acceptance_path) != record.get("acceptance_sha256"):
                raise GraphError("Root acceptance изменился после slice-accept.")
            acceptance = load_json(acceptance_path)
        else:
            acceptance = item.get("root_acceptance")
        if not isinstance(acceptance, dict):
            raise GraphError("Каждый принятый slice требует root_acceptance.")
        verdict = acceptance.get("verdict")
        expected_verdict = "accepted_with_concerns" if record["worker_status"] == "done_with_concerns" else "accepted"
        if verdict != expected_verdict:
            raise GraphError(f"Root acceptance verdict не соответствует worker status: {identifier}")
        verified_paths = normalize_repo_paths(
            Path(state["root"]), acceptance.get("verified_changed_paths"), "verified_changed_paths", allow_empty=False
        )
        if sorted(verified_paths) != sorted(record.get("changed_paths", [])):
            raise GraphError("Root acceptance должен проверить точные worker changed_paths.")
        if any(path not in changed for path in verified_paths):
            raise GraphError("Принятый slice ссылается на путь вне итоговой реализации.")
        root_tests = validate_test_records(
            acceptance.get("tests"),
            "root acceptance tests",
            require_pass=True,
            include_check_id=staged_contract,
        )
        if not root_tests:
            raise GraphError("Root acceptance требует хотя бы одну независимо проверенную команду.")
        if staged_contract:
            packet = load_json(Path(record["packet_path"]))
            assigned_ids = {check["check_id"] for check in packet["slice_checks"]}
            if not assigned_ids.intersection(check["check_id"] for check in root_tests):
                raise GraphError("Root acceptance должен повторить хотя бы один exact slice check.")
            for check in packet["deferred_final_checks"]:
                existing = deferred_by_id.get(check["check_id"])
                if existing is not None and existing != check:
                    raise GraphError("Deferred final check identity conflict.")
                deferred_by_id[check["check_id"]] = check
        resolution = strings(acceptance.get("concerns_resolution", []), "concerns_resolution")
        if record["worker_status"] == "done_with_concerns" and not resolution:
            raise GraphError("Принятие concerns требует явное concerns_resolution.")
        accepted_ids.add(identifier)
        accepted.append(
            {
                "slice_id": identifier,
                "packet_sha256": record["packet_sha256"],
                "receipt_sha256": record["receipt_sha256"],
                **({"acceptance_sha256": record["acceptance_sha256"]} if staged_contract else {}),
                "root_acceptance": {
                    "verdict": verdict,
                    "verified_changed_paths": verified_paths,
                    "tests": root_tests,
                    "concerns_resolution": resolution,
                },
            }
        )
    expected_accepted = {
        identifier
        for identifier, record in records.items()
        if record.get("status") == ("accepted" if staged_contract else "recorded")
        and record.get("worker_status") in {"done", "done_with_concerns"}
    }
    if accepted_ids != expected_accepted:
        raise GraphError("implementation.slices должен покрывать все и только root-accepted slices.")
    if not accepted_ids:
        raise GraphError("Delegated implementation требует хотя бы один root-accepted slice.")
    if staged_contract:
        accepted_path_union = {
            path
            for item in accepted
            for path in item["root_acceptance"]["verified_changed_paths"]
        }
        integration_paths = []
        if uses_code_first_contract(state):
            integration_paths = normalize_repo_paths(
                Path(state["root"]),
                implementation.get("integration_paths", []),
                "implementation.integration_paths",
            )
            if accepted_path_union.intersection(integration_paths):
                raise GraphError("Root integration paths must not duplicate accepted slice paths.")
        elif implementation.get("integration_paths") not in (None, []):
            raise GraphError("Legacy delegated runs do not support root integration paths.")
        expected_paths = accepted_path_union.union(integration_paths)
        if set(changed) != expected_paths:
            raise GraphError("Delegated delta requires accepted slice provenance or declared root integration paths.")
        passed_ids = {item["check_id"] for item in task_tests}
        missing = set(deferred_by_id).difference(passed_ids)
        if missing:
            raise GraphError("Итоговые tests не выполнили все deferred_final_checks accepted slices.")
        checkpoint, checkpoint_sha = load_context_checkpoint(state, run_dir)
        checkpoint_ids = {item["slice_id"] for item in checkpoint["accepted_slices"]}
        if checkpoint_ids != accepted_ids:
            raise GraphError("Latest context checkpoint не покрывает точный набор accepted slices.")
    else:
        checkpoint_sha = None
    return {
        "strategy": strategy,
        "accepted_slices": accepted,
        "context_checkpoint_sha256": checkpoint_sha,
        "deferred_final_check_ids": sorted(deferred_by_id),
        "integration_paths": integration_paths if staged_contract else [],
    }


def validate_work(state: dict[str, Any], artifact: dict[str, Any], outcome: str, run_dir: Path) -> dict[str, Any]:
    root = Path(state["root"])
    mode = state["mode"]
    profile = state["profile"]
    if artifact.get("schema_version") != 3 or artifact.get("task_id") != state["task_id"]:
        raise GraphError("task.json требует schema_version 3 и точный task_id.")
    if artifact.get("mode") != mode or artifact.get("profile") != profile:
        raise GraphError("task.json не совпадает с режимом или профилем run.")
    summary = str(artifact.get("summary", "")).strip()
    if len(summary) < 12:
        raise GraphError("task.json требует содержательный summary.")
    confidence = artifact.get("confidence")
    if confidence not in {"high", "medium", "low"}:
        raise GraphError("confidence должен быть high, medium или low.")
    capabilities = strings(artifact.get("capabilities"), "capabilities", allow_empty=False)
    current_contract = uses_code_first_contract(state)
    new_review_contract = state.get("graph_version") in REVIEW_CONTRACT_VERSIONS
    whole_review = requires_whole_review(state)
    staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
    slice_contract = state.get("graph_version") in SLICE_CONTRACT_VERSIONS
    worker_limit = (
        None if adaptive_delegation(state)
        else slice_estimate(state) + int(graph_contract()["limits"]["max_verification_repair_slices"])
    )
    agents = validate_agents(
        artifact.get("agents"),
        slice_contract=slice_contract,
        worker_limit=worker_limit,
        efficiency_contract=current_contract,
        max_agents=None if adaptive_delegation(state) else (8 if current_contract else 5),
        bounded_review_role=new_review_contract and not whole_review,
    )
    validate_research(artifact.get("research"), root=root, graph_version=state["graph_version"])
    if state.get("graph_version") in {"3.3.0", "3.8.0", "3.9.0", "3.9.1", "3.9.2", *REVIEW_CONTRACT_VERSIONS}:
        validate_mcp_capabilities(capabilities)
    plan_path = snapshots.safe_join_no_symlinks(root, state["plan_path"])
    digest, scope = validate_plan(
        plan_path, graph_version=state.get("graph_version")
    )
    validate_scope_authority(state, run_dir, digest, scope)
    validate_restart_constraints(state, artifact, scope)
    plan = artifact.get("plan")
    if not isinstance(plan, dict) or plan.get("path") != state["plan_path"] or plan.get("digest") != digest:
        raise GraphError("task.json должен быть связан с точным путём и digest плана.")
    plan_review = plan.get("review")
    if not isinstance(plan_review, dict) or plan_review.get("verdict") != "pass":
        raise GraphError("План должен иметь review.verdict=pass.")
    engineering_standard = validate_engineering_standard(state, artifact, plan_path)
    review_mode = plan_review.get("mode")
    if review_mode not in {"self", "independent", "reused"}:
        raise GraphError("Plan review mode должен быть self, independent или reused.")
    plan_reviewers = [
        agent["receipt"] for agent in agents
        if agent["role"] == "task_plan_reviewer" and agent["phase"] == "plan-review"
        and agent["outcome"] == "pass" and agent["receipt"] != "root:self-review"
    ]
    independent_plan = bool(plan_reviewers if new_review_contract else review_receipts(agents, "task_plan_reviewer"))
    task_snapshot = state.get("task_state_snapshot") if isinstance(state.get("task_state_snapshot"), dict) else {}
    prior = task_snapshot.get("checkpoints", {}).get("plan-review")
    prior = prior if isinstance(prior, dict) else {}
    prior_reusable = (
        review_mode == "reused"
        and reviewed_digest_is_effective(state, run_dir, prior.get("plan_digest"), digest)
        and prior.get("verdict") == "pass"
        and prior.get("mode") in {"self", "independent"}
    )
    if review_mode == "reused" and not prior_reusable:
        raise GraphError("Reuse plan review требует свежую точную квитанцию прошлого plan run.")
    if (
        not current_contract
        and profile in {"complex", "critical"}
        and mode != "plan"
        and not (independent_plan or prior_reusable)
    ):
        raise GraphError("Complex/critical реализация требует отдельный plan review или свежую reuse-квитанцию.")
    if (
        not current_contract
        and profile in {"complex", "critical"}
        and mode != "plan"
        and prior_reusable
        and prior.get("mode") != "independent"
    ):
        raise GraphError("Complex/critical нельзя переиспользовать self-review лёгкого плана.")
    if review_mode == "independent" and not independent_plan:
        raise GraphError("Independent plan review требует task_plan_reviewer receipt.")
    plan_reviewer = (
        plan_reviewers[0] if independent_plan and plan_reviewers and review_mode == "independent"
        else checkpoint_plan_reviewer(prior) if prior_reusable else None
    )
    if whole_review and mode != "plan" and not plan_reviewer:
        raise GraphError("Complex/critical реализация требует independent plan review от task_plan_reviewer.")
    if staged_contract and state.get("scope_amendments"):
        amendment_review_receipts: list[str] = []
        for item in state["scope_amendments"]:
            amendment_path = Path(str(item.get("path", "")))
            if not amendment_path.is_file() or sha256_file(amendment_path) != item.get("sha256"):
                raise GraphError("Scope amendment receipt изменился перед final work validation.")
            amendment_artifact = load_json(amendment_path)
            if amendment_artifact.get("review_source") == "root-only-full":
                amendment_review_receipts.append(
                    meaningful(
                        amendment_artifact.get("plan_review_receipt"),
                        "scope amendment review receipt",
                        6,
                    )
                )
        if review_mode == "independent":
            available = set(review_receipts(agents, "task_plan_reviewer"))
            if any(receipt not in available for receipt in amendment_review_receipts):
                raise GraphError("Root-only scope amendment не связан с exact independent plan reviewer receipt.")
        elif any(receipt != "root:self-review" for receipt in amendment_review_receipts):
            raise GraphError("Self-reviewed root-only scope amendment требует root:self-review receipt.")
    decision = artifact.get("decision")
    if outcome == "decision":
        if not isinstance(decision, dict) or len(str(decision.get("question", "")).strip()) < 12:
            raise GraphError("Outcome decision требует содержательный decision.question.")
    elif decision is not None:
        raise GraphError("Обычный результат не должен содержать незакрытое решение.")
    baseline = snapshots.load_manifest(snapshots.safe_join_no_symlinks(root, state["baseline_manifest"]))
    if snapshots.manifest_digest(baseline) != state["baseline_repo_digest"]:
        raise GraphError("Baseline manifest повреждён.")
    current = manifest(root, state["plan_path"])
    changed = snapshots.changed_paths(baseline, current)
    implementation = artifact.get("implementation")
    if not isinstance(implementation, dict):
        raise GraphError("implementation должен быть объектом.")
    if mode == "plan":
        if implementation.get("status") != "not-run" or changed:
            raise GraphError("Plan mode не должен менять производственный код.")
    else:
        if implementation.get("status") != "complete" or not changed:
            raise GraphError("Implement/full требует завершённую фактическую дельту.")
        declared = strings(implementation.get("changed_paths"), "implementation.changed_paths", allow_empty=False)
        if sorted(set(declared)) != changed:
            raise GraphError("implementation.changed_paths не совпадает с фактической дельтой.")
        outside = snapshots.outside_scope(changed, scope)
        if outside:
            raise GraphError("Изменения вышли за область плана: " + ", ".join(outside[:20]))
    task_tests = validate_tests(artifact.get("tests"), mode, staged_contract=staged_contract)
    delegation = (
        validate_slice_acceptance(state, run_dir, implementation, agents, changed, task_tests)
        if slice_contract
        else {"strategy": implementation.get("strategy", "root-only"), "accepted_slices": []}
    )
    documentation_impact = validate_documentation_impact(
        artifact.get("documentation_impact"), current_contract=current_contract
    )
    if len(str(artifact.get("rollback", "")).strip()) < 8:
        raise GraphError("rollback должен быть содержательным.")
    strings(artifact.get("residual_risks"), "residual_risks")
    risk_reviewer = None
    if profile == "critical" and mode != "plan":
        if new_review_contract:
            risk_reviewer = validate_separate_risk_review(artifact, agents)
        elif not review_receipts(agents, "task_risk_reviewer"):
            raise GraphError("Critical реализация требует отдельный task_risk_reviewer receipt.")
    if outcome not in {"succeeded", "verify", "decision"}:
        raise GraphError("Work outcome должен быть succeeded, verify или decision.")
    pending_verify = bool(state.get("verification_required")) or bool(state.get("verification_repairs"))
    required_verify = pending_verify or whole_review or profile_requires_verify(mode, profile, confidence) or outcome == "verify"
    if outcome == "succeeded" and pending_verify:
        raise GraphError("После verifier reject исправление обязано снова пройти независимый verify.")
    if outcome == "succeeded" and required_verify:
        raise GraphError("Этот профиль требует независимый verify.")
    scope_snapshot = snapshots.scope_manifest(root, scope)
    legacy_state = dict(state["task_state_snapshot"])
    legacy_state["baseline_manifest"] = state["baseline_manifest"]
    legacy_state["baseline_repo_digest"] = state["baseline_repo_digest"]
    legacy_state["artifacts"] = {"plan": state["plan_path"]}
    legacy_state["checkpoints"] = {"plan-review": {"review_scope_manifest": scope_snapshot}}
    legacy._MANIFEST_CACHE.clear()
    implementation_digest = legacy.implementation_repo_state(root, legacy_state)[1]
    return {
        "plan_digest": digest,
        **({"plan_reviewer": plan_reviewer, "risk_reviewer": risk_reviewer} if new_review_contract else {}),
        "scope": scope,
        "scope_manifest": scope_snapshot,
        "changed_paths": changed,
        "implementation_digest": implementation_digest,
        "agents": agents,
        "implementation_strategy": delegation["strategy"],
        "accepted_slices": delegation["accepted_slices"],
        "context_checkpoint_sha256": delegation.get("context_checkpoint_sha256"),
        "deferred_final_check_ids": delegation.get("deferred_final_check_ids", []),
        "scope_amendments": [item["sha256"] for item in state.get("scope_amendments", [])],
        "confidence": confidence,
        "verification_required": required_verify,
        "summary": summary,
        "engineering_standard": engineering_standard,
        "documentation_impact": documentation_impact,
    }


def validate_verification(state: dict[str, Any], artifact: dict[str, Any], outcome: str) -> None:
    if outcome not in {"succeeded", "failed"}:
        raise GraphError("Verify outcome должен быть succeeded или failed.")
    validate_restart_constraints(state, artifact)
    if artifact.get("schema_version") != 3 or artifact.get("task_id") != state["task_id"]:
        raise GraphError("verification.json требует schema_version 3 и точный task_id.")
    if artifact.get("mode") != state["mode"]:
        raise GraphError("Verifier проверил другой режим.")
    work = state["nodes"]["work"]["receipts"][-1]
    if artifact.get("work_sha256") != work["sha256"]:
        raise GraphError("Verifier проверил не текущий task.json.")
    if artifact.get("plan_digest") != work["plan_digest"]:
        raise GraphError("Verifier проверил не текущий план.")
    if artifact.get("implementation_digest") != work["implementation_digest"]:
        raise GraphError("Verifier проверил не текущий снимок реализации.")
    verdict = artifact.get("verdict")
    if verdict not in {"pass", "reject"}:
        raise GraphError("Verifier verdict должен быть pass или reject.")
    strings(artifact.get("checked_claims"), "checked_claims", allow_empty=False)
    strings(artifact.get("residual_risks"), "residual_risks")
    repairs = strings(artifact.get("repair_list"), "repair_list")
    expected_role = "task_plan_reviewer" if state["mode"] == "plan" else "task_result_reviewer"
    roles = {expected_role}
    new_review_contract = state.get("graph_version") in REVIEW_CONTRACT_VERSIONS
    if requires_whole_review(state) and state["mode"] != "plan":
        roles.add("deep_reviewer")
    if new_review_contract and state.get("profile") in {"light", "standard"}:
        prior = state["nodes"].get("verify", {}).get("receipts", [])
        if not prior or prior[-1].get("reviewer_role") != expected_role:
            roles.add("block_reviewer")
    identity = artifact.get("reviewer_receipt")
    if artifact.get("reviewer_role") not in roles:
        raise GraphError(f"Verifier требует роль {' или '.join(sorted(roles))}.")
    if not isinstance(identity, str) or len(identity.strip()) < 6 or identity == "root:self-review":
        raise GraphError("Verifier требует независимый reviewer_receipt.")
    if new_review_contract and state["mode"] != "plan":
        if requires_whole_review(state) and not work.get("plan_reviewer"):
            raise GraphError("Result verification requires the exact independent plan reviewer.")
        if identity in {work.get("plan_reviewer"), work.get("risk_reviewer")}:
            raise GraphError("Result verifier должен отличаться от plan/risk reviewer.")
        if any(agent["role"] == "task_worker" and agent["receipt"] == identity for agent in work.get("agents", [])):
            raise GraphError("Result verifier не может быть автором реализации task_worker.")
    if outcome == "succeeded" and verdict != "pass":
        raise GraphError("Verify succeeded требует verdict=pass.")
    if outcome == "failed" and (verdict != "reject" or not repairs):
        raise GraphError("Verify failed требует verdict=reject и repair_list.")


def load_run_state(run_dir: Path) -> dict[str, Any]:
    state = load_json(run_dir / STATE_NAME)
    if state.get("schema_version") != 3 or state.get("graph_id") != "task-delivery":
        raise GraphError("Run не является Task Delivery v3.")
    graph = graph_contract()
    identity = (state.get("graph_version"), state.get("graph_sha256"))
    current_identity = (graph["graph_version"], sha256_file(GRAPH_PATH))
    if identity != current_identity and identity not in LEGACY_ACTIVE_GRAPH_IDENTITIES:
        raise GraphProvenanceError("Run связан с неподдерживаемой версией Task Delivery graph.")
    root = root_path(str(state.get("root", "")))
    legacy.reject_pending_restart(root)
    task_id = legacy.validate_task_id(str(state.get("task_id", "")))
    run_id = str(state.get("run_id", ""))
    if not re.fullmatch(r"[0-9a-f]{16}", run_id):
        raise GraphError("Run id повреждён.")
    expected = snapshots.safe_join_no_symlinks(root, RUNS_REL / run_id).resolve()
    if run_dir.resolve() != expected:
        raise GraphError("Run directory не совпадает с root/run_id из состояния.")
    if state.get("mode") not in MODES or state.get("profile") not in PROFILES:
        raise GraphError("Run содержит неизвестный mode/profile.")
    if state["graph_version"] in REVIEW_CONTRACT_VERSIONS:
        runs = state.get("task_state_snapshot", {}).get("runs", [])
        matching = next(((index, item) for index, item in enumerate(runs, 1) if item.get("run_id") == run_id), None)
        if matching is None:
            raise GraphError("Не найден исходный профиль review этого run.")
        run_number, entry = matching
        raw_id = (
            f"{task_id}:{state['mode']}:{state['profile']}:{entry['implementation_strategy_request']}:"
            f"{entry['slice_budget']}:{state['graph_version']}:{run_number}"
        )
        if hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16] != run_id:
            raise GraphError("Режим или профиль review изменился после init.")
    plan = relative_path(root, str(state.get("plan_path", "")))
    if plan != state.get("plan_path"):
        raise GraphError("Run содержит неканонический путь плана.")
    expected_baseline = f".codex/task-delivery/{task_id}/baseline-{run_id}.json"
    if state.get("baseline_manifest") != expected_baseline:
        raise GraphError("Run содержит неожиданный baseline manifest.")
    return state


def save_run(run_dir: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = now()
    atomic_json(run_dir / STATE_NAME, state)


def load_task_state(root: Path, task_id: str) -> tuple[Path, dict[str, Any]]:
    path = task_state_path(root, task_id)
    state = load_json(path)
    if state.get("schema_version") == 2:
        raise GraphError("Это активная v2-задача; продолжи её через legacy task_delivery.py.")
    if state.get("schema_version") != 3 or state.get("task_id") != task_id:
        raise GraphError("Task Delivery state повреждён или имеет неизвестную версию.")
    return path, state


def save_task(path: Path, state: dict[str, Any]) -> None:
    state["revision"] = int(state.get("revision", 0)) + 1
    state["updated_at"] = now()
    atomic_json(path, state)


def suspend(run_dir: Path, reason: str, next_objective: str) -> dict[str, Any]:
    reason = meaningful(reason, "suspend reason", 8)
    next_objective = meaningful(next_objective, "next objective", 8)
    with state_lock(run_dir):
        state = load_run_state(run_dir)
        if state["status"] == "suspended":
            return ready(run_dir)
        if state["status"] not in {"running", "blocked", "decision-required"}:
            raise GraphError("Suspend is available only for an unfinished run.")
        root = Path(state["root"])
        baseline = snapshots.load_manifest(
            snapshots.safe_join_no_symlinks(root, state["baseline_manifest"])
        )
        changed = snapshots.changed_paths(baseline, manifest(root, state["plan_path"]))
        plan_path = snapshots.safe_join_no_symlinks(root, state["plan_path"])
        digest, scope = validate_plan(plan_path, graph_version=state.get("graph_version"))
        validate_scope_authority(state, run_dir, digest, scope)
        accepted = sorted(
            identifier
            for identifier, item in state.get("slices", {}).items()
            if item.get("status") == "accepted"
        )
        checkpoint = {
            "schema_version": 1,
            "task_id": state["task_id"],
            "run_id": state["run_id"],
            "plan_path": state["plan_path"],
            "plan_digest": plan_digest(
                root / state["plan_path"], graph_version=state.get("graph_version")
            ),
            "plan_scope": scope,
            "resume_status": state["status"],
            "current": state["current"],
            "changed_paths": changed,
            "accepted_slices": accepted,
            "reason": reason,
            "next_objective": next_objective,
            "created_at": now(),
        }
        checkpoint_path = run_dir / TASK_CHECKPOINT_NAME
        atomic_json(checkpoint_path, checkpoint)
        checkpoint_sha = sha256_file(checkpoint_path)
        state["suspended_from_status"] = state["status"]
        state["status"] = "suspended"
        state["task_status"] = "suspended"
        state["context"]["task_checkpoint_path"] = str(checkpoint_path)
        state["context"]["task_checkpoint_sha256"] = checkpoint_sha
        save_run(run_dir, state)
        task_path, task = load_task_state(root, state["task_id"])
        task["phase"] = "suspended"
        task["current_run"] = None
        task["runs"][-1]["status"] = "suspended"
        task["runs"][-1]["checkpoint_sha256"] = checkpoint_sha
        save_task(task_path, task)
    return ready(run_dir)


def resume(run_dir: Path) -> dict[str, Any]:
    with state_lock(run_dir):
        state = load_run_state(run_dir)
        if state["status"] != "suspended":
            raise GraphError("Resume requires a suspended run.")
        context = state.get("context", {})
        checkpoint_path = Path(str(context.get("task_checkpoint_path", "")))
        if (
            not checkpoint_path.is_file()
            or sha256_file(checkpoint_path) != context.get("task_checkpoint_sha256")
        ):
            raise GraphError("Task checkpoint is missing or changed.")
        checkpoint = load_json(checkpoint_path)
        root = Path(state["root"])
        digest, scope = validate_plan(root / state["plan_path"], graph_version=state.get("graph_version"))
        validate_scope_authority(state, run_dir, digest, scope)
        if "plan_scope" in checkpoint and scope_roots(checkpoint["plan_scope"]) != scope_roots(scope):
            raise GraphError("Task checkpoint scope authority изменился после suspend.")
        if checkpoint.get("plan_digest") != plan_digest(
            root / state["plan_path"], graph_version=state.get("graph_version")
        ):
            raise GraphError("The plan changed after suspend; make a bounded plan decision.")
        restore = checkpoint.get("resume_status")
        if restore not in {"running", "blocked", "decision-required"}:
            raise GraphError("Task checkpoint has an unknown resume status.")
        state["status"] = restore
        state["task_status"] = "active"
        state.pop("suspended_from_status", None)
        save_run(run_dir, state)
        task_path, task = load_task_state(root, state["task_id"])
        task["phase"] = "running"
        task["current_run"] = state["run_id"]
        task["runs"][-1]["status"] = restore
        save_task(task_path, task)
    return ready(run_dir)


def validate_retirement_snapshots(run_dir: Path, retirement: dict[str, Any]) -> None:
    expected = {
        "run_state_snapshot": run_dir / "retirement/pre-run-state.json",
        "task_state_snapshot": run_dir / "retirement/pre-task-state.json",
    }
    for key, path in expected.items():
        receipt = retirement.get(key)
        if not isinstance(receipt, dict) or receipt.get("path") != str(path):
            raise GraphError("Retirement snapshot metadata повреждена.")
        if path.is_symlink() or not path.is_file():
            raise GraphError(f"Retirement snapshot отсутствует или небезопасен: {path}")
        if receipt.get("sha256") != sha256_file(path):
            raise GraphError(f"Retirement snapshot изменён после сохранения: {path}")


def retire(run_dir: Path, reason: str, acknowledge_incomplete: bool) -> dict[str, Any]:
    reason = meaningful(reason, "retirement reason", 8)
    if not acknowledge_incomplete:
        raise GraphError("Retire требует явный --acknowledge-incomplete: это не успешное завершение.")
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True, skip_project_reopen=True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            marker = legacy.obligation_marker(root, task_id)
            if marker.exists() or marker.is_symlink():
                raise GraphError(
                    "Retire запрещён: pending Project Start obligation требует recovery через complete."
                )
            task_path, task = load_task_state(root, task_id)
            matching = [item for item in task.get("runs", []) if item.get("run_id") == state["run_id"]]
            if len(matching) != 1:
                raise GraphError("Task index не содержит ровно одну запись этого run.")
            run_record = matching[0]
            if state["status"] == "completed":
                raise GraphError("Успешно завершённый run нельзя пометить retired.")
            if state["status"] == "retired":
                retirement = state.get("retirement")
                if not isinstance(retirement, dict):
                    raise GraphError("Retired run не содержит retirement metadata.")
                validate_retirement_snapshots(run_dir, retirement)
                current_run = task.get("current_run")
                if current_run not in {None, state["run_id"]}:
                    raise GraphError("Task index уже связан с другим current_run; repair запрещён.")
                repaired = False
                if run_record.get("status") != "retired" or current_run == state["run_id"]:
                    run_record["status"] = "retired"
                    run_record["retired_at"] = retirement["retired_at"]
                    run_record["retirement_reason"] = retirement["reason"]
                    task["phase"] = "retired"
                    task["current_run"] = None
                    task["completed_at"] = None
                    save_task(task_path, task)
                    repaired = True
                return result(
                    "retired",
                    "Run уже закрыт как незавершённый; raw evidence сохранён.",
                    artifacts=[str(run_dir), str(task_path)],
                    data={"run": str(run_dir), "idempotent": not repaired, "repaired_task_index": repaired},
                )
            if state["status"] not in {"running", "blocked", "decision-required", "suspended"}:
                raise GraphError(f"Run status {state['status']!r} нельзя закрыть через retire.")
            current_run = task.get("current_run")
            if current_run not in {state["run_id"], None}:
                raise GraphError("Task index связан с другим current_run; retire запрещён.")
            if current_run is None and task.get("phase") != "suspended":
                raise GraphError("Только suspended run может иметь пустой current_run перед retire.")

            retirement_dir = run_dir / "retirement"
            run_snapshot = retirement_dir / "pre-run-state.json"
            task_snapshot = retirement_dir / "pre-task-state.json"
            run_bytes = (run_dir / STATE_NAME).read_bytes()
            task_bytes = task_path.read_bytes()
            atomic_bytes(run_snapshot, run_bytes)
            atomic_bytes(task_snapshot, task_bytes)
            retired_at = now()
            retirement = {
                "schema_version": 1,
                "authority": "explicit-user",
                "reason": reason,
                "retired_at": retired_at,
                "previous_status": state["status"],
                "previous_task_status": state.get("task_status"),
                "run_state_snapshot": {
                    "path": str(run_snapshot),
                    "sha256": sha256_file(run_snapshot),
                },
                "task_state_snapshot": {
                    "path": str(task_snapshot),
                    "sha256": sha256_file(task_snapshot),
                },
            }
            state["retirement"] = retirement
            validate_retirement_snapshots(run_dir, retirement)
            state["status"] = "retired"
            state["task_status"] = "retired"
            save_run(run_dir, state)

            run_record["status"] = "retired"
            run_record["retired_at"] = retired_at
            run_record["retirement_reason"] = reason
            task["phase"] = "retired"
            task["current_run"] = None
            task["completed_at"] = None
            save_task(task_path, task)
    return result(
        "retired",
        "Run закрыт как незавершённый; raw evidence и pre-retirement snapshots сохранены.",
        artifacts=[str(run_dir), str(task_path), str(run_snapshot), str(task_snapshot)],
        data={"run": str(run_dir), "idempotent": False, "repaired_task_index": False},
    )


RESTART_MARKER_REL = Path(".agent-graphs/restart-task-delivery.json")


def load_restart_source(run_dir: Path) -> tuple[Path, dict[str, Any], Path, dict[str, Any]]:
    """Structural lifecycle loading, never old evidence execution/admission."""
    state = load_json(run_dir / STATE_NAME)
    if state.get("schema_version") != 3 or state.get("graph_id") != "task-delivery":
        raise GraphError("Restart requires structurally valid Task Delivery v3; resume v2 with task_delivery.py.")
    root = root_path(str(state.get("root", "")))
    run_id = state.get("run_id")
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{16}", run_id):
        raise GraphError("Restart run_id is malformed.")
    expected = snapshots.safe_join_no_symlinks(root, RUNS_REL / run_id)
    if run_dir != expected or not (expected / STATE_NAME).is_file():
        raise GraphError("Restart run path must exactly match its root/run_id without symlinks.")
    snapshots.safe_join_no_symlinks(root, (run_dir / STATE_NAME).relative_to(root))
    if state.get("mode") not in MODES or state.get("profile") not in PROFILES:
        raise GraphError("Restart mode/profile is unsupported.")
    if state.get("status") not in {"running", "blocked", "decision-required", "suspended"}:
        raise GraphError("Restart requires an unfinished run.")
    if not isinstance(state.get("graph_version"), str) or not state["graph_version"] or not isinstance(state.get("graph_sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", state["graph_sha256"]):
        raise GraphError("Restart graph identity is structurally malformed.")
    if state.get("current") not in {"work", "verify", "complete"}:
        raise GraphError("Restart current node is malformed.")
    task_id = legacy.validate_task_id(str(state.get("task_id", "")))
    task_path, task = load_task_state(root, task_id)
    if not isinstance(task.get("artifacts"), dict) or task["artifacts"].get("plan") != state.get("plan_path"):
        raise GraphError("Restart plan ownership disagrees with the task index.")
    if task.get("profile") != state["profile"] or task.get("phase") not in {"running", "blocked", "suspended", "implementing", "decision-required"}:
        raise GraphError("Restart task index profile/phase disagrees with its owner.")
    if task.get("current_run") != run_id and not (state["status"] == "suspended" and task.get("current_run") is None and task.get("phase") == "suspended"):
        raise GraphError("Restart requires exact current task ownership.")
    runs = task.get("runs")
    if not isinstance(runs, list) or len([item for item in runs if isinstance(item, dict) and item.get("run_id") == run_id]) != 1:
        raise GraphError("Restart task index does not contain exactly one source run.")
    meaningful(task.get("title"), "original title", 3)
    meaningful(task.get("outcome"), "original outcome", 8)
    if not isinstance(state.get("nodes"), dict) or set(state["nodes"]) != {"work", "verify", "complete"}:
        raise GraphError("Restart node structure is malformed.")
    for node in state["nodes"].values():
        if not isinstance(node, dict) or not isinstance(node.get("receipts"), list) or not isinstance(node.get("attempts"), int):
            raise GraphError("Restart node receipts/attempts are malformed.")
    decisions = state.get("decisions")
    if not isinstance(decisions, list) or any(not isinstance(d, dict) or not isinstance(d.get("answer"), str) or len(d["answer"].strip()) < 3 or not d.get("resolved_at") for d in decisions):
        raise GraphError("Restart cannot discard unresolved material decisions.")
    if state["status"] == "decision-required":
        raise GraphError("Restart cannot discard a pending material decision status.")
    if not isinstance(state.get("verification_required"), bool):
        raise GraphError("Restart verification requirement is malformed.")
    baseline_rel = f".codex/task-delivery/{task_id}/baseline-{run_id}.json"
    if state.get("baseline_manifest") != baseline_rel:
        raise GraphError("Restart baseline path is malformed.")
    baseline = snapshots.load_manifest(snapshots.safe_join_no_symlinks(root, baseline_rel))
    if snapshots.manifest_digest(baseline) != state.get("baseline_repo_digest"):
        raise GraphError("Restart baseline bytes are damaged.")
    if legacy.obligation_marker(root, task_id).exists() or task.get("phase") == "project_start_obligation_pending":
        raise GraphError("Restart is blocked by pending Project Start obligation.")
    return root, state, task_path, task


def restart_plan_copy(path: Path) -> tuple[str, list[str]]:
    """Retain original prose/selection; normalize only the candidate's region."""
    text_value = path.read_text(encoding="utf-8")
    # An unfinished draft may contain placeholders. It remains a draft.
    contract = plan_contract_text(path, graph_version="3.9.1")
    pattern = r"<!--\s*task-delivery:scope\s*\n.*?\n\s*-->"
    blocks = list(re.finditer(pattern, text_value, re.DOTALL))
    if len(blocks) != 1 or len(re.findall(r"<!--\s*task-delivery:scope\b", text_value)) != 1:
        raise GraphError("Restart requires one unambiguous scope selection in the original plan.")
    scope = snapshots.parse_scope(text_value)
    if blocks[0].group() not in contract:
        text_value = text_value[:blocks[0].start()] + text_value[blocks[0].end():]
        end = "<!-- task-delivery:plan:end -->"
        if end not in text_value:
            raise GraphError("Restart cannot normalize ambiguous plan region.")
        text_value = text_value.replace(end, blocks[0].group() + "\n" + end, 1)
    return text_value, scope


def validate_restart_scope(state: dict[str, Any], run_dir: Path, scope: list[str]) -> None:
    """Recover captured selection without adopting any old review as a PASS."""
    captured = []
    admission = state.get("scope_authority")
    if admission is not None:
        if not isinstance(admission, dict):
            raise GraphError("Restart scope authority is malformed.")
        captured.append(scope_roots(admission.get("scope")))
    prior = state.get("task_state_snapshot", {}).get("checkpoints", {}).get("plan-review")
    if prior:
        if not isinstance(prior, dict):
            raise GraphError("Restart prior scope is malformed.")
        selection = prior.get("scope")
        if selection is None:
            selection = prior.get("review_scope_manifest")
            if not isinstance(selection, dict) or not selection:
                raise GraphError("Restart cannot recover unambiguous original scope.")
            selection = list(selection)
        captured.append(scope_roots(selection))
    for receipt in state["nodes"]["work"]["receipts"]:
        captured.append(scope_roots(receipt.get("scope")))
    for record in state.get("slices", {}).values():
        path = snapshots.safe_join_no_symlinks(run_dir, Path(record["packet_path"]).relative_to(run_dir))
        if not path.is_file() or sha256_file(path) != record.get("packet_sha256"):
            raise GraphError("Restart slice selection evidence changed.")
        packet = load_json(path)
        selection = packet.get("plan_scope")
        if selection is None:
            raise GraphError("Restart cannot recover original scope from an ambiguous old slice.")
        captured.append(scope_roots(selection))
    if state["mode"] == "implement" and not captured:
        raise GraphError("Restart implement scope authority is missing.")
    amendments = validate_amendment_chain(state, run_dir)["receipts"] if state.get("scope_amendments") else []
    for selection in captured:
        for amendment in amendments:
            if selection == scope_roots(amendment["before_scope"]):
                selection = scope_roots(amendment["after_scope"])
        if selection != scope_roots(scope):
            raise GraphError("Restart cannot replace original captured scope with an unapproved selection.")


def restart_constraints(state: dict[str, Any], run_dir: Path, scope: list[str]) -> dict[str, Any]:
    validate_restart_scope(state, run_dir, scope)
    rejected = []
    decisions = list(state["decisions"])
    prior_constraints = None
    previous = state.get("restart_inheritance")
    if previous is not None:
        inherited_path = snapshots.safe_join_no_symlinks(Path(state["root"]), previous["path"])
        if not inherited_path.is_file() or sha256_file(inherited_path) != previous.get("sha256"):
            raise GraphError("Restart inherited constraints changed.")
        prior_constraints = load_json(inherited_path)
        decisions = prior_constraints["decisions"] + [item for item in decisions if item not in prior_constraints["decisions"]]
        rejected = list(prior_constraints["rejected_reviews"])
    for node_name, node in state["nodes"].items():
        for receipt in node["receipts"]:
            if not isinstance(receipt, dict):
                raise GraphError("Restart receipt structure is malformed.")
            path = Path(str(receipt.get("path", "")))
            try:
                relative = path.relative_to(run_dir)
            except ValueError as exc:
                raise GraphError("Restart evidence must be contained in its old run.") from exc
            path = snapshots.safe_join_no_symlinks(run_dir, relative)
            if not path.is_file() or sha256_file(path) != receipt.get("sha256"):
                raise GraphError("Restart cannot preserve changed/missing receipt bytes.")
            artifact = load_json(path)
            if artifact.get("verdict") == "reject" or receipt.get("outcome") == "failed":
                repairs = strings(artifact.get("repair_list"), "inherited repair_list", allow_empty=False)
                rejected.append({"source": str(path), "sha256": receipt["sha256"], "repair_list": repairs, "scope": scope, "node": node_name})
    return {"schema_version": 1, "source_run": str(run_dir), "original_scope": scope,
            "decisions": decisions, "rejected_reviews": rejected, "prior_constraints": prior_constraints}


def validate_restart_constraints(state: dict[str, Any], artifact: dict[str, Any], scope: list[str] | None = None) -> None:
    inherited = state.get("restart_inheritance")
    if inherited is None:
        return
    root = Path(state["root"])
    path = snapshots.safe_join_no_symlinks(root, inherited["path"])
    if not path.is_file() or sha256_file(path) != inherited["sha256"]:
        raise GraphError("Inherited restart constraints changed.")
    constraints = load_json(path)
    addressed = artifact.get("restart_constraints")
    repairs = [repair for review in constraints["rejected_reviews"] for repair in review["repair_list"]]
    if not isinstance(addressed, dict) or addressed.get("sha256") != inherited["sha256"] or addressed.get("decisions") != constraints["decisions"] or addressed.get("repair_requirements") != repairs:
        raise GraphError("Fresh work/review must explicitly address exact inherited decisions and rejected repair requirements.")
    if scope is not None and scope_roots(scope) != scope_roots(constraints["original_scope"]) and not state.get("scope_amendments"):
        raise GraphError("Restart cannot change inherited scope without an authorized amendment.")


def restart(run_dir: Path, reason: str, acknowledge_incomplete: bool, successor_task_id: str | None = None) -> dict[str, Any]:
    """Exact-preimage transfer, with a durable marker reserving admission."""
    reason = meaningful(reason, "restart reason", 8)
    if not acknowledge_incomplete:
        raise GraphError("Restart requires --acknowledge-incomplete and explicit authority.")
    raw = load_json(run_dir / STATE_NAME)
    root = root_path(str(raw.get("root", "")))
    old_task_id = legacy.validate_task_id(str(raw.get("task_id", "")))
    # Unlike run_path(), this lifecycle entry preserves lexical symlinks.
    if run_dir != snapshots.safe_join_no_symlinks(root, RUNS_REL / str(raw.get("run_id", ""))):
        raise GraphError("Restart source path is not its exact contained run.")
    marker_path = snapshots.safe_join_no_symlinks(root, RESTART_MARKER_REL)
    global_marker = load_json(marker_path) if marker_path.exists() else None
    existing_marker = global_marker
    completion_path = snapshots.safe_join_no_symlinks(root, (run_dir / "restart/completed-marker.json").relative_to(root))
    owns_marker = global_marker is not None and global_marker.get("source_run") == str(run_dir)
    if global_marker and not owns_marker and global_marker.get("status") == "completed":
        existing_marker = load_json(completion_path) if completion_path.exists() else None
    request = {"source_run": str(run_dir), "reason": reason, "requested_task_id": successor_task_id}
    snapshots.safe_join_no_symlinks(root, (run_dir / LOCK_NAME).relative_to(root))
    if existing_marker:
        operation_path = snapshots.safe_join_no_symlinks(root, (run_dir / "restart/operation.json").relative_to(root))
        operation = load_json(operation_path)
        if existing_marker.get("schema_version") != 1 or existing_marker.get("status") not in {"pending", "completed"} or existing_marker.get("source_run") != str(run_dir) or existing_marker.get("operation_sha256") != sha256_file(operation_path) or operation.get("request") != request:
            raise GraphError("Restart marker belongs to a different or tampered operation.")
    with legacy.mutation_guard(root, old_task_id, True, restart_marker=marker_path if owns_marker else None):
        with state_lock(run_dir):
            stage = snapshots.safe_join_no_symlinks(root, (run_dir / "restart").relative_to(root))
            # Re-read after obtaining admission: a stale pre-lock marker cannot
            # authorize reconciliation of a replaced operation.
            if (load_json(marker_path) if marker_path.exists() else None) != global_marker:
                raise GraphError("Restart marker changed during admission.")
            if not existing_marker and stage.exists():
                # Preparation was published atomically, but marker installation
                # may have been interrupted before any ownership write.
                load_restart_source(run_dir)
                reserved_path = snapshots.safe_join_no_symlinks(root, (stage / "reserved-marker.json").relative_to(root))
                reserved = load_json(reserved_path)
                operation_path = snapshots.safe_join_no_symlinks(root, (stage / "operation.json").relative_to(root))
                operation = load_json(operation_path)
                if reserved.get("schema_version") != 1 or reserved.get("status") != "pending" or reserved.get("source_run") != str(run_dir) or reserved.get("operation_sha256") != sha256_file(operation_path) or operation.get("request") != request:
                    raise GraphError("Unpublished restart preparation is not the exact requested operation.")
                existing_marker = reserved
                atomic_json(marker_path, existing_marker)
            if existing_marker:
                operation_path = snapshots.safe_join_no_symlinks(root, (stage / "operation.json").relative_to(root))
                operation = load_json(operation_path)
                if existing_marker.get("schema_version") != 1 or existing_marker.get("source_run") != str(run_dir) or existing_marker.get("operation_sha256") != sha256_file(operation_path) or operation.get("request") != request:
                    raise GraphError("Restart marker belongs to a different or tampered operation.")
                if existing_marker.get("status") == "completed":
                    successor = snapshots.safe_join_no_symlinks(root, operation["successor_run"])
                    current = load_run_state(successor)
                    if current.get("restart_inheritance", {}).get("source_run") != str(run_dir):
                        raise GraphError("Completed restart successor lineage changed.")
                    return result("restarted", "Restart already completed; successor preserved.", data={"run": str(successor), "task_id": current["task_id"], "idempotent": True})
            else:
                root, state, task_path, task = load_restart_source(run_dir)
                original_plan = snapshots.safe_join_no_symlinks(root, state["plan_path"])
                if not original_plan.is_file():
                    raise GraphError("Restart requires a plain existing original plan.")
                candidate_text, scope = restart_plan_copy(original_plan)
                constraints = restart_constraints(state, run_dir, scope)
                suffix = hashlib.sha256(str(run_dir).encode()).hexdigest()[:12]
                new_id = legacy.validate_task_id(successor_task_id or f"{old_task_id[:58]}-restart-{suffix}")
                if new_id == old_task_id:
                    raise GraphError("Restart must use a new task ID.")
                mode = "plan" if state["mode"] == "plan" else "full"
                graph = graph_contract()
                profile = state["profile"]
                budget = state.get("slice_budget", graph["delegation_policy"]["default_slice_estimate"])
                if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
                    raise GraphError("Restart slice estimate is malformed.")
                run_id = hashlib.sha256(f"{new_id}:{mode}:{profile}:root-only:{budget}:{graph['graph_version']}:1".encode()).hexdigest()[:16]
                new_run = snapshots.safe_join_no_symlinks(root, RUNS_REL / run_id)
                new_task_path = task_state_path(root, new_id)
                new_plan_rel = plan_relative(root, None, new_id, mode)
                new_plan = snapshots.safe_join_no_symlinks(root, new_plan_rel)
                baseline_rel = f".codex/task-delivery/{new_id}/baseline-{run_id}.json"
                baseline_path = snapshots.safe_join_no_symlinks(root, baseline_rel)
                constraints_path = new_run / "restart-constraints.json"
                targets = [new_run, new_task_path.parent, new_plan.parent]
                if any(path.exists() for path in targets) or stage.exists():
                    raise GraphError("Restart successor/staging collision; nothing retired.")
                standard = project_engineering_standard(root)
                # Preserve source prose; new candidate gets its own task metadata.
                candidate_text = f"<!-- Restart candidate for {new_id}; prior review is historical and grants no acceptance. -->\n" + candidate_text
                baseline = manifest(root, new_plan_rel)
                stamp = now()
                constraints_bytes = (json.dumps(constraints, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
                inheritance = {"source_run": str(run_dir), "path": constraints_path.relative_to(root).as_posix(), "sha256": hashlib.sha256(constraints_bytes).hexdigest()}
                new_task = {"schema_version": 3, "task_id": new_id, "title": task["title"], "outcome": task["outcome"], "phase": "running", "profile": profile,
                            "artifacts": {"plan": new_plan_rel}, "checkpoints": {}, "runs": [{"run_id": run_id, "mode": mode, "profile": profile, "implementation_strategy_request": "root-only", "slice_budget": budget, "started_at": stamp}],
                            "revision": 1, "created_at": stamp, "updated_at": stamp, "completed_at": None, "current_run": run_id, "baseline_manifest": baseline_rel,
                            "baseline_repo_digest": snapshots.manifest_digest(baseline), "engineering_standard": standard, "restart_inheritance": inheritance,
                            "verification_required": state["verification_required"] or bool(constraints["rejected_reviews"])}
                nodes = {name: {"status": "ready" if name == "work" else "pending", "attempts": 0, "receipts": []} for name in ("work", "verify", "complete")}
                new_state = {"schema_version": 3, "graph_id": "task-delivery", "graph_version": graph["graph_version"], "graph_sha256": sha256_file(GRAPH_PATH), "run_id": run_id,
                             "root": str(root), "task_id": new_id, "mode": mode, "profile": profile, "plan_path": new_plan_rel, "baseline_manifest": baseline_rel,
                             "baseline_repo_digest": new_task["baseline_repo_digest"], "task_state_snapshot": new_task, "status": "running", "task_status": "active", "control_status": "healthy", "control_issues": [],
                             "current": "work", "verification_required": new_task["verification_required"], "verification_repairs": 0, "implementation_strategy": "root-only", "implementation_strategy_request": "root-only",
                             "implementation_strategy_preferred": "root-only", "slice_budget": budget, "engineering_standard": standard, "slices": {}, "context": {}, "scope_amendments": [], "node_retries": {"work": 0, "verify": 0},
                             "decisions": [], "nodes": nodes, "created_at": stamp, "updated_at": stamp, "restart_inheritance": inheritance}
                old_run_bytes = (run_dir / STATE_NAME).read_bytes()
                old_task_bytes = task_path.read_bytes()
                retired_state = json.loads(old_run_bytes)
                retired_task = json.loads(old_task_bytes)
                retired_state.update(status="retired", task_status="retired", updated_at=stamp)
                retirement = {"schema_version": 1, "authority": "explicit-user", "reason": reason, "retired_at": stamp, "previous_status": state["status"], "successor_run": str(new_run), "successor_task_id": new_id,
                              "run_state_snapshot": {"path": str(stage / "pre-run-state.json"), "sha256": hashlib.sha256(old_run_bytes).hexdigest()}, "task_state_snapshot": {"path": str(stage / "pre-task-state.json"), "sha256": hashlib.sha256(old_task_bytes).hexdigest()}}
                retired_state["retirement"] = retirement
                retired_task.update(phase="retired", current_run=None, completed_at=None, updated_at=stamp, revision=int(task.get("revision", 0)) + 1, successor_task_id=new_id)
                for item in retired_task["runs"]:
                    if item["run_id"] == state["run_id"]:
                        item.update(status="retired", retirement_reason=reason, retired_at=stamp, successor_run=str(new_run))
                encode = lambda value: (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
                outputs = [(stage / "pre-run-state.json", old_run_bytes), (stage / "pre-task-state.json", old_task_bytes), (stage / "pre-plan.md", original_plan.read_bytes()),
                           (run_dir / STATE_NAME, encode(retired_state)), (task_path, encode(retired_task)), (new_plan, candidate_text.encode()), (baseline_path, encode(baseline)),
                           (constraints_path, constraints_bytes), (new_task_path, encode(new_task)), (new_run / STATE_NAME, encode(new_state))]
                reads = []
                for path in sorted(run_dir.rglob("*")):
                    if path.name == LOCK_NAME:
                        continue
                    snapshots.safe_join_no_symlinks(root, path.relative_to(root))
                    if path.is_file() and path != run_dir / STATE_NAME:
                        reads.append({"path": path.relative_to(root).as_posix(), "sha256": sha256_file(path)})
                for review in constraints["rejected_reviews"]:
                    evidence = snapshots.safe_join_no_symlinks(root, Path(review["source"]).relative_to(root))
                    if not evidence.is_file() or sha256_file(evidence) != review["sha256"]:
                        raise GraphError("Restart inherited rejected evidence changed.")
                    reads.append({"path": evidence.relative_to(root).as_posix(), "sha256": review["sha256"]})
                reads.extend([{"path": original_plan.relative_to(root).as_posix(), "sha256": sha256_file(original_plan)}, {"path": state["baseline_manifest"], "sha256": sha256_file(root / state["baseline_manifest"])}])
                # Exact source/code/doc basis is required throughout an interrupted transfer.
                operation = {"schema_version": 1, "request": request, "successor_run": new_run.relative_to(root).as_posix(), "basis": baseline, "basis_plan": new_plan_rel, "reads": reads, "writes": []}
                preparation = Path(tempfile.mkdtemp(prefix=".restart-preparation-", dir=run_dir))
                for index, (target, content) in enumerate(outputs):
                    staged = stage / f"write-{index}.bin"
                    atomic_bytes(preparation / staged.name, content)
                    operation["writes"].append({"path": target.relative_to(root).as_posix(), "preimage": sha256_file(target) if target.exists() else None, "postimage": hashlib.sha256(content).hexdigest(), "staged": staged.relative_to(root).as_posix()})
                operation_path = preparation / "operation.json"
                atomic_json(operation_path, operation)
                existing_marker = {"schema_version": 1, "status": "pending", "source_run": str(run_dir), "operation_sha256": sha256_file(operation_path)}
                atomic_json(preparation / "reserved-marker.json", existing_marker)
                os.rename(preparation, stage)
                atomic_json(marker_path, existing_marker)
            # Validate EVERY source/target before any continuation write. Never
            # overwrite an external edit just because a prior stage succeeded.
            if manifest(root, operation["basis_plan"]) != operation["basis"]:
                raise GraphError("Restart repository basis changed; preserve pending transfer for diagnosis.")
            for entry in operation["reads"]:
                path = snapshots.safe_join_no_symlinks(root, entry["path"])
                if not path.is_file() or sha256_file(path) != entry["sha256"]:
                    raise GraphError("Restart source evidence changed.")
            pending = []
            for entry in operation["writes"]:
                target = snapshots.safe_join_no_symlinks(root, entry["path"])
                staged = snapshots.safe_join_no_symlinks(root, entry["staged"])
                if not staged.is_file() or sha256_file(staged) != entry["postimage"]:
                    raise GraphError("Restart staged bytes changed.")
                current = sha256_file(target) if target.is_file() else None
                if target.exists() and not target.is_file():
                    raise GraphError("Restart target is not a plain file.")
                if current not in {entry["preimage"], entry["postimage"]}:
                    raise GraphError("Restart target preimage changed; no overwrite allowed.")
                if current != entry["postimage"]:
                    pending.append((target, staged, entry))
            for target, staged, entry in pending:
                current = sha256_file(target) if target.is_file() else None
                if current != entry["preimage"] or (target.exists() and not target.is_file()):
                    raise GraphError("Restart target changed during transfer; no overwrite allowed.")
                content = staged.read_bytes()
                if hashlib.sha256(content).hexdigest() != entry["postimage"]:
                    raise GraphError("Restart staged bytes changed during transfer.")
                atomic_bytes(target, content)
            existing_marker["status"] = "completed"
            atomic_json(completion_path, existing_marker)
            atomic_json(marker_path, existing_marker)
            successor = snapshots.safe_join_no_symlinks(root, operation["successor_run"])
            return result("restarted", "Unfinished run preserved and retired; current successor requires fresh work and review.", artifacts=[str(marker_path), str(successor)], data={"run": str(successor), "task_id": load_run_state(successor)["task_id"], "idempotent": False})


def degrade_control(run_dir: Path, reason: str) -> dict[str, Any]:
    reason = meaningful(reason, "control degradation reason", 8)
    with state_lock(run_dir):
        state = load_run_state(run_dir)
        if state["status"] in {"completed", "retired"}:
            raise GraphError("A terminal run cannot enter degraded control.")
        state["control_status"] = "degraded"
        issues = state.setdefault("control_issues", [])
        if reason not in issues:
            issues.append(reason)
        save_run(run_dir, state)
    return result(
        "degraded",
        "Control is degraded, but local code work may continue.",
        next_actions=[
            "Continue implementation and tests; verified completion needs a fresh healthy run."
        ],
        artifacts=[str(run_dir / STATE_NAME)],
        data={
            "task_status": state.get("task_status"),
            "control_status": "degraded",
        },
    )


def initialize(
    root_raw: str,
    mode: str,
    task_id: str,
    title: str,
    outcome: str,
    plan_raw: str | None,
    profile: str,
    implementation_strategy: str = "auto",
    slice_budget: int | None = None,
) -> dict[str, Any]:
    if mode not in MODES or profile not in PROFILES:
        raise GraphError("Режим или профиль Task Delivery неизвестен.")
    if implementation_strategy not in IMPLEMENTATION_STRATEGY_REQUESTS:
        raise GraphError("Implementation strategy должна быть auto, root-only или delegated-sequential.")
    if mode == "plan" and implementation_strategy == "delegated-sequential":
        raise GraphError("Режим plan не реализует код и не может требовать implementation slices.")
    if len(title.strip()) < 3 or len(outcome.strip()) < 8:
        raise GraphError("Нужны содержательные title и outcome.")
    root = root_path(root_raw)
    task_id = legacy.validate_task_id(task_id)
    graph = graph_contract()
    if slice_budget is not None and (
        not isinstance(slice_budget, int) or isinstance(slice_budget, bool) or slice_budget < 1
    ):
        raise GraphError("--slice-budget требует положительную оценку числа слайсов.")
    effective_slice_budget = (
        int(graph["delegation_policy"]["default_slice_estimate"])
        if slice_budget is None else slice_budget
    )
    policy = graph["delegation_policy"]
    strategy_request = "root-only" if mode == "plan" else implementation_strategy
    strategy_preferred = (
        policy["profile_preference"][profile]
        if strategy_request == "auto"
        else strategy_request
    )
    plan = plan_relative(root, plan_raw, task_id, mode)
    task_path = task_state_path(root, task_id)
    with legacy.mutation_guard(root, task_id, True):
        existing: dict[str, Any] | None = None
        engineering_standard = project_engineering_standard(root)
        if task_path.is_file():
            existing = load_json(task_path)
            if existing.get("schema_version") == 2:
                raise GraphError("Task-id принадлежит v2; продолжи его через legacy task_delivery.py.")
            if existing.get("schema_version") != 3:
                raise GraphError("Неизвестная версия Task Delivery state.")
            if mode != "implement" or existing.get("phase") != "awaiting_implementation":
                raise GraphError("Существующую v3-задачу можно продолжить только implement после plan mode.")
            if existing.get("artifacts", {}).get("plan") != plan:
                raise GraphError("Implement должен открыть точный ранее проверенный план.")
            plan_path = snapshots.safe_join_no_symlinks(root, plan)
            digest, scope = validate_plan(
                plan_path, graph_version=existing.get("graph_version")
            )
            review = existing.get("checkpoints", {}).get("plan-review")
            if not isinstance(review, dict) or review.get("plan_digest") != digest:
                raise GraphError("План изменился после review; нужен новый plan run.")
            if review.get("review_scope_manifest") != snapshots.scope_manifest(root, scope):
                raise GraphError("Область реализации изменилась после plan review; нужен новый план.")
            if PROFILE_RANK[profile] < PROFILE_RANK[existing["profile"]]:
                raise GraphError("Implement не может понизить уже выбранный профиль риска.")
            if "engineering_standard" in existing:
                if existing.get("engineering_standard") != engineering_standard:
                    raise GraphError(
                        "Canonical engineering standard изменился после plan review; нужен новый plan run."
                    )
            else:
                engineering_standard = None
        plan_path = snapshots.safe_join_no_symlinks(root, plan)
        if not plan_path.exists():
            atomic_text(plan_path, plan_template(task_id, title.strip(), outcome.strip()))
        if mode == "implement" and not existing:
            digest, scope = validate_plan(plan_path, graph_version=graph["graph_version"])
        baseline = manifest(root, plan)
        run_number = len(existing.get("runs", [])) + 1 if existing else 1
        raw_id = (
            f"{task_id}:{mode}:{profile}:{strategy_request}:{effective_slice_budget}:"
            f"{graph['graph_version']}:{run_number}"
        )
        run_id = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16]
        run_dir = snapshots.safe_join_no_symlinks(root, RUNS_REL / run_id)
        if run_dir.exists():
            state = load_run_state(run_dir)
            return ready(run_dir) if state["status"] != "completed" else result(
                "completed", "Run уже завершён.", artifacts=[str(run_dir)], data={"run": str(run_dir)}
            )
        run_dir.mkdir(parents=True, exist_ok=False)
        baseline_rel = f".codex/task-delivery/{task_id}/baseline-{run_id}.json"
        baseline_path = snapshots.safe_join_no_symlinks(root, baseline_rel)
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        snapshots.write_manifest(baseline_path, baseline)
        stamp = now()
        task = existing or {
            "schema_version": 3,
            "task_id": task_id,
            "title": title.strip(),
            "outcome": outcome.strip(),
            "phase": "running",
            "profile": profile,
            "artifacts": {"plan": plan},
            "checkpoints": {},
            "runs": [],
            "revision": 0,
            "created_at": stamp,
            "completed_at": None,
        }
        task["phase"] = "running"
        task["profile"] = profile
        task["baseline_manifest"] = baseline_rel
        task["baseline_repo_digest"] = snapshots.manifest_digest(baseline)
        task["current_run"] = run_id
        task["engineering_standard"] = engineering_standard
        task.setdefault("runs", []).append(
            {
                "run_id": run_id,
                "mode": mode,
                "profile": profile,
                "implementation_strategy_request": strategy_request,
                "slice_budget": effective_slice_budget,
                "started_at": stamp,
            }
        )
        task_snapshot = json.loads(json.dumps(task))
        nodes = {name: {"status": "pending", "attempts": 0, "receipts": []} for name in ("work", "verify", "complete")}
        nodes["work"]["status"] = "ready"
        run = {
            "schema_version": 3,
            "graph_id": "task-delivery",
            "graph_version": graph["graph_version"],
            "graph_sha256": sha256_file(GRAPH_PATH),
            "run_id": run_id,
            "root": str(root),
            "task_id": task_id,
            "mode": mode,
            "profile": profile,
            "plan_path": plan,
            "baseline_manifest": baseline_rel,
            "baseline_repo_digest": snapshots.manifest_digest(baseline),
            "task_state_snapshot": task_snapshot,
            "status": "running",
            "task_status": "active",
            "control_status": "healthy",
            "control_issues": [],
            "current": "work",
            "verification_required": bool(existing and existing.get("verification_required")),
            **({"restart_inheritance": existing["restart_inheritance"]}
               if existing and existing.get("restart_inheritance") else {}),
            "verification_repairs": 0,
            "implementation_strategy": "root-only",
            "implementation_strategy_request": strategy_request,
            "implementation_strategy_preferred": strategy_preferred,
            "slice_budget": effective_slice_budget,
            "engineering_standard": engineering_standard,
            "slices": {},
            "context": {
                "latest_checkpoint_path": None,
                "latest_checkpoint_sha256": None,
                "rehydrated_checkpoint_sha256": None,
                "rehydrated_at": None,
                "task_checkpoint_path": None,
                "task_checkpoint_sha256": None,
            },
            "scope_amendments": [],
            **({"scope_authority": {"plan_digest": digest, "scope": scope}}
               if mode == "implement" else {}),
            "node_retries": {"work": 0, "verify": 0},
            "decisions": [],
            "nodes": nodes,
            "created_at": stamp,
            "updated_at": stamp,
        }
        save_task(task_path, task)
        save_run(run_dir, run)
    return ready(run_dir)


def ready(run_dir: Path) -> dict[str, Any]:
    state = load_run_state(run_dir)
    if state["status"] == "retired":
        return result(
            "retired",
            "Task Delivery run закрыт как незавершённый; продолжение действий запрещено.",
            artifacts=[str(run_dir / STATE_NAME)],
            data={
                "run": str(run_dir),
                "task_id": state["task_id"],
                "mode": state["mode"],
                "profile": state["profile"],
                "current": state["current"],
                "task_status": "retired",
                "retirement": state.get("retirement"),
            },
        )
    current = state["current"]
    staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
    rejected_work_sha = verification_repair_work_sha(state) if staged_contract else None
    delegated_repair_sha = (
        rejected_work_sha
        if state.get("implementation_strategy") == "delegated-sequential"
        else None
    )
    actions: list[str] = []
    if state["status"] == "suspended":
        actions = [f"{runner_command()} resume --run {shlex.quote(str(run_dir))}"]
    elif state["status"] == "running" and current in {"work", "verify"}:
        artifact = run_dir / (WORK_NAME if current == "work" else VERIFY_NAME)
        actions = [
            f"Создай {artifact}",
            f"{runner_command()} record --run {shlex.quote(str(run_dir))} --node {current} --outcome <outcome>",
        ]
        records = state.get("slices", {}) if current == "work" else {}
        successful_unaccepted = sorted(
            name
            for name, item in records.items()
            if item.get("worker_status") in {"done", "done_with_concerns"}
            and item.get("status") != "accepted"
        )
        superseded: set[str] = set()
        for item in records.values():
            packet_path = Path(str(item.get("packet_path", "")))
            if packet_path.is_file():
                predecessor = load_json(packet_path).get("supersedes")
                if isinstance(predecessor, str):
                    superseded.add(predecessor)
        unresolved = sorted(
            name
            for name, item in records.items()
            if item.get("worker_status") in {"needs_context", "blocked"}
            and item.get("repair_for_work_sha256") is None
            and name not in superseded
        )
        matching_repairs = [
            item
            for item in records.values()
            if item.get("repair_for_work_sha256") == delegated_repair_sha
        ]
        if staged_contract and current == "work" and successful_unaccepted:
            identifier = successful_unaccepted[0]
            actions = [
                "Проверь exact diff и хотя бы один assigned slice check, затем выполни: "
                f"{runner_command()} slice-accept --run {shlex.quote(str(run_dir))} "
                f"--slice-id {shlex.quote(identifier)} --acceptance <acceptance.json>"
            ]
        elif staged_contract and current == "work" and unresolved:
            identifier = unresolved[-1]
            actions = [
                "Создай bounded successor slice с "
                f"supersedes={identifier}; если нужен новый technical file path, "
                "снача выполни bounded scope-amend."
            ]
        elif staged_contract and current == "work" and delegated_repair_sha and not matching_repairs:
            actions = [
                "Создай ровно один verifier repair slice с "
                f"repair_for_work_sha256={delegated_repair_sha} и снова проведи root acceptance."
            ]
        elif staged_contract and current == "work" and rejected_work_sha and not delegated_repair_sha:
            actions.insert(0, "Исправь отклонённый root-owned candidate и снова запиши task.json для verify.")
        elif (
            current == "work"
            and state["mode"] != "plan"
            and state.get("implementation_strategy_preferred") == "delegated-sequential"
            and not records
            and rejected_work_sha is None
        ):
            actions.insert(0, "Выдели bounded implementation slice и выполни slice-create до запуска task_worker.")
        context = state.get("context", {})
        checkpoint_sha = context.get("latest_checkpoint_sha256") if isinstance(context, dict) else None
        if (
            staged_contract
            and current == "work"
            and checkpoint_sha
            and context.get("rehydrated_checkpoint_sha256") != checkpoint_sha
        ):
            actions.insert(
                0,
                "Только если нужен следующий slice: "
                f"{runner_command()} context-rehydrate --run {shlex.quote(str(run_dir))}",
            )
    elif state["status"] == "running" and current == "complete":
        actions = [f"{runner_command()} complete --run {shlex.quote(str(run_dir))}"]
    return result(
        state["status"],
        f"Task Delivery готов: {current}.",
        next_actions=actions,
        artifacts=[str(run_dir), str(Path(state["root"]) / state["plan_path"])],
        data={
            "run": str(run_dir),
            "task_id": state["task_id"],
            "mode": state["mode"],
            "profile": state["profile"],
            "current": current,
            "task_status": state.get("task_status", "active"),
            "control_status": state.get("control_status", "healthy"),
            "control_issues": state.get("control_issues", []),
            "control_plane_policy": graph_contract()["control_plane_policy"],
            "artifact": str(run_dir / (WORK_NAME if current == "work" else VERIFY_NAME)) if current in {"work", "verify"} else None,
            "mcp_policy": graph_contract()["mcp_policy"] if current == "work" else None,
            "execution_policy": (
                graph_contract()["execution_policy"] if current == "work" else None
            ),
            "implementation_strategy": state.get("implementation_strategy", "root-only"),
            "implementation_strategy_request": state.get("implementation_strategy_request", "auto"),
            "implementation_strategy_preferred": state.get("implementation_strategy_preferred", "root-only"),
            "slice_budget": slice_estimate(state),
            "slice_budget_kind": "estimate" if adaptive_delegation(state) else "limit",
            "engineering_standard": state.get("engineering_standard"),
            "context": state.get("context", {}),
            "scope_amendment_count": len(state.get("scope_amendments", [])),
            "verification_repair_work_sha256": delegated_repair_sha,
            "whole_review_required": requires_whole_review(state),
            "slices": [
                {
                    "slice_id": identifier,
                    "status": item.get("status"),
                    "worker_status": item.get("worker_status"),
                    "packet": item.get("packet_path"),
                    "packet_sha256": item.get("packet_sha256"),
                    "receipt": item.get("receipt_path"),
                    "receipt_sha256": item.get("receipt_sha256"),
                    "acceptance": item.get("acceptance_path"),
                    "acceptance_sha256": item.get("acceptance_sha256"),
                }
                for identifier, item in sorted(state.get("slices", {}).items())
            ],
        },
    )


def preserve_artifact(run_dir: Path, node: str, attempt: int, source: Path) -> tuple[Path, str]:
    digest = sha256_file(source)
    target = run_dir / "receipts" / f"{node}-{attempt}.json"
    atomic_text(target, source.read_text(encoding="utf-8"))
    if sha256_file(target) != digest:
        raise GraphError("Не удалось сохранить immutable receipt.")
    return target, digest


def record(run_dir: Path, node: str, outcome: str) -> dict[str, Any]:
    if node not in {"work", "verify"}:
        raise GraphError("Record допускает только work или verify.")
    root: Path
    task_id: str
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    with legacy.mutation_guard(root, task_id, True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state["status"] != "running" or state["current"] != node or state["nodes"][node]["status"] != "ready":
                raise GraphError(f"Узел {node} сейчас не готов.")
            artifact_path = run_dir / (WORK_NAME if node == "work" else VERIFY_NAME)
            artifact = load_json(artifact_path)
            if node == "work":
                if outcome == "failed":
                    state["nodes"][node]["status"] = "failed"
                    state["nodes"][node]["attempts"] += 1
                    state["status"] = "blocked"
                    save_run(run_dir, state)
                    return result("blocked", "Work остановлен; доступен один retry.", artifacts=[str(run_dir)])
                details = validate_work(state, artifact, outcome, run_dir)
                attempt = state["nodes"][node]["attempts"] + 1
                preserved, digest = preserve_artifact(run_dir, node, attempt, artifact_path)
                receipt = {"path": str(preserved), "source": str(artifact_path), "sha256": digest, "outcome": outcome, "at": now(), **details}
                state["nodes"][node]["attempts"] = attempt
                state["nodes"][node]["receipts"].append(receipt)
                state["nodes"][node]["status"] = "completed"
                if outcome == "decision":
                    decision = dict(artifact["decision"])
                    decision["id"] = hashlib.sha256((digest + decision["question"]).encode("utf-8")).hexdigest()[:12]
                    decision["requested_at"] = now()
                    state["decisions"].append(decision)
                    state["status"] = "decision-required"
                elif outcome == "verify":
                    state["verification_required"] = True
                    state["current"] = "verify"
                    state["nodes"]["verify"]["status"] = "ready"
                else:
                    state["current"] = "complete"
                    state["nodes"]["complete"]["status"] = "ready"
            else:
                if outcome not in {"succeeded", "failed"}:
                    raise GraphError("Verify outcome должен быть succeeded или failed.")
                validate_verification(state, artifact, outcome)
                attempt = state["nodes"][node]["attempts"] + 1
                preserved, digest = preserve_artifact(run_dir, node, attempt, artifact_path)
                receipt = {
                    "path": str(preserved),
                    "source": str(artifact_path),
                    "sha256": digest,
                    "work_sha256": state["nodes"]["work"]["receipts"][-1]["sha256"],
                    **({"reviewer_role": artifact["reviewer_role"]} if state.get("graph_version") in REVIEW_CONTRACT_VERSIONS else {}),
                    "outcome": outcome,
                    "at": now(),
                }
                state["nodes"][node]["attempts"] = attempt
                state["nodes"][node]["receipts"].append(receipt)
                if outcome == "succeeded":
                    state["nodes"][node]["status"] = "completed"
                    state["current"] = "complete"
                    state["nodes"]["complete"]["status"] = "ready"
                else:
                    state["verification_repairs"] += 1
                    if state["verification_repairs"] > graph_contract()["limits"]["max_verification_repairs"]:
                        state["nodes"][node]["status"] = "failed"
                        state["status"] = "blocked"
                    else:
                        state["nodes"][node]["status"] = "pending"
                        state["nodes"]["work"]["status"] = "ready"
                        state["current"] = "work"
            save_run(run_dir, state)
    return ready(run_dir)


def decide(run_dir: Path, answer: str) -> dict[str, Any]:
    if len(answer.strip()) < 3:
        raise GraphError("Ответ на решение не должен быть пустым.")
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    with legacy.mutation_guard(root, initial["task_id"], True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state["status"] != "decision-required" or not state["decisions"]:
                raise GraphError("Run не ожидает решения.")
            state["decisions"][-1]["answer"] = answer.strip()
            state["decisions"][-1]["resolved_at"] = now()
            state["status"] = "running"
            state["current"] = "work"
            state["nodes"]["work"]["status"] = "ready"
            save_run(run_dir, state)
    return ready(run_dir)


def retry(run_dir: Path, node: str) -> dict[str, Any]:
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    with legacy.mutation_guard(root, initial["task_id"], True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state["status"] != "blocked" or state["nodes"].get(node, {}).get("status") != "failed":
                raise GraphError("Указанный узел не находится в failed состоянии.")
            if node == "verify" and state["verification_repairs"] > graph_contract()["limits"]["max_verification_repairs"]:
                raise GraphError("Verification repair limit исчерпан; второй reject терминален для этого run.")
            if state["node_retries"].get(node, 0) >= graph_contract()["limits"]["max_node_retries"]:
                raise GraphError("Retry limit исчерпан.")
            state["node_retries"][node] += 1
            state["status"] = "running"
            state["current"] = node
            state["nodes"][node]["status"] = "ready"
            save_run(run_dir, state)
    return ready(run_dir)


def verify_slices_integrity(state: dict[str, Any], run_dir: Path) -> None:
    if state.get("graph_version") not in SLICE_CONTRACT_VERSIONS:
        return
    staged_contract = state.get("graph_version") in STAGED_SLICE_CONTRACT_VERSIONS
    records = state.get("slices", {})
    if not isinstance(records, dict):
        raise GraphError("Run slice registry повреждён.")
    for identifier, record in records.items():
        expected = slice_directory(run_dir, identifier)
        packet = Path(str(record.get("packet_path", "")))
        baseline = Path(str(record.get("baseline_path", "")))
        if packet.resolve(strict=False) != (expected / SLICE_PACKET_NAME).resolve(strict=False):
            raise GraphError(f"Slice packet имеет неожиданный путь: {identifier}")
        if baseline.resolve(strict=False) != (expected / SLICE_BASELINE_NAME).resolve(strict=False):
            raise GraphError(f"Slice baseline имеет неожиданный путь: {identifier}")
        if not packet.is_file() or sha256_file(packet) != record.get("packet_sha256"):
            raise GraphError(f"Slice packet изменился: {identifier}")
        baseline_value = snapshots.load_manifest(baseline)
        if snapshots.manifest_digest(baseline_value) != record.get("base_repo_digest"):
            raise GraphError(f"Slice baseline изменился: {identifier}")
        receipt_value = record.get("receipt_path")
        if record.get("status") in {"recorded", "accepted"}:
            receipt = Path(str(receipt_value or ""))
            if receipt.resolve(strict=False) != (expected / "worker-receipt.json").resolve(strict=False):
                raise GraphError(f"Worker receipt имеет неожиданный путь: {identifier}")
            if not receipt.is_file() or sha256_file(receipt) != record.get("receipt_sha256"):
                raise GraphError(f"Worker receipt изменился: {identifier}")
        if staged_contract and record.get("status") == "accepted":
            acceptance = Path(str(record.get("acceptance_path", "")))
            if acceptance.resolve(strict=False) != (expected / SLICE_ACCEPTANCE_NAME).resolve(strict=False):
                raise GraphError(f"Root acceptance имеет неожиданный путь: {identifier}")
            if not acceptance.is_file() or sha256_file(acceptance) != record.get("acceptance_sha256"):
                raise GraphError(f"Root acceptance изменился: {identifier}")
    if staged_contract:
        validate_amendment_chain(state, run_dir)
        accepted_ids = {
            identifier for identifier, record in records.items() if record.get("status") == "accepted"
        }
        if accepted_ids:
            checkpoint, _ = load_context_checkpoint(state, run_dir)
            if {item["slice_id"] for item in checkpoint["accepted_slices"]} != accepted_ids:
                raise GraphError("Latest context checkpoint не покрывает exact accepted slices.")


def verify_integrity(state: dict[str, Any]) -> dict[str, Any]:
    root = Path(state["root"])
    work = state["nodes"]["work"]["receipts"][-1]
    run_dir = Path(work["path"]).parent.parent
    verify_slices_integrity(state, run_dir)
    for key in ("path", "source"):
        path = Path(work[key])
        if not path.is_file() or sha256_file(path) != work["sha256"]:
            raise GraphError("task.json изменился после record.")
    if state["graph_version"] == RESEARCH_RECEIPT_VERSION:
        validate_research(load_json(Path(work["path"])).get("research"), root=root, admission=False)
    plan = snapshots.safe_join_no_symlinks(root, state["plan_path"])
    digest, scope = validate_plan(plan, graph_version=state.get("graph_version"))
    validate_scope_authority(state, run_dir, digest, scope)
    if (
        plan_digest(plan, graph_version=state.get("graph_version"))
        != work["plan_digest"]
    ):
        raise GraphError("План изменился после record.")
    if state["verification_required"] or state.get("verification_repairs") or requires_whole_review(state):
        verifier = state["nodes"]["verify"]
        if verifier["status"] != "completed" or not verifier["receipts"]:
            raise GraphError("Обязательный verify не завершён.")
        receipt = verifier["receipts"][-1]
        if receipt["outcome"] != "succeeded" or receipt["work_sha256"] != work["sha256"]:
            raise GraphError("Verifier PASS не связан с текущим task.json.")
        for key in ("path", "source"):
            path = Path(receipt[key])
            if not path.is_file() or sha256_file(path) != receipt["sha256"]:
                raise GraphError("verification.json изменился после record.")
        if state.get("graph_version") in REVIEW_CONTRACT_VERSIONS:
            validate_verification(state, load_json(Path(receipt["path"])), "succeeded")
    baseline = snapshots.load_manifest(snapshots.safe_join_no_symlinks(root, state["baseline_manifest"]))
    changed = snapshots.changed_paths(baseline, manifest(root, state["plan_path"]))
    if changed != work["changed_paths"]:
        raise GraphError("Реализация изменилась после work receipt.")
    legacy._MANIFEST_CACHE.clear()
    task = load_json(task_state_path(root, state["task_id"]))
    task["checkpoints"]["plan-review"] = {
        "plan_digest": work["plan_digest"],
        "verdict": "pass",
        "review_scope_manifest": work["scope_manifest"],
        "reviewed_at": now(),
    }
    current_digest = legacy.implementation_repo_state(root, task)[1]
    if current_digest != work["implementation_digest"]:
        raise GraphError("Implementation digest изменился после work receipt.")
    return {"task": task, "work": work, "implementation_digest": current_digest}


def complete(run_dir: Path) -> dict[str, Any]:
    initial = load_run_state(run_dir)
    root = Path(initial["root"])
    task_id = initial["task_id"]
    if initial.get("verification_required") and initial.get("control_status", "healthy") != "healthy":
        raise GraphError("Verified completion requires healthy control; continue code work or start a fresh tracked run.")
    with legacy.mutation_guard(root, task_id, True, allow_project_obligation=True):
        with state_lock(run_dir):
            state = load_run_state(run_dir)
            if state["status"] == "completed":
                return result("completed", "Task Delivery run уже завершён.", artifacts=[str(run_dir)])
            if state["status"] != "running" or state["current"] != "complete":
                raise GraphError("Run ещё не готов к complete.")
            task_path = task_state_path(root, task_id)
            persisted_task = load_json(task_path)
            if persisted_task.get("schema_version") == 3 and persisted_task.get("phase") == "completed":
                last_run = persisted_task.get("runs", [])[-1] if persisted_task.get("runs") else {}
                if last_run.get("run_id") != state["run_id"]:
                    raise GraphError("Completed task state принадлежит другому run.")
                recovered_integrity = verify_integrity(state)
                handoff_checkpoint = persisted_task.get("checkpoints", {}).get("handoff")
                if not isinstance(handoff_checkpoint, dict):
                    raise GraphError("Completed task state не содержит handoff checkpoint.")
                handoff_path = snapshots.safe_join_no_symlinks(root, str(handoff_checkpoint.get("path", "")))
                if (
                    not handoff_path.is_file()
                    or sha256_file(handoff_path) != handoff_checkpoint.get("sha256")
                    or recovered_integrity["implementation_digest"] != handoff_checkpoint.get("implementation_repo_digest")
                ):
                    raise GraphError("Прерванное завершение имеет дрейф реализации или handoff; сначала восстанови точный receipt.")
                documentation_required = (
                    handoff_checkpoint.get("documentation_impact_class", "semantic") != "none"
                )
                if documentation_required:
                    try:
                        legacy.mark_project_start_maintenance_required(
                            root, task_path, persisted_task
                        )
                    except legacy.TaskError as exc:
                        raise GraphError(str(exc)) from exc
                legacy.obligation_marker(root, task_id).unlink(missing_ok=True)
                state["nodes"]["complete"]["status"] = "completed"
                state["status"] = "completed"
                state["task_status"] = "completed"
                save_run(run_dir, state)
                return result(
                    "completed",
                    "Прерванное завершение согласовано без изменения Task Delivery receipt.",
                    artifacts=[str(root / HANDOFFS_REL / task_id / "HANDOFF.md"), str(run_dir)],
                    data={
                        "phase": "completed",
                        "task_status": "completed",
                        "task_id": task_id,
                        "documentation_maintenance_required": documentation_required,
                    },
                )
            integrity = verify_integrity(state)
            task = integrity["task"]
            work = integrity["work"]
            plan_mode = load_json(Path(work["source"]))["plan"]["review"]["mode"]
            reviewer = {}
            if state.get("graph_version") in REVIEW_CONTRACT_VERSIONS:
                if state["mode"] == "plan" and state["verification_required"]:
                    verifier = load_json(Path(state["nodes"]["verify"]["receipts"][-1]["path"]))
                    if verifier.get("reviewer_role") == "task_plan_reviewer":
                        reviewer = {key: verifier[key] for key in ("reviewer_role", "reviewer_receipt")}
                        plan_mode = "independent"
                elif work.get("plan_reviewer"):
                    reviewer = {"reviewer_role": "task_plan_reviewer", "reviewer_receipt": work["plan_reviewer"]}
            elif state["verification_required"] and state["mode"] == "plan":
                plan_mode = "independent"
            task["checkpoints"]["plan-review"] = {
                "plan_digest": work["plan_digest"],
                "scope": work["scope"],
                "verdict": "pass",
                "mode": plan_mode,
                **reviewer,
                "profile": state["profile"],
                "review_scope_manifest": work["scope_manifest"],
                "reviewed_at": now(),
            }
            task["plan_review"] = dict(task["checkpoints"]["plan-review"])
            task["last_work_receipt"] = work["path"]
            if state["mode"] == "plan":
                task["phase"] = "awaiting_implementation"
                task["current_run"] = None
                task["runs"][-1]["completed_at"] = now()
                task["runs"][-1]["status"] = "awaiting_implementation"
                save_task(task_path, task)
                state["nodes"]["complete"]["status"] = "completed"
                state["status"] = "completed"
                state["task_status"] = "awaiting_implementation"
                save_run(run_dir, state)
                return result(
                    "completed",
                    "План проверен; реализация не запускалась.",
                    next_actions=[f"Запусти implement с task-id {task_id} и тем же --plan."],
                    artifacts=[str(root / state["plan_path"]), str(run_dir)],
                    data={
                        "phase": "awaiting_implementation",
                        "task_status": "awaiting_implementation",
                        "task_id": task_id,
                    },
                )
            task["phase"] = "ready_to_complete"
            task["current_run"] = None
            task["runs"][-1]["completed_at"] = now()
            task["runs"][-1]["status"] = "completed"
            task["completed_at"] = now()
            task["checkpoints"]["result-review"] = {
                "work_sha256": work["sha256"],
                "implementation_repo_digest": integrity["implementation_digest"],
                "verified": bool(state["verification_required"]),
                "completed_at": now(),
            }
            task["baseline_manifest"] = state["baseline_manifest"]
            task["baseline_repo_digest"] = state["baseline_repo_digest"]
            task["artifacts"] = {"plan": state["plan_path"]}
            canonical_files, canonical_prefixes = legacy.project_start_canonical_contract(root)
            changed_docs = sorted(
                path
                for path in work["changed_paths"]
                if path in canonical_files or any(path.startswith(prefix) for prefix in canonical_prefixes)
            )
            if changed_docs:
                raise GraphError("Task Delivery не должен менять канонические Project Start документы: " + ", ".join(changed_docs[:20]))
            work_artifact = load_json(Path(work["source"]))
            handoff_rel = (HANDOFFS_REL / task_id / "HANDOFF.md").as_posix()
            handoff = snapshots.safe_join_no_symlinks(root, handoff_rel)
            documentation_impact = work.get("documentation_impact")
            if not isinstance(documentation_impact, dict):
                documentation_impact = validate_documentation_impact(
                    work_artifact.get("documentation_impact"),
                    current_contract=uses_code_first_contract(state),
                )
            documentation_required = documentation_impact["class"] != "none"
            proposal = documentation_impact["summary"]
            risks = work_artifact["residual_risks"] or ["No known residual risks after the recorded checks."]
            handoff_text = (
                f"# Task Delivery handoff: {task_id}\n\n"
                "Status: READY\n"
                "Criteria passed: YES\n"
                "Rollback documented: YES\n"
                "Residual risks documented: YES\n"
                "Canonical docs changed: NO\n"
                f"Documentation impact: {documentation_impact['class']}\n"
                f"Implementation SHA-256: {integrity['implementation_digest']}\n"
                f"Proposed documentation maintenance: {proposal}\n\n"
                f"## Summary\n\n{work_artifact['summary']}\n\n"
                f"## Rollback\n\n{work_artifact['rollback']}\n\n"
                "## Residual risks\n\n" + "\n".join(f"- {item}" for item in risks) + "\n"
            )
            atomic_text(handoff, handoff_text)
            task["checkpoints"]["handoff"] = {
                "path": handoff_rel,
                "sha256": sha256_file(handoff),
                "implementation_repo_digest": integrity["implementation_digest"],
                "documentation_impact_class": documentation_impact["class"],
                "recorded_at": now(),
            }
            marker = legacy.obligation_marker(root, task_id)
            if documentation_required:
                atomic_json(
                    marker,
                    {
                        "schema_version": 1,
                        "task_id": task_id,
                        "handoff_path": handoff_rel,
                        "handoff_sha256": sha256_file(handoff),
                        "created_at": now(),
                    },
                )
            task["phase"] = "completed"
            save_task(task_path, task)
            if documentation_required:
                try:
                    legacy.mark_project_start_maintenance_required(root, task_path, task)
                except legacy.TaskError as exc:
                    raise GraphError(str(exc)) from exc
            marker.unlink(missing_ok=True)
            state["nodes"]["complete"]["status"] = "completed"
            state["status"] = "completed"
            state["task_status"] = "completed"
            save_run(run_dir, state)
    return result(
        "completed",
        "Реализация, тесты и проверка завершены; handoff создан автоматически.",
        artifacts=[str(root / HANDOFFS_REL / task_id / "HANDOFF.md"), str(run_dir)],
        data={
            "phase": "completed",
            "task_status": "completed",
            "task_id": task_id,
            "documentation_maintenance_required": documentation_required,
        },
    )


def status(run_dir: Path) -> dict[str, Any]:
    state = load_run_state(run_dir)
    repair_work_sha = (
        verification_repair_work_sha(state)
        if (
            uses_code_first_contract(state)
            and state.get("implementation_strategy") == "delegated-sequential"
        )
        else None
    )
    return result(
        state["status"],
        "Состояние Task Delivery прочитано без изменений.",
        artifacts=[str(run_dir / STATE_NAME)],
        data={
            "task_id": state["task_id"],
            "mode": state["mode"],
            "profile": state["profile"],
            "current": state["current"],
            "status": state["status"],
            "task_status": state.get("task_status", "active"),
            "control_status": state.get("control_status", "healthy"),
            "control_issues": state.get("control_issues", []),
            "control_plane_policy": graph_contract()["control_plane_policy"],
            "verification_repairs": state["verification_repairs"],
            "execution_policy": graph_contract()["execution_policy"],
            "implementation_strategy": state.get("implementation_strategy", "root-only"),
            "implementation_strategy_request": state.get("implementation_strategy_request", "auto"),
            "implementation_strategy_preferred": state.get("implementation_strategy_preferred", "root-only"),
            "slice_budget": slice_estimate(state),
            "slice_budget_kind": "estimate" if adaptive_delegation(state) else "limit",
            "context": state.get("context", {}),
            "scope_amendment_count": len(state.get("scope_amendments", [])),
            "verification_repair_work_sha256": repair_work_sha,
            "slices": [
                {
                    "slice_id": identifier,
                    "status": item.get("status"),
                    "worker_status": item.get("worker_status"),
                }
                for identifier, item in sorted(state.get("slices", {}).items())
            ],
        },
    )


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(description=__doc__)
    sub = command.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--root", required=True)
    init.add_argument("--mode", choices=sorted(MODES), default="full")
    init.add_argument("--task-id", required=True)
    init.add_argument("--title", required=True)
    init.add_argument("--outcome", required=True)
    init.add_argument("--plan")
    init.add_argument("--profile", choices=sorted(PROFILES), default="standard")
    init.add_argument(
        "--implementation-strategy",
        choices=sorted(IMPLEMENTATION_STRATEGY_REQUESTS),
        default="auto",
    )
    init.add_argument("--slice-budget", type=int, help="Positive planning estimate, not a task-stop limit")
    ready_parser = sub.add_parser("ready")
    ready_parser.add_argument("--run", required=True)
    suspend_parser = sub.add_parser("suspend")
    suspend_parser.add_argument("--run", required=True)
    suspend_parser.add_argument("--reason", required=True)
    suspend_parser.add_argument("--next-objective", required=True)
    resume_parser = sub.add_parser("resume")
    resume_parser.add_argument("--run", required=True)
    retire_parser = sub.add_parser("retire")
    retire_parser.add_argument("--run", required=True)
    retire_parser.add_argument("--reason", required=True)
    retire_parser.add_argument("--acknowledge-incomplete", action="store_true")
    restart_parser = sub.add_parser("restart")
    restart_parser.add_argument("--run", required=True)
    restart_parser.add_argument("--reason", required=True)
    restart_parser.add_argument("--acknowledge-incomplete", action="store_true")
    restart_parser.add_argument("--successor-task-id")
    control_degrade = sub.add_parser("control-degrade")
    control_degrade.add_argument("--run", required=True)
    control_degrade.add_argument("--reason", required=True)
    slice_create = sub.add_parser("slice-create")
    slice_create.add_argument("--run", required=True)
    slice_create.add_argument("--packet", required=True)
    slice_record = sub.add_parser("slice-record")
    slice_record.add_argument("--run", required=True)
    slice_record.add_argument("--slice-id", required=True)
    slice_record.add_argument("--receipt", required=True)
    slice_accept = sub.add_parser("slice-accept")
    slice_accept.add_argument("--run", required=True)
    slice_accept.add_argument("--slice-id", required=True)
    slice_accept.add_argument("--acceptance", required=True)
    context_rehydrate = sub.add_parser("context-rehydrate")
    context_rehydrate.add_argument("--run", required=True)
    scope_amend = sub.add_parser("scope-amend")
    scope_amend.add_argument("--run", required=True)
    scope_amend.add_argument("--amendment", required=True)
    record_parser = sub.add_parser("record")
    record_parser.add_argument("--run", required=True)
    record_parser.add_argument("--node", choices=("work", "verify"), required=True)
    record_parser.add_argument("--outcome", choices=("succeeded", "verify", "decision", "failed"), required=True)
    decide_parser = sub.add_parser("decide")
    decide_parser.add_argument("--run", required=True)
    decide_parser.add_argument("--answer", required=True)
    retry_parser = sub.add_parser("retry")
    retry_parser.add_argument("--run", required=True)
    retry_parser.add_argument("--node", choices=("work", "verify"), required=True)
    complete_parser = sub.add_parser("complete")
    complete_parser.add_argument("--run", required=True)
    status_parser = sub.add_parser("status")
    status_parser.add_argument("--run", required=True)
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            payload = initialize(
                args.root,
                args.mode,
                args.task_id,
                args.title,
                args.outcome,
                args.plan,
                args.profile,
                args.implementation_strategy,
                args.slice_budget,
            )
        elif args.command == "ready":
            payload = ready(run_path(args.run))
        elif args.command == "suspend":
            payload = suspend(run_path(args.run), args.reason, args.next_objective)
        elif args.command == "resume":
            payload = resume(run_path(args.run))
        elif args.command == "retire":
            payload = retire(run_path(args.run), args.reason, args.acknowledge_incomplete)
        elif args.command == "restart":
            payload = restart(Path(args.run).expanduser().absolute(), args.reason, args.acknowledge_incomplete, args.successor_task_id)
        elif args.command == "control-degrade":
            payload = degrade_control(run_path(args.run), args.reason)
        elif args.command == "slice-create":
            payload = register_slice(run_path(args.run), Path(args.packet))
        elif args.command == "slice-record":
            payload = record_slice(run_path(args.run), args.slice_id, Path(args.receipt))
        elif args.command == "slice-accept":
            payload = accept_slice(run_path(args.run), args.slice_id, Path(args.acceptance))
        elif args.command == "context-rehydrate":
            payload = rehydrate_context(run_path(args.run))
        elif args.command == "scope-amend":
            payload = amend_scope(run_path(args.run), Path(args.amendment))
        elif args.command == "record":
            payload = record(run_path(args.run), args.node, args.outcome)
        elif args.command == "decide":
            payload = decide(run_path(args.run), args.answer)
        elif args.command == "retry":
            payload = retry(run_path(args.run), args.node)
        elif args.command == "complete":
            payload = complete(run_path(args.run))
        else:
            payload = status(run_path(args.run))
    except (GraphError, legacy.TaskError, snapshots.SnapshotError, OSError, KeyError, ValueError) as exc:
        payload = failure_result(exc)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["status"] not in {"failed", "blocked"} else 2


if __name__ == "__main__":
    sys.exit(main())
