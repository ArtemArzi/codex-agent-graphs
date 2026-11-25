# Security Scan within Production Audit

Read when the user explicitly requests a security scan/audit, an ordinary or deep
security audit, or Production Audit including security. This is a separate,
manually invoked route inside the existing audit, not a new graph or scanner.
Ordinary secure coding, affected tests and project-required release gates continue
outside this route. Reuse an existing authorization; do not ask for each local
read/check already within scope. A scan request alone grants no fixes, deployment,
tool installation, account/config changes, paid service use or source upload.

## 1. Bind the subject and select depth

Read the existing task, QUALITY/security policy, architecture, current source and
last audit. Name the candidate (including dirty/generated inputs when relevant),
environment, entrypoints, assets, actors and trust boundaries. Preserve supplied
security guidance; missing business rules remain unknown. Use the existing owner
for the current audit report and future continuation.

| Mode | Select when | Coverage and native research entry |
| --- | --- | --- |
| **initial** / первичный | No reliable prior audit, inherited/new project or incompatible prior coverage | Map the whole in-scope application and its important boundaries. Native `codex-security:security-scan` Standard is the normal research entry; first audit does not itself require Deep. |
| **release** / обычный | A compatible previous audit exists and this is the next release | Review all changes since the last audited candidate, supporting paths/consumers and deployment/config/dependency changes. Retain unresolved old findings and gaps. Use `codex-security:security-diff-scan` for the exact range/patch; current project checks still cover the release criteria. |
| **deep** / углублённый | Explicit deep request, material boundary redesign, unresolved critical questions or justified expanded investigation | Revisit architecture and critical attack paths across the requested scope. Use callable `codex-security:deep-security-scan` within authorized resource limits. Add only separately useful specialist work; do not relabel one Standard pass as a completed Deep scan. |

An unqualified security request selects release with a reliable baseline,
otherwise initial. State the mode and reason before execution. If the user asks
for an ordinary audit but its baseline is missing, perform the authorized initial
assessment and disclose the wider scope; do not invent a clean baseline. Honor
an explicit deep request rather than downgrading because a previous scan passed.
For an explicitly narrow scope, retain it and label the overall coverage partial.

Changed auth/roles/tenant isolation, payments/webhooks, input parsers/uploads,
public interfaces, tool/MCP permissions or deployment trust boundaries widen
investigation of that boundary and its callers. Size/line count alone does not
decide risk. A narrow release diff is insufficient when unchanged supporting code
now becomes reachable. Explain an expansion within the authorized target; a new
target/data flow or material resource/spend increase needs existing authority or
a decision before that dependent action. Preserve independently doable checks.

## 2. Select actual capabilities once

Discover from the current host catalog and project-pinned commands. A skill on
disk, plugin registration or executable name is not proof of a working runner.
Verify required tools through their native setup/preflight without changing
settings. Respect disabled skills/connectors; never enable them as a fallback.
Use exact advertised names, including the namespace that distinguishes the two
`security-scan` skills. Read only selected instructions, not the whole catalog.

| Capability | Assigned job and boundary |
| --- | --- |
| `security-review` and matching framework/security skills | Source/control review and stack-specific checks. Guidance supplements evidence; reading a checklist is not a completed scan. |
| `codex-security:security-scan`, `security-diff-scan`, `deep-security-scan` | Choose one top-level native research workflow for the mode. Its owner controls discovery, validation, workers, artifacts and completion. Do not append Standard + Deep + separate discovery/validation/attack-path phase skills as another audit chain. |
| `codex-security:triage-finding` | Optional assessment of supplied scanner/advisory findings. It uses static evidence, preserves input instances and is not deduplication, runtime validation or new discovery. |
| ECC `security-scan` / AgentShield | Agent configuration, hooks, MCP and permissions when that surface is relevant. The installed skill is oriented to `.claude`; establish actual Codex coverage before claiming it. It is not the application's code audit. No auto-fix, provider analysis or downloaded runner by default. |
| `security-bounty-hunter` | Optional reachability/exploitability lens. Its bounty exclusions must not suppress relevant local, CI, agent or supply-chain risks of this project. |
| `eval-harness`, `agent-outcome-e2e`, project security/E2E tests | Agent/tool permission and data-boundary scenarios when applicable. Outcome success alone does not prove adversarial resistance. |
| Project-pinned secret, dependency, SAST, image/IaC or dynamic tools | Execute their actual configured checks and inspect results. Select one authoritative runner per check/subject; additional tools need a coverage reason. A skill naming Semgrep, OSV, Trivy or a secret scanner does not install them. |
| Cloudflare `security-audit` or Trail of Bits specialists, if enabled and available | Alternative research owner or a bounded independent gap/variant/custom-rule investigation. They are optional capabilities, not new dependencies or a mandatory second full audit. Read their current contracts; preserve their safety and evidence requirements. |

Local and Cloud native scans are alternative execution locations. Do not submit
the same audit to both by default or infer Cloud access from local skill presence.
Missing tools stay explicit. Continue permitted source/other checks, but do not
claim they replace an unavailable required scan or all of deep coverage.

## 3. Run complementary checks and join their evidence

Use three applicable work areas, with a concrete risk/criterion for each:

1. **Rule-based checks:** secrets in current source/history and built outputs as
   relevant; dependency advisories; SAST; built-image and deployment/IaC checks.
   Refresh vulnerability knowledge at the release boundary even if source did
   not change. Record rule/database freshness and offline limits. Inspect raw
   results and completion, not only exit status.
2. **Semantic investigation:** the selected native workflow reads code, intended
   security properties and actual defenses. Let it discover independently of a
   SAST-only worklist, then reconcile results. Follow its canonical workflow,
   supplied threat model and supported artifact contract rather than inventing
   another phase loop or rewriting native reports.
3. **Behavioral security checks:** exercise relevant positive and negative
   principals, object/tenant ownership, privilege changes, sessions, injection,
   SSRF and redirects, file paths/uploads, webhook authenticity/replays/retries,
   concurrency and business-state abuse. For agents include untrusted retrieved
   text/tool results, unauthorized actions and data exfiltration boundaries.
   Choose from actual surfaces, not an unconditional checklist for every app.

Parallel work is optional. Root can execute everything sequentially. Run
independent checks in parallel only when tool contracts, resource limits and
isolated data/outputs permit it. Native Deep already owns its worker lifecycle;
do not multiply it with an outer full-audit fan-out or compete for the same
environment. Under host-policy delegation, admit a leaf only for a useful
independent block, with `agent_type`, `fork_turns="none"`, exact subject,
ownership, exclusions, source inputs and return criteria. Required independent
reviews follow the host risk threshold; deep mode alone mandates no model or
extra host acceptance pair.

Execute target-controlled code/PoCs only in the authorized isolated environment,
without ambient credentials or unapproved network/provider effects, and within
the selected workflow's sandbox contract. A local directory alone is not an
OS-enforced sandbox. Missing safe execution leaves a validation gap; source
tracing may support a finding but cannot be called observed reproduction.

## 4. Reconcile findings, coverage and reuse

For each material surface record what was inspected/exercised, applicable attack
classes, source/environment and remaining questions. A list of filenames read
or an empty finding set is not exhaustive coverage. Retain blocked, deferred,
out-of-scope and not-checked work visibly with its consequence and next trigger.

Keep one project decision per root cause/security boundary, pointing to original
tool records. Retain separate affected instances and independently exploitable
bugs. Do not overwrite native sealed artifacts, fingerprints, statuses or schemas
to merge reports. Cross-tool labels such as `confirmed` need their evidence basis:
source-supported, reproduced or unresolved. Separate impact/severity from confidence;
preserve counterevidence and failed/inconclusive reproduction.

Reuse only evidence whose relevant source, configuration, tool/rules, data,
environment assumptions and policy remain applicable. A commit reference alone
does not establish this. Changes invalidate affected evidence and can widen its
dependency closure, not necessarily every unrelated test. A diff-only report
does not pardon an old unresolved blocker. Rejected claims suppress only the
same disproved claim while its conditions remain unchanged, not the whole surface.

Remediation returns through the authorized Task Delivery scope. Rerun the original
failure/attack path and legitimate behavior after correction, retaining before/
after evidence and checking plausible bypasses. Do not silently auto-apply native
patches or dependency fixes. The standalone `codex-security:verify-fix` is used
only for an explicit verification request; ordinary regression checking does
not implicitly invoke it or its special result contract. Trackers, advisories,
policy edits and hardening proposals likewise need their applicable request.

## 5. Return to Production Audit

Report the selected mode/reason, exact candidate/environment and baseline,
capabilities actually used, coverage/gaps, findings with original evidence,
required checks and outcomes, unresolved prior risks, and the next concrete step.
Use the existing [evidence matrix](evidence-matrix.md), not a second registry.
Record actual elapsed work or provider usage if available; do not invent scan
durations, costs, zero usage or a probability of safety. Required unavailable or
partial work is not PASS. Security depth does not override missing authority.

Apply accepted project release criteria, without inventing severity cutoffs,
deadlines or risk acceptance. A required defect blocks readiness; missing required
evidence leaves it not established. A scoped clean result supports only that
scope. Production Audit owns the combined readiness conclusion and hands the
exact evidence and remaining prerequisites to native Deployment. New code,
artifact or environment changes before activation require affected revalidation;
the scan does not authorize deployment or replace fresh target checks.

## Method sources

This route is independently written for the existing host skills. Useful
principles: Microsoft's [final security review](https://learn.microsoft.com/en-us/azure/security/develop/secure-deploy#conduct-a-final-security-review),
OWASP SAMM's [baseline and deeper testing](https://owaspsamm.org/model/verification/security-testing/),
OpenAI's [independent semantic investigation](https://openai.com/index/why-codex-security-doesnt-include-sast/),
and Cloudflare's [coverage and revalidation](https://github.com/cloudflare/security-audit-skill).
These sources do not enable tools, transfer runtime authority or certify a scan.
