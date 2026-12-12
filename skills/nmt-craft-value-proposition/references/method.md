# Detailed method

Use the sections needed for the requested decision. Interpret field names and
examples in the user's language. Use the files under `canon/` in this directory
for methodology. Source paths with no directory refer to those files by name.
Follow the [entrypoint](../SKILL.md) for scope, permission and handoff.

Use an existing study, the supplied segment and criteria, or a manual brief.
Use prior risk tests when present. Otherwise identify the untested assumptions.
Checkpoints below are substantive checks within the analysis. They do not
introduce compulsory reviews or a demand for user confirmation.

## S1 - Dominant success criteria + anchors  → GATE-1

**Objective.** Extract *all* success criteria from the target segment's Core Jobs, classify each on the six cost dimensions and the eight criteria-priority orders (`value-creation.md §8–§10`), and **rank to the 1–3 dominant criteria that define this segment.** Pull the §11 lead-mechanic shortlist for those criteria.

Procedure:

1. **List every success criterion** across the chosen Core Jobs. Each must have a *direction* (which axis: price / latency / comfort / privacy …) and a *level* (the threshold above which the customer feels value - `job-structure.md §8`). Rewrite adjectives into concrete criteria (*"fast"* → *"car arrives in under 4 minutes"*).
2. **Tag each criterion** by cost dimension (money / time / effort / cognitive load / negative emotion / Tax Jobs) and name the segment's **priority order** (speed-first / price-first / done-for-me-first / no-stress-first / reliability-first / control-first / status-first / privacy-first - or a 2–3 criterion combination).
3. **Rank to the dominant set** - the 1–3 criteria whose priority defines the segment. State *why* these dominate (from the persona's causal criteria), not just that they do.
4. **Map to lead mechanics** using `value-creation.md §11` (e.g. *done-for-me-first* → *Take the Job off the customer*; *no-stress-first* → *Remove negative emotions*). This shortlist seeds - does not cap - S3.
5. **Anchors:** capture the Big-Job ladder (each dominant criterion must ladder up to a Big-Job criterion), the alternatives list, and the segment's triggers.

**Segment-cut guard - run this before you accept the segment, and again before any sub-segment split.** The skill inherits a segment from upstream or from the user; it still has to check the cut, and it must never emit a new or refined segment that fails these three (this mirrors the canon - `segmentation.md §2`, `§7`):

- ▢ **How they buy is not a segment.** *"Buys through tenders," "comes via the marketplace," "enterprise sales"* puts people with completely different Core Jobs in one bucket - a reseller and an end customer sit inside the same tender and want different things. Cut by what they're getting done, not by how the money arrives.
- ▢ **Industry or vertical is not a segment when the Core Jobs and success criteria coincide.** Don't split a B2B segment into *clinics / logistics / manufacturing* unless the criteria and their priority order genuinely differ. Same jobs + same criteria = one segment that happens to span several industries.
- ▢ **Every segment is defined by Core Jobs + success criteria + the priority order over them.** If the cut you were handed is demographic, channel-based, or industry-based, either show the causal link to a different priority order over criteria, or merge it back and say you merged it.

**Output (held in context):** ranked dominant criteria (direction + level) · priority-order label · per-criterion cost dimension · lead-mechanic shortlist · Big-Job ladder · alternatives · the segment-cut guard verdict.

**GATE-1 acceptance criteria** (yes/no, evidence-cited):
- ▢ Criteria are concrete (direction + level), not adjectives.
- ▢ The *dominant* set (1–3) is identified with a causal rationale, not merely listed.
- ▢ Each dominant criterion ladders up to a named Big-Job criterion.
- ▢ Lead mechanics are drawn from the §11 map for this priority order.
- ▢ The segment-cut guard passed - the segment is not defined by purchase channel, by industry alone, or by demographics; any such cut was justified causally or merged.
- ▢ Criteria and alternatives come from the market the user named, not from a US default.
- **Hard checks:** every Core Job is a single `I want to + infinitive`; every external number carries a clickable link; every criterion carries its status (backed / derived / hypothesis) and any respondent-spoken number is labelled as that person's estimate.

## S2 - Job-Graph substrate (Micro + Critical Chain of Jobs)  → GATE-2

**Objective.** Build the surface the mechanics operate over: the Job Graph **one level below** the top 1–2 Core Jobs (the Micro Jobs the person performs in order to perform the Core Job), *and* the Critical Chain of Jobs (the graph projected onto a time axis) with break-points marked. Mechanics apply to a graph, not a Job in isolation.

For each of the top 1–2 Core Jobs (highest importance × frequency), generate the lower-level graph using this prompt:

```
Work according to Advanced Jobs To Be Done methodology.

Describe the Job Graph one level below the Core Job for segment
{SEGMENT_NAME + CAUSAL_CRITERIA} for product {PRODUCT_DESCRIPTION + URL}.

Core Job: {CORE_JOB in canonical When / I want to / in order to form with success criteria}

For every Job one level below the Core Job, output:
- when: { context · trigger · loaded Consideration Activators · negative emotions at State A }
- I want to {expected outcome: verb + noun}
  - success criteria: { concrete, direction + level }
- in order to {how this lower Job serves the Core Job above it}
- Problem(s) [if any] + strength on a 1–10 scale

Output 5–10 lower-level Jobs as a sequence (or parallel branches if the Core Job
has parallel sub-flows). Then project them onto the Critical Chain of Jobs and mark:
breaks · cycles · role hand-offs · time-gaps · Tax Jobs.
```

**Output (held in context):** 5–10 Micro Jobs per Core Job + the Critical Chain of Jobs with break-points flagged. This is the substrate S3 operates on.

**GATE-2 acceptance criteria:**
- ▢ Nodes are real Jobs (verb form), anchored to past performance - not future-tense fantasy (no Fake Jobs).
- ▢ The Critical Chain of Jobs marks at least the break / cycle / hand-off points.
- ▢ Levels are named and product-relative (Rule 20).
- ▢ "For what? / in order to do what?" resolves at every node (`job-graph.md §18`).

## S3 - Value-hypothesis GENERATION (divergence)  → GATE-3

**This is the core of the skill.** Walk the **full value-creation mechanics catalog** in `value-creation-mechanics.md` over `(dominant criteria × Job Graph × competitor weaknesses)` - in Quick mode hit the foundational mechanics; in Deep mode walk the catalog exhaustively, applying every mechanic to every applicable graph node. For each applicable mechanic, ask: *"Where on this graph does this mechanic create the most value against the dominant criteria - and what is the strongest / fastest / cheapest way to deliver it?"*

- **Generate the *way value is created*, concretely** - not an abstract mechanic. An app, a feature, a done-for-you service, an offline space, a flying/field service, a guarantee, a bundle, a marketplace, a concierge, a piece of content. Name the delivery format.
- **Lead with the two dominant mechanics** - *move up a level* and *kill a Job* (`value-creation.md §14`) - and hold the invisible-product North Star (§20): *what would it look like for the customer to reach the outcome with no product to interact with at all?*
- **Push for "fastest / cheapest"** - for each strong hypothesis, name the cheapest delivery that still produces the Aha Moment (concierge, no-code, partial-value slice).
- **Generate broadly** - target **12–20 raw hypotheses**; drop non-applicable mechanics (note them in-context).
- **Tag every hypothesis with where it came from** - a customer or review said it (quote + how many said it), it follows from the inputs, or you invented it. Invented moves are the point of this stage; unlabeled invented moves are the failure. **Kill on the spot anything that contradicts the product's real shape** - a refill or consumable for a single-use device, a warranty on something with no unit to warrant, an in-person branch for a two-person remote team. Such ideas are not "ambitious", they are wrong, and they must never reach the ranking.

Each hypothesis is written in the canonical form:

```
For {target segment} performing {Core Job + dominant criterion},
we close it more efficiently by {mechanic(s)} applied to {specific graph node},
delivered as {concrete product / service shape},
which displaces {alternative} because {its specific weakness}.
Lever: {raise probability / raise outcome / lower cost - which}.
Aha Moment: {the specific positive-prediction-error event}.
```

**Output (held in context):** 12–20 hypotheses in canonical form, each tagged with its mechanic family and the value lever it pulls.

**GATE-3 acceptance criteria:**
- ▢ Each hypothesis is stated as `mechanic × Core Job × criterion × alternative` - **not** "we ship feature X".
- ▢ A positive-prediction-error / Aha Moment is articulable (not signup/login).
- ▢ It operates at Core-Job level or above (not Micro-polish - unless Micro-polish *is* the wedge for this segment).
- ▢ Habit is reused or sidestepped, never fought head-on.
- ▢ It is communicable through a Big-Job criterion.
- ▢ Each hypothesis is tagged **said by customers / derived / invented**, and no invented one is written as customer demand.
- **Hard check:** no hypothesis is a bare feature; each names a mechanic and a specific displaced alternative; nothing survives that contradicts the product's actual shape.

## S4 - Feasibility · Cost · Competitiveness filter + RICE  → GATE-4

**This is the user-requested filter.** For each surviving hypothesis assess three things, then rank.

1. **Build feasibility & cost-to-implement.** What does it actually take to build? Name the cheapest viable path (concierge / no-code / vibe-coding / partner) and the cheapest *probe* that proves value before the build. Flag any hypothesis whose realizability is genuinely uncertain (fusion-class impossible vs merely hard).
2. **Unit-economics fit** (`nmt-key-theses.md §4` as the filter). Does the value convert to margin? Compare cost-to-serve against the segment's **Job budget** and willingness-to-pay; sanity-check the LTV > CAC *direction*. A delightful hypothesis the segment can't profitably be served on is dropped (or flagged as a different-segment move).
3. **Competitiveness** - does it actually beat the competitive set **on the dominant criteria**? Build / extend the **criteria × competitor matrix** across direct (Core-Job), indirect (Big-Job), and turnkey (Big-Job-level) competitors - **the competitors this segment actually uses in the market the user named**, not the US household names. The wedge is an *underserved criteria intersection*, not a single criterion. In Quick mode this is reasoning-grade; in Deep mode it is web-grounded on real reviews - and there **every "covers this poorly" claim carries a count and its sources** (*"9 of 31 reviews, [links]"*). A weakness named by exactly one review is a **single signal**: it goes in the "Single signals - verify before acting" list and may not carry the wedge. One vivid quote is never the segment's main pain.

Then **RICE-rank** the survivors:

- **R (Reach)** - % of the target segment for whom it applies.
- **I (Impact)** - subjective value to one customer.
- **C (Confidence)** - grounded in the nmt-market-research / canon evidence. **A hypothesis nothing in the inputs hints at scores low here by construction** - invention is allowed to win on Impact, never on Confidence.
- **E (Effort)** - cost to build a probe / MVP (lower = better).
- **+1 strategic bonus** if the mechanic is *move up a level* or *kill a Job* (`value-creation.md §14` - the strongest mechanics).
- **+1 defensibility bonus** if it exits direct competition (Previous/Next Job, graph-shift, exclusive value).

**Surface the top 2.** The first is the **primary** value-prop candidate; the second is the **supplementary** - a *distinct* angle (different mechanic family, different sub-segment, different chain placement, or a hedge against a different alternative). The supplementary must NOT be a sub-mechanic of the primary.

**Output (held in context):** the criteria×competitor matrix · per-hypothesis feasibility + cost-to-build + cheapest-probe + unit-econ read · RICE table with bonuses · the top 2 with one-line rationale.

**GATE-4 acceptance criteria:**
- ▢ Competitiveness is grounded in actual competitor evidence (Quick: named competitors + their "covers poorly" criteria; Deep: cited reviews **with counts and links**) - not bare assertion; single-source claims are quarantined, not used as the wedge.
- ▢ Nothing in the top 2 contradicts the product's real shape, and any invented (nobody-asked-for-it) hypothesis in the top 2 is labelled as such with its cheapest test.
- ▢ Cost-to-implement estimated and the cheapest probe named for the top 2.
- ▢ Unit-econ direction is sane (Job budget covers cost-to-serve; LTV > CAC direction stated).
- ▢ Ranking math is shown; the winner beats alternatives on a *dominant* criterion, not a peripheral one.
- ▢ The supplementary is genuinely distinct from the primary.

## S5 - De-risk (RAT cards)  → GATE-5

Per `rat-key-theses.md`: for the chosen **primary** value prop, inventory every assumption across the RAT chain (Market / Segment+Jobs / Value / Unit-economics / Channels) **plus the custom risks specific to this product** (where products actually die). **Path A: start from the action-first RAT in the nmt-market-research result's Section 5** - carry its assumptions forward, update them for the chosen value prop, and add the value-prop-specific risks; don't build a contradicting inventory from scratch. **Without existing risk tests: build the inventory from scratch.** Write each as an evil twin, rank by `(P(wrong) × cost-if-wrong) / cost-to-validate`, surface the **top 3** in the compact 5-line format:

```markdown
### Risky assumption #N: {one-line title}
**Bet:** {what we're assuming, positive form, 1 sentence - segment/price/channel-bound}.
**Risk if wrong:** {evil twin, 1 sentence, in $-terms}.
**Probability × cost:** {H/M/L} × ~${X} - {one-line combined reasoning}.
**Validate by:** {the cheapest falsifying action} ({timeline}). Confirms: {signal}; kills: {signal}.
```

Keep the full inventory + ranking math in-context; the three surfaced cards become §10 of the final file.

**GATE-5 acceptance criteria:**
- ▢ Assumptions are in positive, falsifiable, *concrete* form (segment / price / channel bound - not slogans).
- ▢ At least one **custom** (non-generic, product-specific) risk is present.
- ▢ Each is paired with the cheapest falsifying test (often cheaper than building a probe).
- ▢ Ranked cheapest-and-deadliest first; the Segment+Jobs / Value assumption is near the top.

Compare the leading options against the customer's priorities and evidence.
If the selection is still open, mark the suggested primary and supplementary
propositions as proposals. Ask for a choice only when the next decision needs
the owner's input. Keep the accepted choice when the brief already supplies it.

## Deep research

Apply the [source and retry checks](PRODUCER-CONTRACT.md#6-deep-mode-evidence-checks)
to each applicable question. These limits cover the whole investigation,
including retries. They do not require parallel agents.

- **R, review mining.** At most 12 fetches in about 10 minutes. Cover at
  least four competitors with genuine review sources, or explain why fewer
  were available. Aim for 5–10 short sourced examples per competitor where
  supported. Record the source URLs, distinct review counts, denominator and
  poorly served criteria. Keep isolated signals apart from recurring ones.
- **F, feasibility and competitiveness.** At most 6 fetches. Verify alternatives
  by criterion, build costs, feasibility and per-unit assumptions. Relate the
  evidence to the RICE ranking and two leading options.
- **RAT, validation.** At most 3 fetches. Cross-check cost estimates for
  testing the three riskiest assumptions. Mark unknown costs explicitly.
  Revisit the affected recommendation when a critical check fails.

Adapted from [Ivan Zamesin’s NMT skills](https://github.com/zamesin/Next-Move-Theory-Canon-and-Skills/tree/f8e87d10255b48d381ebc7fa65172960eb6d483f),
v0.6.18, [CC BY-NC-SA 4.0](../LICENSE). The [upstream instructions](upstream-SKILL.md.txt)
are preserved as historical material. Keep attribution and licence. No automatic
updates or telemetry. Use `nmt-update` only for explicit maintenance.
