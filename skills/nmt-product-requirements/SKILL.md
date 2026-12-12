---
name: nmt-product-requirements
description: Turn a selected segment, expected customer outcome and value proposition into product requirements or acceptance criteria using AJTBD. Use for a focused feature or a full PRD.
---

# Write product requirements

Use the user's language and established market. Reuse accepted decisions and
relevant authorized sources. Ask only about missing information that could
change the answer. Carry forward unknowns without choosing a market, budget
or business rule for the owner. Follow host and project rules for authority,
review and delegation. Never send private source material to outside services.

## Scope the decision

Use the accepted segment, desired outcome and value from the brief or prior
research. Keep confirmed scope and operating rules separate from assumptions
about customer behavior. If a key decision is missing, cover the independent
parts now. Ask about the decision if needed or label alternatives and what
is pending. Do not assign permission, spend or allowed data loss by inference.

For one feature or a request for a few criteria, give just that scope.
Link each criterion to the starting condition, action, expected visible outcome
and relevant state change. Include failures, retries, permissions and recovery
when they affect the result. Call out any unresolved business rule next to the
affected criterion. No need to open a new discovery process to reuse a brief.

For a full specification, check whether the goal can be reached by
[removing a step](references/canon/Next-Move-Theory/subtraction.md)
or changing an existing solution. Preserve accepted requirements. Compare
alternatives without silently replacing the owner's choice. Map the
[critical chain](references/canon/Advanced-Jobs-To-Be-Done/critical-chain.md)
to value, functionality, failure paths and testable outcomes. Mark the first
observable proof of value. Include exclusions, evidence gaps and
[risk tests](references/canon/Riskiest-Assumption-Test/rat-key-theses.md).
Approval to write a specification does not itself authorize a build.

## When more depth is needed

For a full deliverable, use the [detailed method](references/method.md),
[report template](references/report.md) and [evidence rules](references/PRODUCER-CONTRACT.md).
Keep the summary and applicable supporting detail in one result. Apply the
[readability checks](references/READABILITY-CONTRACT.md) to the full report.
The examples illustrate structure. Adapt them to the requested scope and language.

Use supplied material for a first pass. If deeper research is requested or
needed for a current external claim, verify the relevant public sources,
cite what each supports and show gaps. Deep work can proceed sequentially.
Use the host's available research tools and policy. If a separate investigation
warrants delegation, give each leaf an independent scope, evidence boundaries,
inputs and expected result with `fork_turns="none"` in Codex. Check the
returned evidence. Extra agents are optional. Keep unsupported conclusions
provisional even after a detailed analysis.

Answer in chat unless a saved deliverable is requested or already part of
the task. Use the existing project or task document and the requested format.
Default to Markdown for saved work. Use HTML only on explicit request.
The pinned public canon defines the method. Project evidence establishes
what actually happened. Distinguish observations, interpretations and
hypotheses. Cite the supporting episode or source. A recommendation does
not authorize spending, publishing, contacting anyone or changing a product.

Adapted from [Ivan Zamesin’s NMT skills](https://github.com/zamesin/Next-Move-Theory-Canon-and-Skills/tree/f8e87d10255b48d381ebc7fa65172960eb6d483f),
v0.6.18, [CC BY-NC-SA 4.0](LICENSE). The [upstream instructions](references/upstream-SKILL.md.txt)
are preserved as historical material. Keep attribution and licence. No automatic
updates or telemetry. Use `nmt-update` only for explicit maintenance.
