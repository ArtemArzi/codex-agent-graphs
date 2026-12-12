---
name: agentic-engineering
description: Define acceptance criteria for agent-assisted engineering, check implementation evidence and verify regressions.
metadata:
  origin: ECC
---

# Agentic Engineering

Use this skill for engineering workflows where AI agents perform most implementation work and humans enforce quality and risk controls.

## Start from the actual project

Read applicable project instructions, the documentation map, the existing task
or accepted plan and the project's quality commands. Preserve settled scope and
reuse still-valid evidence. Choose the smallest useful check for the affected
behavior; the eval-first loop does not require a new benchmark suite for every
small edit. If a check or required tool is unavailable, use a justified local
alternative where possible and record the exact remaining gap.

## Operating Principles

1. Define completion criteria before execution.
2. Split work only when separate checks or independent progress justify it.
3. Measure with evals and regression checks.

## Eval-First Loop

1. Define capability eval and regression eval.
2. Run baseline and capture failure signatures.
3. Execute implementation.
4. Re-run evals and compare deltas.

## Task Decomposition

When splitting work, look for these properties.
- each unit should be independently verifiable
- each unit should have a single dominant risk
- each unit should expose a clear done condition

## Model Routing

Use the host's configured roles and preserve the user's manual root effort.
Default to root execution. Simple engineering gets its configured bounded
result review; whole-plan/result acceptance is reserved for complex engineering
or material risk. Do not select vendors, upgrade models or spawn agents from
this skill's examples. For optional delegation, weigh the benefit of independent
work against handoff cost. Follow the host's rules for required review. When
dispatching, use clean history (`fork_turns="none"` in native Codex) and include
the objective, scope, sources, constraints and acceptance criteria.

## Session Strategy

- Continue session for closely-coupled units.
- Keep the current session and valid acceptance across phase transitions. Start a new session only when requested or necessary, with a durable handoff.
- Compact after milestone completion, not during active debugging.

## Review Focus for AI-Generated Code

Prioritize:
- invariants and edge cases
- error boundaries
- security and auth assumptions
- hidden coupling and rollout risk

Do not waste review cycles on style-only disagreements when automated format/lint already enforce style.

## Cost Discipline

Track per task when observed or useful; mark estimates and unavailable values:
- model
- token estimate
- retries
- wall-clock time
- success/failure

Resolve failed assumptions with new evidence. A failure does not authorize a model change; use configured host escalation rules.

## Return the verified outcome

Report what changed, which checks actually ran and what they established,
remaining uncertainty, and the next responsible step. Save durable facts with
the existing task owner. Local verification, deployment and observed user or
business outcomes are separate claims; report only the layers actually checked.
