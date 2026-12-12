---
name: data-scraper-agent
description: Collect structured data from a public source or build, adapt and verify a recurring collector for websites, APIs or feeds.
metadata:
  origin: community
---

# Data Scraper Agent

Use the requested source, fields, limits and output. Reuse existing decisions.
Ask only about consequential gaps that cannot be resolved from context.
Respect data permissions, source terms, robots.txt, rate limits and the
request budget. Prefer an allowed public API when available. Stop at access
restrictions and report any missing coverage. Keep secrets out of logs,
outputs and version control.

## Choose the requested result

- **One collection.** Fetch the bounded selection, extract and check the
  fields against a sample, handle duplicates and return the requested table
  or file with source, collection time and coverage. Read back saved output.
  No persistent service, history, model or schedule is required.
- **Existing collector or readiness review.** Inspect its fetch and storage
  interfaces, state owner and quality commands. For assessment alone, report
  gaps and a verification plan without changing files or activating services.
- **Monitoring.** Reuse those interfaces and the approved destination.
  Define item identity, what counts as a change and how repeated runs behave.
  For scheduled price checks, simple comparisons can be sufficient. Keep
  model calls off unless explicitly selected. Separate preparation from
  activation and notification delivery.

Distinguish a valid empty result from a failed fetch, invalid response or
partial scan. For persistence, exercise a bounded source-to-store run,
verify saved values, repeat an input and simulate a failed write. Count
existing records separately from failures. Reconcile uncertain writes before
retrying. Use synthetic data and stubs when live access is unavailable or
unauthorized. Label what was actually tested.

## Read only the relevant examples

- [Source adapters](references/sources.md) cover REST, HTML, RSS, pagination
  and browser rendering.
- [Storage and runner](references/storage.md) illustrate a Notion adapter,
  configuration and failure checks. Adapt to the existing project.
- [Optional enrichment](references/enrichment.md) includes the Gemini client
  and batching. Check data transfer permission, provider, model, cost and
  quotas before use. Retain raw items under the approved retry policy on
  failure. Report quota errors without silently switching models or providers.
- [Local feedback](references/feedback.md) applies only to requested retention
  of user decisions. Storage of collected rows grants no such permission.
- [Scheduling](references/schedule.md) requires an authorized cadence and
  destination. Check current account limits and hosting costs, record the
  date and bound retries before activation. [Git publication](references/schedule.md#optional-git-publication)
  requires separate authority for a commit and for remote delivery.

Report observed results, changed paths where applicable, failures and
unknowns to the existing task owner. Local checks and prepared configuration
cannot establish a live scheduled delivery or a guaranteed free allowance.
