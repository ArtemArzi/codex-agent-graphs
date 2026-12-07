# Define the capability

Use this attention map for the affected process, not a compulsory interview.
Reuse existing requirements and decisions. Label proposals and unknowns.

| Decision | Make it observable |
| --- | --- |
| Process and value | Who does what today; trigger, frequency, current time/cost/error and intended improvement |
| User and owner | Who requests, who approves, who owns data and who handles exceptions |
| Task boundary | Inputs, outputs, supported language/channel, exclusions and stop/handoff conditions |
| Decision boundary | Model interprets or proposes; deterministic code owns critical constraints and effects |
| Authority | Allowed reads, writes, recipients and identities; required consent; forbidden attempts |
| State | Business system of record, conversation state, durable preferences, knowledge and instructions |
| Tools | Preconditions, typed inputs, target identity, output meaning and verification source |
| Failure | No result, invalid input, denial, dependency failure, unknown outcome and bounded recovery |
| Quality | Allowed terminal states, critical failures, real-model scenarios, independent outcomes |
| Operation | Workload, latency/cost budget, observability, operator, restart and release recovery |

For each key promise, describe at least one meaningful way to observe success
and a relevant failure or boundary. Select scenarios that cover the relevant contract. A documented capability is not an implemented one.

Model-held history and summaries are context, not a second independently mutable
business database. A client's preference is not permission to take an action.
Entity IDs identify targets; server-side ownership establishes authorization.

For a research agent, the result may be a sourced artifact. For a CRM agent,
it may be a correct entity and fields. For a background agent, a legitimate
no-op may be the right result. Define failure severity and handoff rather than
forcing every run to make a write.

Use profiles only for relevant differences: RAG/source grounding; sales/CRM
identity and agreements; booking/resources and confirmation; support/policy and
handoff; research/source coverage; developer/artifact behavior; background/admission
and budgets; multi-agent/ownership and joins. Ordinary UI/database engineering
remains with its existing owner.

## Model judgment and deterministic checks

Use the model to interpret inputs, make judgments within its authority, and
compose natural replies. Use deterministic steps for fixed workflows and
objectively checkable rules. Check authorization and required confirmation before
executing an action. Validate applicable business values against authoritative
sources. Verify saved state and delivery when the contract requires them.

On failure, start with the actual input sent to the model, including instructions,
retrieved context and tool results when present. Trace its decision, application
checks, action, saved state and delivered result to find the first mismatch.
Fix missing or wrong context at its source or in how it is assembled. If the
model errs with correct context, adjust its instructions, configuration or
selection. If an application check or integration causes the mismatch, fix it
at that layer.

Use fixed model outputs to isolate application handling. Base conclusions about
model behavior on real-model runs within the authorized budget. Evaluate freely
generated text by meaning. If the contract requires pass-through, verify that
the recipient receives the designated text unchanged.

Before adding a check that blocks or rewrites user-facing text, name the
objective requirement it enforces and test varied valid and invalid cases.
Keep case-specific semantic rewrites out of shared runtime code. If a change
affects a core shared by several businesses, verify the affected behavior in
a second business configuration.
