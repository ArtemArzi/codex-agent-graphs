#!/usr/bin/env python3
"""Run repository validation without third-party dependencies."""

from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def find_skill_validator() -> Path | None:
    candidates = [
        Path.home() / ".codex" / "skills" / ".system" / "skill-creator" / "scripts" / "quick_validate.py",
        Path.home() / ".agents" / "skills" / ".system" / "skill-creator" / "scripts" / "quick_validate.py",
    ]
    windows_users = Path("/mnt/c/Users")
    if windows_users.is_dir():
        candidates.extend(
            windows_users.glob("*/.codex/skills/.system/skill-creator/scripts/quick_validate.py")
        )
    return next((path for path in candidates if path.is_file()), None)


def run(command: list[str]) -> None:
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    if completed.returncode:
        raise RuntimeError(
            f"Command failed ({' '.join(command)}):\n{completed.stdout}\n{completed.stderr}"
        )
    if completed.stdout.strip():
        print(completed.stdout.strip())


def main() -> int:
    scripts = [
        ROOT / "scripts" / "portable_kit.py",
        ROOT / "scripts" / "portable_bundle.py",
        ROOT / "scripts" / "portable_install.py",
        ROOT / "scripts" / "portable_sources.py",
        ROOT / "scripts" / "install.py",
        ROOT / "scripts" / "business_pack.py",
        ROOT / "scripts" / "check_all.py",
        ROOT / "skills" / "skill-stocktake" / "scripts" / "inventory.py",
        ROOT / "agent-graph-runtime" / "artifact_lifecycle.py",
        ROOT / "skills" / "agent-graph-builder" / "scripts" / "graph_contract.py",
        ROOT / "skills" / "continuous-improvement" / "scripts" / "continuous_improvement_graph.py",
        ROOT / "skills" / "research" / "scripts" / "research_graph.py",
        ROOT / "skills" / "project-start" / "scripts" / "project_graph.py",
        ROOT / "skills" / "project-start" / "scripts" / "project_start.py",
        ROOT / "skills" / "project-start" / "scripts" / "project_maintenance.py",
        ROOT / "skills" / "task-delivery" / "scripts" / "task_graph.py",
        ROOT / "skills" / "marketing-work" / "scripts" / "marketing_graph.py",
        ROOT / "skills" / "deployment" / "scripts" / "deployment.py",
    ]
    for script in scripts:
        py_compile.compile(str(script), doraise=True)
    for config in sorted((ROOT / "agents").glob("*.toml")):
        tomllib.loads(config.read_text(encoding="utf-8"))
    dependencies = json.loads(
        (ROOT / "skills" / "agent-graph-builder" / "skill-dependencies.json").read_text(encoding="utf-8")
    )
    if dependencies != {
        "schema_version": 1,
        "required_skills": [
            {
                "name": "skill-creator",
                "phase": "scaffold-and-validate",
                "reason": "Owns generic skill structure, metadata generation, progressive disclosure and base validation.",
            }
        ],
    }:
        raise RuntimeError("Agent Graph Builder must retain its exact skill-creator dependency contract")
    graph = json.loads((ROOT / "skills" / "research" / "graph.json").read_text(encoding="utf-8"))
    if graph.get("schema_version") != 2 or set(graph["nodes"]) != {"work", "verify", "complete"}:
        raise RuntimeError("Research graph node contract changed unexpectedly")
    if graph.get("default_depth") != "auto" or graph["limits"]["fast"]["max_parallel_scouts"] != 0:
        raise RuntimeError("Research fast path must remain native and single-agent by default")
    if graph.get("graph_version") != "2.3.1":
        raise RuntimeError("Research current graph must remain 2.3.1")
    if (
        graph.get("execution_policy", {}).get("default_tier") != "skill-only"
        or graph.get("mcp_policy", {}).get("discovery") != "when-relevant"
    ):
        raise RuntimeError("Research adaptive execution contract changed unexpectedly")
    project_graph = json.loads((ROOT / "skills" / "project-start" / "graph.json").read_text(encoding="utf-8"))
    if set(project_graph["routes"]) != {"bootstrap", "maintenance"}:
        raise RuntimeError("Project Start must expose exactly bootstrap and maintenance routes")
    if project_graph.get("schema_version") != 2 or project_graph.get("default_mode") != "auto":
        raise RuntimeError("Project Start v3 must use schema 2 and auto mode")
    if project_graph.get("graph_version") != "3.5.2":
        raise RuntimeError("Project Start current graph must remain 3.5.2")
    documentation_contract = project_graph.get("documentation_contract", {})
    if "engineering_standard" not in documentation_contract.get("coverage", []):
        raise RuntimeError("Project Start must retain the engineering_standard semantic role")
    if set(documentation_contract.get("engineering_standard_providers", [])) != {
        "coding-standards",
        "project-start:engineering-standard-fallback",
    }:
        raise RuntimeError("Project Start engineering standard provider contract changed")
    if not (
        ROOT / "skills" / "project-start" / "assets" / "templates" / "ENGINEERING.md"
    ).is_file():
        raise RuntimeError("Project Start engineering standard template is missing")
    if project_graph["legacy_v2_bootstrap"]["phases"] != [
        "discovery", "foundation", "planning", "tickets", "execution", "complete"
    ]:
        raise RuntimeError("Project Start compatibility phases changed unexpectedly")
    if set(project_graph["legacy_v2_bootstrap"]["events"]) != {"foundation", "tickets", "completion"}:
        raise RuntimeError("Project Start compatibility events changed unexpectedly")
    for mode in ("bootstrap", "maintenance"):
        route = project_graph["routes"][mode]
        if route.get("entry") != "work" or route.get("terminal") != "complete":
            raise RuntimeError(f"Project Start {mode} entry/terminal changed unexpectedly")
        if set(route["nodes"]) != {"work", "verify", "complete"}:
            raise RuntimeError(f"Project Start {mode} must remain a three-node control graph")
    if project_graph["limits"]["maintenance"]["max_parallel_explorers"] > 2:
        raise RuntimeError("Project Start maintenance explorer bound is too high")
    if (
        project_graph.get("execution_policy", {}).get("default_tier") != "tracked"
        or project_graph.get("work_policy", {}).get("fast_path") != "root-only"
        or project_graph.get("mcp_policy", {}).get("discovery") != "when-relevant"
    ):
        raise RuntimeError("Project Start adaptive execution contract changed unexpectedly")
    verifier_prompt = (ROOT / "agents" / "project_docs_verifier.toml").read_text(encoding="utf-8")
    if "schema_version 1" not in verifier_prompt or "schema_version 3" not in verifier_prompt:
        raise RuntimeError("Project Start verifier must remain dual-compatible with active v2 and new v3 runs")
    if not (ROOT / "skills" / "project-start" / "references" / "legacy-v2-resume.md").is_file():
        raise RuntimeError("Project Start active-v2 resume instructions are missing")
    task_graph = json.loads((ROOT / "skills" / "task-delivery" / "graph.json").read_text(encoding="utf-8"))
    if task_graph.get("schema_version") != 2 or task_graph.get("default_mode") != "full":
        raise RuntimeError("Task Delivery v3 must use schema 2 and full default mode")
    if task_graph.get("graph_version") != "3.11.0":
        raise RuntimeError("Task Delivery current graph must remain 3.11.0")
    if set(task_graph.get("routes", {})) != {"plan", "implement", "full"}:
        raise RuntimeError("Task Delivery must expose plan, implement and full routes")
    for mode in ("plan", "implement", "full"):
        if set(task_graph["routes"][mode]["nodes"]) != {"work", "verify", "complete"}:
            raise RuntimeError(f"Task Delivery {mode} must remain a three-node control graph")
    if set(task_graph.get("profiles", {})) != {"light", "standard", "complex", "critical"}:
        raise RuntimeError("Task Delivery risk profiles changed unexpectedly")
    if (
        any(task_graph["profiles"][profile] != {"plan_reviewers": 0, "result_reviewers": 0}
            for profile in ("light", "standard"))
        or any(task_graph["profiles"][profile] != {"plan_reviewers": 1, "result_reviewers": 1}
               for profile in ("complex", "critical"))
        or "block_reviewer" not in task_graph["optional_agents"]
    ):
        raise RuntimeError("Task Delivery result review must remain risk-triggered")
    limits = task_graph["limits"]
    if "max_agents_per_run" in limits or limits["max_parallel_agents"] > 2:
        raise RuntimeError("Task Delivery agent bounds are too high")
    if (
        task_graph["delegation_policy"].get("default_slice_estimate") != 2
        or task_graph["work_policy"]["budgets"].get("max_agent_starts") is not None
        or task_graph["work_policy"].get("schema_version") != 2
        or limits.get("max_verification_repair_slices") != 1
    ):
        raise RuntimeError("Task Delivery slice and verifier-repair bounds changed unexpectedly")
    if (
        task_graph.get("work_policy", {}).get("fast_path") != "root-only"
        or task_graph.get("work_policy", {})
        .get("budgets", {})
        .get("max_no_new_evidence_iterations")
        != 2
        or task_graph.get("mcp_policy", {}).get("discovery") != "when-relevant"
        or task_graph.get("execution_policy", {}).get("default_tier") != "skill-only"
    ):
        raise RuntimeError("Task Delivery efficiency contract changed unexpectedly")
    if task_graph.get("control_plane_policy") != {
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
        raise RuntimeError("Task Delivery control-plane policy changed unexpectedly")
    if task_graph.get("retirement_policy") != {
        "schema_version": 1,
        "terminal_status": "retired",
        "success": False,
        "authority": "explicit-user",
        "preserve_raw_state": True,
        "artifact_lifecycle": "hold",
    }:
        raise RuntimeError("Task Delivery retirement policy changed unexpectedly")
    if task_graph.get("context_policy") != {
        "checkpoint_schema_version": 1,
        "checkpoint_after": "slice-accept",
        "rehydrate_before": "next-slice",
        "task_checkpoint_after": "explicit-suspend",
        "task_switching": "suspend-without-review",
        "resume_source": "checkpoint-plus-repository",
        "host_compact": "optional",
        "global_hook_required": False,
    }:
        raise RuntimeError("Task Delivery checkpoint policy changed unexpectedly")
    test_policy = task_graph.get("test_policy", {})
    if (
        test_policy.get("packet_schema_version") != 2
        or test_policy.get("check_identity") != "sha256-command-purpose"
        or test_policy.get("deferred_final_checks") != "exact-union-by-check-id"
    ):
        raise RuntimeError("Task Delivery staged-test policy changed unexpectedly")
    if limits.get("max_root_technical_amendments") != 2 or limits.get("max_paths_per_scope_amendment") != 2:
        raise RuntimeError("Task Delivery technical amendment bound changed unexpectedly")
    worker_prompt = (ROOT / "agents" / "task_worker.toml").read_text(encoding="utf-8")
    for required_text in (
        "nearest AGENTS.md",
        "fast slice_check",
        "control concern",
        "code work truly lacks",
        "controller-only mismatch",
        "affected tests",
    ):
        if required_text not in worker_prompt:
            raise RuntimeError(f"Task Delivery worker prompt is missing: {required_text}")
    result_prompt = (ROOT / "agents" / "task_result_reviewer.toml").read_text(encoding="utf-8")
    for required_text in (
        "real repository diff",
        "production path",
        "integration_paths",
        "degraded-control finding",
    ):
        if required_text not in result_prompt:
            raise RuntimeError(f"Task Delivery result reviewer prompt is missing: {required_text}")
    for role in ("task_plan_reviewer", "task_result_reviewer", "task_risk_reviewer"):
        prompt = (ROOT / "agents" / f"{role}.toml").read_text(encoding="utf-8")
        if "spawn descendants" not in prompt or "commit" not in prompt:
            raise RuntimeError(f"Task Delivery role {role} must remain leaf-only and non-committing")
    improvement_root = ROOT / "skills" / "continuous-improvement"
    improvement_graph = json.loads((improvement_root / "graph.json").read_text(encoding="utf-8"))
    if improvement_graph.get("schema_version") != 2 or improvement_graph.get("default_mode") != "full":
        raise RuntimeError("Continuous Improvement v1 must use schema 2 and full default mode")
    if improvement_graph.get("graph_version") != "1.3.0":
        raise RuntimeError("Continuous Improvement current graph must remain 1.3.0")
    if (
        improvement_graph.get("execution_policy", {}).get("default_tier") != "tracked"
        or improvement_graph.get("work_policy", {}).get("fast_path") != "root-only"
        or improvement_graph.get("mcp_policy", {}).get("discovery") != "when-relevant"
    ):
        raise RuntimeError("Continuous Improvement adaptive execution contract changed")
    if set(improvement_graph.get("routes", {})) != {"audit", "full"}:
        raise RuntimeError("Continuous Improvement must expose audit and full routes")
    for mode in ("audit", "full"):
        if set(improvement_graph["routes"][mode]["nodes"]) != {"work", "verify", "complete"}:
            raise RuntimeError(f"Continuous Improvement {mode} must remain a three-node control graph")
    if improvement_graph["limits"].get("max_candidates_per_run") != 1:
        raise RuntimeError("Continuous Improvement must select at most one candidate per run")
    if improvement_graph["delivery_policy"].get("required_skill") != "task-delivery":
        raise RuntimeError("Continuous Improvement must delegate accepted code work to Task Delivery")
    if any(improvement_graph["delivery_policy"].get(key) for key in ("allow_push", "allow_merge", "allow_deploy")):
        raise RuntimeError("Continuous Improvement cannot push, merge or deploy autonomously")
    dependencies = json.loads((improvement_root / "skill-dependencies.json").read_text(encoding="utf-8"))
    required = {item.get("name") for item in dependencies.get("required_skills", [])}
    if dependencies.get("schema_version") != 1 or required != {"task-delivery"}:
        raise RuntimeError("Continuous Improvement must retain its exact Task Delivery dependency")
    improvement_prompt = (ROOT / "agents" / "improvement_verifier.toml").read_text(encoding="utf-8")
    for required_text in ("spawn descendants", "commit", "High or protected risk"):
        if required_text not in improvement_prompt:
            raise RuntimeError(f"Continuous Improvement verifier is missing: {required_text}")
    recovery_root = ROOT / "skills" / "development-recovery"
    if (recovery_root / "graph.json").exists():
        raise RuntimeError("Development Recovery must remain independent of graph runtime")
    recovery_skill = (recovery_root / "SKILL.md").read_text(encoding="utf-8")
    for required in ("first false assumption", "rebuild-from-checkpoint", "repair-forward", "controller protocol", "If the user disabled the graph"):
        if required not in recovery_skill:
            raise RuntimeError(f"Development Recovery contract is missing: {required}")
    graph_skills = {
        graph_path.parent.name for graph_path in (ROOT / "skills").glob("*/graph.json")
    }
    plain_language_skills = sorted(
        graph_skills | {"agent-graph-builder", "development-recovery"}
    )
    english_skills = {"agent-graph-builder", "development-recovery", "research"}
    for skill_name in plain_language_skills:
        skill_text = (ROOT / "skills" / skill_name / "SKILL.md").read_text(encoding="utf-8")
        localized_requirements = (
            "## Plain-language user updates",
            "user's language" if skill_name in english_skills else "языке пользователя",
            "Required order: result → impact → next step."
            if skill_name in english_skills
            else "Обязательный порядок: результат → влияние → следующий шаг.",
            "internal log" if skill_name in english_skills else "журнал контроллера",
            "explain it on first use" if skill_name in english_skills else "при первом упоминании",
            "Technical details:" if skill_name in english_skills else "Технически:",
            "one short paragraph" if skill_name in english_skills else "один короткий абзац",
        )
        for required in localized_requirements:
            if required not in skill_text:
                raise RuntimeError(
                    f"{skill_name} plain-language user update contract is missing: {required}"
                )
    recovery_policy = (ROOT / "policies" / "development-recovery.md").read_text(encoding="utf-8")
    if ("$development-recovery" not in recovery_policy or "regardless of which graph" not in recovery_policy or "controller ceremony" not in recovery_policy):
        raise RuntimeError("Global Development Recovery trigger is missing or graph-coupled")
    discovery_policy = (ROOT / "policies" / "large-codebase-discovery.md").read_text(encoding="utf-8")
    for required in (
        "Do not finalize a plan or specification",
        "Never spawn more than two internal explorers",
        "A third child is permitted only",
        "generic `explorer` and `researcher` roles",
        "A timeout is not completion",
        "compact summary alone",
    ):
        if required not in discovery_policy:
            raise RuntimeError(f"Large-codebase discovery policy is missing: {required}")
    if (ROOT / "skills" / "codebase-discovery").exists():
        raise RuntimeError("Large-codebase discovery must reuse existing roles instead of adding a skill")
    graph_validator = ROOT / "skills" / "agent-graph-builder" / "scripts" / "graph_contract.py"
    for skill in ("continuous-improvement", "project-start", "research", "task-delivery", "marketing-work"):
        command = [
            sys.executable,
            str(graph_validator),
            "validate",
            "--skill-dir",
            str(ROOT / "skills" / skill),
        ]
        command.append("--require-work-policy")
        run(command)
    from business_pack import load_pack
    business_skills = load_pack(ROOT)["managed_skills"]
    agent_skills = load_pack(ROOT, "agent-lifecycle")["managed_skills"]
    model_skills = load_pack(ROOT, "business-model")["managed_skills"]
    marketing_skills = load_pack(ROOT, "marketing-cycle")["managed_skills"]
    interface_skills = load_pack(ROOT, "interface-design")["managed_skills"]
    video_skills = load_pack(ROOT, "video-production")["managed_skills"]
    product_skills = (*business_skills, *agent_skills, *model_skills, *marketing_skills,
                      *interface_skills, *video_skills)
    for skill in dict.fromkeys(product_skills):
        if not (ROOT / "skills" / skill / "SKILL.md").is_file():
            raise RuntimeError(f"Business pack skill is missing: {skill}")
    skill_validator = find_skill_validator()
    if skill_validator:
        from install import SKILLS, OPTIONAL_EXISTING_SKILLS
        for skill in dict.fromkeys((*SKILLS, *OPTIONAL_EXISTING_SKILLS, "dev-policies", *product_skills)):
            run([sys.executable, str(skill_validator), str(ROOT / "skills" / skill)])
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"])
    run([sys.executable, "-m", "unittest", "discover", "-s", "skills/deployment/scripts", "-p", "test_*.py", "-v"])
    run([sys.executable, "-m", "unittest", "skills/research/scripts/test_research_graph.py", "-v"])
    run([sys.executable, "-m", "unittest", "skills/marketing-work/scripts/test_marketing_graph.py", "-v"])
    run([sys.executable, "-m", "unittest", "skills/agent-graph-builder/scripts/test_graph_contract.py", "-v"])
    run([sys.executable, "-m", "unittest", "skills/continuous-improvement/scripts/test_continuous_improvement_graph.py", "-v"])
    run([sys.executable, "skills/project-start/scripts/test_project_start.py"])
    run([sys.executable, "skills/project-start/scripts/test_project_maintenance.py"])
    run([sys.executable, "-m", "unittest", "skills/project-start/scripts/test_project_graph.py", "-v"])
    run([sys.executable, "skills/task-delivery/scripts/test_task_delivery.py"])
    run([sys.executable, "-m", "unittest", "skills/task-delivery/scripts/test_task_graph.py", "-v"])
    run([sys.executable, "-m", "unittest", "discover", "-s", "skills/task-delivery/scripts", "-p", "test_task_restart.py", "-v"])
    # Claude-слой: проекция agents/*.toml -> agents/*.md обязана быть в синхроне.
    run([sys.executable, "scripts/claude_agents_sync.py", "--check"])
    # Бан одностороннего плейсхолдера: формулировка обязана быть двуххостовой.
    # Скоуп — ровно SKILL.md навыков и исправленный reference-файл (не шире).
    placeholder_scope = sorted((ROOT / "skills").glob("*/SKILL.md")) + [
        ROOT / "skills" / "agent-graph-builder" / "references" / "artifact-lifecycle.md"
    ]
    for doc in placeholder_scope:
        if "<CODEX_HOME>" in doc.read_text(encoding="utf-8"):
            raise RuntimeError(f"Односторонний плейсхолдер <CODEX_HOME> в {doc}; нужна двуххостовая формулировка")
    # Advisory-проба: не роняет гейт — иначе Codex-обслуживание репо зависело бы
    # от поведения установленного Claude CLI между релизами.
    claude_cli = shutil.which("claude")
    if claude_cli:
        probe = subprocess.run(
            [claude_cli, "plugin", "validate", "--strict", "."],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        verdict = "passed" if probe.returncode == 0 else "FAILED (advisory, not blocking)"
        print(f"claude plugin validate (advisory): {verdict}")
    print("All workflow checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
