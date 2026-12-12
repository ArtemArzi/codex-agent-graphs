---
name: production-audit
description: Assess application release readiness from local evidence; on an explicit security-audit request, run the separate initial, release-focused or deep Security Scan route using available skills and project tools.
metadata:
  origin: community
---

# Production Audit

Use this skill when the user asks whether an application is ready to ship, what
could break in production, or what must be fixed before a launch. This is a
maintainer-safe rewrite of the stale community production-audit idea: it keeps
the useful production-readiness lens and removes unpinned external execution and
third-party data sharing.

## When to Use

Use this for application-wide release readiness, an audit of the running
product or a pre-deployment risk assessment. Establish the intended release,
environment and critical workflows. A checkout, CI result or live URL can
provide evidence after that decision.

For "what did we miss?" about one function, review only that change and its
affected callers. Expand to the whole application when the requested decision
covers the release. Keep the explicit Security Scan route below.

## When Not to Use

- During active implementation when the right lens is line-level secure coding;
  use `security-review` first.
- For pure libraries, templates, docs-only repos, or scaffolds unless the user
  wants packaging/release readiness rather than application readiness.
- When the user asks for a formal compliance audit. This skill is engineering
  triage, not legal, financial, medical, or regulatory certification.
- When the only available evidence is a product idea with no repo, deployment,
  CI, or runtime surface.

## How It Works

Build the audit from local and user-authorized evidence. Do not run unpinned
remote code, upload repository contents to third-party services, or call
external scanners unless the user explicitly approves that specific tool and
data flow.

Use this order:

1. Establish the release surface.
2. Read recent changes and current branch state.
3. Inspect runtime, auth, data, payment, background-job, AI, and deployment
   boundaries that actually exist in the repo.
4. Check CI, tests, migrations, environment documentation, and rollback path.
5. Produce a short ship/block recommendation with specific fixes.

## Scope and applicable evidence

Before checks, read the project quality requirements and known decisions. Identify
which candidate/version, environment and user journeys the requested audit covers.
Ask only about missing information that changes the conclusion and cannot be
found in the project; explain its practical consequence. Respect an explicit
no-questions request, record material unknowns and continue independent checks.
Do not invent load limits, recovery targets or risk acceptance.

For release-level conclusions read [evidence-matrix.md](references/evidence-matrix.md)
and [readiness-profiles.md](references/readiness-profiles.md) for product/stage
selection, actual load, recovery and tool-result interpretation. For a browser
interface, read [web-measurements.md](references/web-measurements.md).
Select applicable risks; a static site need not have payment or tenant tests.
Use permitted local checks and supplied evidence first. Restore drills, load
traffic, notifications and payment tests can mutate systems or incur costs;
perform them only in an authorized environment and scope. Otherwise record the
missing check and its next trigger. An audit request alone does not authorize
repairs, deployment or external actions.

## Security Scan on request

For an explicit security scan/audit, including a Production Audit with security,
read [security-pipeline.md](references/security-pipeline.md) before choosing
tools or depth. It owns three modes: **initial**, **release** (ordinary audit)
and **deep**. An explicit deep request retains that depth. If no mode was named,
select release when a reliable prior audit exists, otherwise initial, and state
the choice. These are audit scopes, not three consecutive scans.

A generic readiness request reviews applicable security evidence and performs
authorized project-required checks; it does not automatically start this broad
scan, a Cloud job or a second full audit. Ordinary secure-development checks and
existing mandatory security gates remain in force. If a required scan lacks
authority or a prerequisite, keep that readiness criterion open.

The security route returns findings, coverage and evidence to this audit.
Production Audit owns the overall readiness conclusion; Deployment retains
release execution. Use the existing task/quality/report owners, with no new
controller, background schedule, tracker or automatic repairs.

## Evidence Checklist

Start with cheap, local signals:

```text
git status --short --branch
git log --oneline --decorate -20
git diff --stat origin/main...HEAD
```

Then inspect the project-specific surface:

- Package scripts, CI workflows, release scripts, Docker files, and deployment
  manifests.
- API routes, webhooks, auth middleware, background workers, cron jobs, and
  database migrations.
- Environment variable documentation and startup checks.
- Observability hooks, error reporting, logs, health checks, and dashboards.
- Rollback, seed, migration, and backfill instructions.
- E2E coverage for the user paths that matter most.

If a deployed URL is in scope, use browser or HTTP checks only within that
authorized target; redirects and related domains do not expand scope automatically.
Use only authorized test identities for credentialed checks.

## Risk Lenses

### Security And Auth

- Are public routes, API routes, and admin routes clearly separated?
- Are auth and authorization enforced server-side?
- Are secrets kept out of client bundles, logs, example output, and checked-in
  files?
- Are rate limits, CSRF protections, CORS policy, and upload validation present
  where the app needs them?
- Does the AI or agent surface defend against prompt injection, tool abuse, and
  untrusted content crossing into privileged actions?

### Data Integrity

- Do migrations run forward cleanly and have a rollback or recovery plan?
- Are destructive migrations, backfills, and data imports staged safely?
- Do database policies, grants, and service-role boundaries match the app's
  tenancy model?
- Are retries idempotent for writes, jobs, and webhook handlers?

### Payments And Webhooks

- Are notifications authenticated using the provider's current documented
  mechanism before accepting state, with object ownership/status checked against
  local expectations? Use a signature where that provider specifies one.
- Is each payment, subscription, or fulfillment webhook idempotent?
- Are replay, duplicate delivery, and out-of-order delivery handled?
- Are test-mode and live-mode credentials separated?

### Operations

- Can the app start from a clean checkout using documented commands?
- Are required environment variables named, validated, and fail-fast?
- Is there a health check that proves dependencies are reachable?
- Are deploy, rollback, and incident-owner paths documented?
- Are logs useful without leaking secrets or personal data?

### User Experience

- Are the launch-critical paths covered on desktop and mobile?
- Are forms usable on mobile without input zoom, layout overlap, or blocked
  submission states?
- Do loading, empty, error, and permission-denied states tell the user what
  happened?
- Is there a support or recovery path when a critical operation fails?

## Readiness decision

Report readiness for the named release and environment in the user's language.
Use one of these conclusions with its reason:
- **Blocked:** an observed defect violates a required release criterion.
- **Not established:** a required criterion lacks applicable evidence. State what
  check is missing and why release readiness cannot yet be claimed; missing
  evidence is not an observed product defect.
- **Ready within checked scope:** required criteria passed for this candidate
  and environment. List remaining nonblocking limits and any actual risk acceptance.

Do not average away a blocker. A small pilot is a separate scope with its own
criteria, not an automatic fallback for failed authorization or data integrity.
An audit conclusion does not authorize deployment, external writes or acceptance
of business risk. Keep an already authorized action distinct from a recommendation.

Avoid a numeric score by default. If explicitly requested, use an agreed rubric
and show this decision and the evidence matrix first; a number cannot override
failed or unverified required criteria. Without a rubric, explain the limitation
instead of inventing weights or a probability of safety.

## Owner-facing output

Lead with the decision, its scope and the most important reason in plain language.
Then show a compact [evidence matrix](references/evidence-matrix.md) for material
criteria. Do not duplicate every minor check in the user-facing summary.

Include:
- What must work and why it matters for this release.
- How it was checked, candidate/environment, result and evidence pointer.
- What remains unverified, the consequence and the next concrete check or fix.
- Which findings are actual blockers versus proposed improvements.

Use the existing project quality document for requirements and the existing
release/task report for observations. Preserve the project's owners of commands,
architecture and decisions. If no record exists, one scoped audit report suffices;
this skill does not require a new graph, checklist database or duplicate spec.

## Anti-patterns

- Treating green CI, a source-code marker or a numeric score as release proof.
- Calling a planned, skipped, blocked or mismatched-version check PASS.
- Copying secret values or raw matching credential lines into reports; use a
  redacted location and finding description instead.
- Running remote scanners, installing tools or uploading source/customer data
  without authorization for the particular tool and data flow.
- Trying extra domains, production writes, failover or restore drills merely
  because an audit checklist mentions them.
- Presenting legal reference checklists as current legal certification.
- Adding mandatory interviews, agents or all risk categories to every audit.

## See also

Use `verification-loop` for faithful command evidence, `security-review` for
focused implementation analysis, `deployment-patterns` for a release procedure,
available `deployment` for project-native prepare/release/resume with the same
quality/evidence owners, and `e2e-testing` for applicable user-path checks.
An audit does not authorize its external actions or create a second release journal.
Select only capabilities needed
by the actual scope; this list is not a mandatory sequence.
