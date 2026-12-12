# Detailed method

Use the sections needed for the requested decision. Interpret field names and
examples in the user's language. Use the files under `canon/` in this directory
for methodology. Source paths with no directory refer to those files by name.
Follow the [entrypoint](../SKILL.md) for scope, permission and handoff.

Use the chosen segment and outcome. When distinct plausible groups require
different behavior, make the difference explicit before making a selection.
For a narrow task apply just the relevant quality checks.

**Sanity-check the segment before building on it** (consuming is not the same as accepting - `segmentation.md §2, §7`; load that file if this check fires):

- **A purchase channel is not a segment.** *"Buys through tenders", "comes via the app store", "inbound vs outbound"* mixes people with different Core Jobs - a reseller and an end customer buying through the same tender want different outcomes and judge success differently.
- **An industry or vertical is not a segment when the Core Jobs and success criteria coincide.** Don't split a B2B base into *logistics / retail / manufacturing* unless the criteria genuinely differ; if they're the same, it is one segment that happens to span industries.
- **Every segment is defined by Core Jobs + success criteria (and their priority order).** If the cut you were handed is demographic, channel-based, or industry-based, either name the causal link from that cut to the Jobs and criteria, or merge it back into one segment.

Preserve the accepted segment. If the grouping masks different goals, propose
a better cut for testing. Focus the specification on the chosen outcomes.
Account for stage, business goal, alternatives, existing product constraints,
operating costs, decision rights and unsupported assumptions.

## S3 - Challenge the build

**This runs before any requirement is written.** Source: `the-algorithm.md §4 Step 1`, `subtraction.md`, `local-vs-global-optimum.md`, `rat-key-theses.md §10`, `value-creation.md §1, §14, §17`. The point is not to talk the user out of building - it is to make sure the build is the **most energy-efficient way to perform the business Job**, because *the planning unit is the value hypothesis, not the feature.*

**Question the inputs taken as given (`PRODUCER-CONTRACT.md §3`).** The challenge is also where the segment + value + business goal handed to you are assessed for evidence while accepted decisions remain constraints. Before laddering, ask: *is the Job / segment / value I was handed the customer's real one, or the team's projection of it?* A build that is internally perfect but aimed at a Job the customer doesn't actually have is the most expensive failure - surface that doubt here, and feed it into the four moves below.

Run these four moves (hold the result in context):

1. **Ladder the business goal up (5 Whys).** *Why build this? → in order to do what? →* climb 3–5 levels (feature → conversion → sales → margin → the strategic goal). Name the **real business Job** the build is meant to serve. The thing handed to you is frequently a mis-set goal; analyzing *how* to hit a mis-set goal is the most expensive early waste (`the-algorithm.md` Step 1).
2. **Subtraction-first.** Ask the one question as an internal design check: *"What can we **remove** from this product / segment / chain / assumption-stack that would produce a comparable or larger effect for less cost?"* Hold the invisible-product asymptote: *"What would it look like for the customer to reach this outcome with no product to interact with at all?"* (`subtraction.md §2–§3`).
3. **Local-vs-global check.** Is the proposed build an **additive local-optimum** move (improve the current product/segment/model - low risk, capped return) when a **global-optimum** move (move-up-a-level, change segment, change business model, capture Previous/Next Job) would return multiplicatively more? Name the choice explicitly; don't drift into local by default (`local-vs-global-optimum.md`).
4. **Generate the more-effective ways.** Walk the value-creation mechanics over the segment's Job Graph and generate **2–4 alternatives** to building the thing as specified - each one a concrete way to perform the business Job *more energy-efficiently*. Lead with the two dominant mechanics (**move up a level**, **kill a Job**) and the cheapest-probe forms (concierge, no-code, done-for-you, partner, capture the Previous Job, "do nothing"). For each alternative state: the **mechanic**, **what it removes/adds**, **cost-to-build vs. the original**, a **unit-economics-direction** sanity check (does the value convert to margin?), and the **riskiest assumption** it carries (RAT drop-it: which alternative removes risk rather than adding it).

Keep the accepted build subject. Offer alternatives with evidence and cost
when they matter. If the subject is undecided, label the recommendation
and explain what would establish it. Do not invent a human decision.

**The challenge verdict is "validate first, then build" - never "build now" (`PRODUCER-CONTRACT.md §4`).** Picking a build subject is *not* a green light to start engineering. By the methodology, the next step after locking the subject is to validate its riskiest assumption cheaply - interviews, a fake door, a concierge run - *before* committing build time; the MVP is a probe, not the product. If the run prints any GO-style verdict on the build decision, write it as **`GO (to validation)`**, never bare `GO`, and gloss it once: *"worth building toward - but the next move is to validate the riskiest assumption in the field, not to start the build."* Layer 1's *"single riskiest thing to validate BEFORE building"* and the validation-debt line carry this through to the reader.

> Keep this proportionate. For a small, well-validated feature on a working product the challenge may be one paragraph that confirms the build; for a from-scratch product it is the highest-leverage step in the run. Do not manufacture alternatives for symmetry - if the specified build genuinely is the most efficient way, say so and move on.

---

## S4 - Requirements and failure paths

Use the accepted outcome to identify features, the moment of value,
expected state changes, verification and critical failure paths.
### 4.0 The Critical Chain of Jobs per Core Job - consume from upstream, build only when absent
- **With an existing value proposition:** the §11 implementation spec already carries the **Critical Chain of Jobs & Aha placement** - **consume it, don't rebuild it.** Extend it only with what the PRD needs on top: the **shape** of each chain segment (AND-parallel / OR-alternative / conditional) and the **break sites** (hand-offs, cycles, slowest link, external-interruption points). If the S3 challenge changed the build subject, re-anchor the inherited chain on the new subject instead of starting over.
- **Without a prior chain:** construct the **Critical Chain of Jobs** from scratch per selected Core Job - the sequence of Micro Jobs that must all complete for the Big Job to land (`critical-chain.md §1–§2`) - with shapes, break sites, the **Aha-Moment position** and how far left it can be shifted.

Either way, this chain is the substrate for both functionality (Layer 3 §3) and edge cases (Layer 3 §4), and is rendered as the Critical Chain of Jobs diagram in Layer 3 §3.

## Deep research

Apply the [source and retry checks](PRODUCER-CONTRACT.md#6-deep-mode-evidence-checks)
to each applicable question. These limits cover the whole investigation,
including retries. They do not require parallel agents.

- **PARITY.** Refresh missing or stale competitor comparisons from local-market
  sites and reviews, at most 8 fetches. Preserve current verified comparisons.
  Identify what existing alternatives cover poorly.
- **EDGE.** Mine review evidence for failures and recovery cases at each
  vulnerable step of the critical chain, at most 8 fetches separately.
  Link each observed failure to evidence and distinguish proposed cases.
- Check distinct-source coverage and unresolved claims separately for PARITY
  and EDGE. A good parity comparison cannot substantiate an edge case.

Adapted from [Ivan Zamesin’s NMT skills](https://github.com/zamesin/Next-Move-Theory-Canon-and-Skills/tree/f8e87d10255b48d381ebc7fa65172960eb6d483f),
v0.6.18, [CC BY-NC-SA 4.0](../LICENSE). The [upstream instructions](upstream-SKILL.md.txt)
are preserved as historical material. Keep attribution and licence. No automatic
updates or telemetry. Use `nmt-update` only for explicit maintenance.
