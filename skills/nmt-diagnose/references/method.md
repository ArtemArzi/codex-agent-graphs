# Detailed method

Use the sections needed for the requested decision. Interpret field names and
examples in the user's language. Use the files under `canon/` in this directory
for methodology. Source paths with no directory refer to those files by name.
Follow the [entrypoint](../SKILL.md) for scope, permission and handoff.

## The diagnostic model - the chain, the symptom map, the growth lens

The chain to profit (`the-algorithm.md §2` / `nmt §4`) - **sequential up to value, then three parallel conditions, then convergence:**

```
Market with money
  → Segment + Job            (one entity: similar Core Jobs + similar success criteria)
  → Added Value              (noticeable vs. the current way - the Aha)
  → ┌─ Unit economics        (positive per-unit math)
    ├─ Demand & acquisition  (reachable at target CAC + lead quality)
    └─ Scale incl. service   (no quality decay)
  → Conversion + Retention + Repeat
  → Target Profit
```

**Diagnostic rule: walk top-down, but sweep the whole chain - don't stop at the first broken node.** Each node inherits the quality of the node above it, so the *highest* broken node is the binding constraint (act on it first). But surface **every** weak node, traced to its upstream cause - the user asked for all of them, not just the headline.

**Symptom → usual real cause (downstream symptoms point upstream):**

| Reported symptom | Usual real constraint (upstream-first) | On the chain |
|---|---|---|
| Low / falling conversion | Wrong Segment+Job, or value doesn't beat alternatives | Segment+Job / Value |
| High / rising CAC | Wrong segment, or value not noticeable | Segment+Job / Value / Demand |
| High churn, low satisfaction | Value below the success-criteria threshold; or wrong segment retained | Value / Segment+Job |
| Low activation | Aha Moment too late or absent on the Critical Chain of Jobs | Value / activation |
| Revenue flat despite usage | Monetization / unit economics; value captured by the wrong tier | Unit economics |
| "Busy but not growing" | No focus (effort on non-binding nodes); or local optimum when a global move is needed | Focus / local-vs-global |
| "Don't know our best customers" | Segment not defined by Jobs (ABCDX never run) | Segment+Job |
| "Idea, no customers yet" | Not a constraint problem - discovery | → route to `$nmt-market-research` |

**The growth-points lens** (`the-algorithm §6`): the real value usually sits **outside** the current Core Jobs - in the Previous and Next Jobs, the Big Jobs (climb a level), an adjacent segment's Small Jobs, emotional/Orientation Jobs, kill-a-Job moves, and Critical Chain of Jobs repairs. Sweep for these, not only for what's broken.

**"Only we can find it" - the methodology's unique lens.** Flag prominently the findings a builder wouldn't see alone: a wrong segmentation cut (demographics mistaken for a segment), value below the success-criteria threshold, a Fake Job (future-intent no one paid for), a Previous/Next-Job growth move, a kill-a-Job opportunity, a symptom whose cause is two nodes upstream. These are the skill's reason to exist.

**"I don't know" is a diagnosis, not a gap.** If the user can't say whether new users hit the Aha, or who their A-segment is, the constraint is often *no instrumentation / no segment definition* → the move is to go measure or research (run AJTBD customer interviews per the canon interview guide, or ABCDX the paying base).

---

## The flow

Start with context already in the request and relevant authorized project
sources. Reuse the market, audience, observed metrics and accepted decisions.
Ask only about gaps that would materially change the localization or ranking.
When a gap cannot be closed now, qualify the finding and give the next
evidence-gathering step. Keep the first substantive answer useful.

### 1 - Check that the proposed task serves the stated goal
Trace an untested feature, initiative or metric to the result it should serve. Treat accepted requirements as constraints.
- Use available evidence to trace *"In order to do what?"* as far as it changes the decision - from feature/metric to the bigger business result it really serves: conversion, sales, margin, profit, the strategic goal (in the method, climbing their **business-Job graph**).
- **At each level up, look for a better move** - a more interesting or lower-effort way to hit that bigger result than the task they came in with. The real next move often sits one or two levels above the stated task.
- **Tune vs. bigger bet:** open to changing segment / business model / market (a bigger bet - usually a founder / C-level call), or improving the current product (tuning what you have)? The two run in parallel, not as opposites.

Artifact: the original task confirmed as worth pursuing, **or** a reframed higher-level goal (with the climb that justifies it) + the alternatives cut. Everything downstream is diagnosed against the *right* goal.

### 2 - Context + current initiatives
- **Stage / PMF:** idea (PMF 0) · early, few payers · paying base, weak PMF · strong PMF, scaling. The master branch - PMF 0 routes mostly to `$nmt-market-research`; a live product opens the ABCDX path.
- Product in one line + the Core Job hypothesis (what people hire it for).
- B2C / B2B.
- **Current initiatives / roadmap:** *"What are you doing or planning right now about this - features, bets, experiments?"* Capture everything; each becomes a target for the RAT pass (every initiative is a stack of assumptions - extract and flag the riskiest). Skip if none.

### 3 - Sweep the chain (adaptive - risks and growth points together)
Walk down the chain, checking the evidence at each node and asking only about consequential gaps; don't stop at the first broken one:
- **Market:** real money in this Job, or a tiny segment? (size · frequency)
- **Segment+Job:** do you know your A-segment by their Jobs (ABCDX run)? who pays and why? *"why do they stay?"*
- **Value:** what do you do noticeably better than the current way - do customers feel it (the Aha)? satisfaction level?
- **Unit economics:** does one customer's margin work (price − cost to serve)?
- **Demand & acquisition:** reachable at acceptable CAC? do they understand the value (activating knowledge)?
- **Activation:** do new users reach the Aha Moment - what % and how fast?
- **Retention / repeat:** churn, repeat rate, where the Critical Chain of Jobs breaks.

In the same sweep, probe for **growth points**: *"what in the current process do customers hate or always put off?"* (kill a Job) · *"what do they do right before / right after they use you, for the same higher goal?"* (Previous/Next Job) · *"what else do your best customers ask for?"* (adjacent Small Jobs).

### 4 - Localize, then rank (everything, then focus)
Map **all** weak nodes and **all** growth points the sweep surfaced. Trace each downstream symptom to its upstream cause. Mark the **highest broken node** as "tackle first" (if two tie, the more upstream dominates); confirm the node above it is healthy. Keep the full list - focus is the recommendation on top, never a filter that drops findings.

---

## Output

### Chat (always) - lead with the one move, then the ranked inventory

**Default is short. Lead with the single first move, then a tight, capped list - not a wall.** Open with the headline (1–3), then show the rest, capped. Depth is opt-in.

**Label every claim, and scale your confidence to what you were actually given.**
- **Three statuses, on every finding.** **Backed** - a number, quote, or file you showed me (cite which). **Derived** - it follows from what you told me (say from what). **My hypothesis** - the method's guess, marked as such. A number a person *said* ("60–70% of deals go through tenders") is **that person's opinion, not a measured figure** - label it that way and never repeat it back as a market fact. Anything the method invented that appears in none of your inputs stays in a separate **"hypotheses to check"** line, never inside a finding stated as fact.
- **Thin input, loud warning.** If there are no metrics, no customer data, and no files - just a description - open with one line: *"Thin input: no metrics or customer research here, so everything below is a hypothesis and the numbers are ranges, not points."* Give ranges instead of point numbers, and close with **the top 3 things that would most raise accuracy** (e.g., 5 interviews with churned payers · activation by weekly cohort · margin per customer). The more real input, the fewer hedges - confidence is computed from the input, not asserted.

1. **The goal, checked** - the task confirmed, or a reframed higher-leverage goal with the climb that justifies it (*"you asked how to lift X; the bigger result it really serves is Y, and that's the better thing to move"*).
2. **Tackle this first** - the single highest-leverage move and why, in one or two sentences.
3. **The cheapest way to check it** - every finding is a hypothesis; the one cheap test to run before committing. Then the route: the skill that does this first move + the exact next action if further work is wanted. See the routing table.

Then, the fuller picture - **capped and ranked, not a dump:**

4. **Top risks** - the top 3 weak spots, each traced to its real upstream cause (not the symptom), binding one first. Any others: one line each.
5. **Top growth moves** - the top 3 ways to grow, plain-first, one line each; any others as a single line. The moves, in plain terms (term in parentheses):
   - **remove a step they hate** - make an unwanted task disappear for the whole group, for good (**kill a Job**)
   - **grab what they do right before or after you** - own the must-do task just ahead of or just behind the one you already do (**Previous / Next Job**)
   - **do the bigger task for them** - make the bigger task the thing your product fully does, so a layer of small steps vanishes (**move up a level**)
   - **serve a nearby group you're ignoring** - a sibling task right beside what you do, for a group next door (**adjacent Small Jobs**)
   - **nail a need everyone handles badly** - a concrete bar the whole market underserves today (**underserved success criteria**)
6. **Risky assumptions in what you're already doing** - one row per current initiative: *what you're doing · what it quietly assumes · the assumption that sinks it if wrong · cheapest way to check.* (Omit if none described.)

**The one move + its cheapest check are the deliverable; the inventory is there if they want it.** Mark the **findings only this method surfaces** (§ the growth lens) so they don't get lost - they're the point.

| First-move finding | Route | Handoff line |
|---|---|---|
| No paying customers yet / don't know the segment (PMF 0) | `$nmt-market-research` → then `$nmt-craft-value-proposition` | *"The constraint is discovery, not your funnel. Run `$nmt-market-research` to find and score the paying segments first."* |
| Segment unknown on a live base (ABCDX never run) | ABCDX (lightweight inline triage → run it properly), then back here or `$nmt-craft-value-proposition` | *"Run ABCDX on your paying base to find your A-segment - the rest depends on knowing who's profitable."* |
| Value weak / not noticeable / no differentiation | `$nmt-craft-value-proposition` | *"The constraint is value, not acquisition. Run `$nmt-craft-value-proposition` on your A-segment."* |
| Job/segment hypotheses unproven in the field | run AJTBD customer interviews (canon interview guide) · `$nmt-chat` to design the study | *"You're reasoning on unvalidated Jobs. Go run AJTBD interviews with past-payers - `$nmt-chat` can help you design the study."* |
| Know the value, need to build it | `$nmt-product-requirements` | *"The value is clear; the constraint is execution. Run `$nmt-product-requirements`."* |
| Acquisition / message / channel | `$nmt-craft-go-to-market` | *"Value is fine; the constraint is reaching them with the right message. Run `$nmt-craft-go-to-market`."* |
| Methodology question / wants to think it through | `$nmt-chat` | *"Let's think it through - `$nmt-chat`."* |
| Unit economics | Use business-economics when available | Verify contribution per buyer and the evidence behind costs. |

## Deep research

Apply the [source and retry checks](PRODUCER-CONTRACT.md#6-deep-mode-evidence-checks)
to each applicable question. These limits cover the whole investigation,
including retries. They do not require parallel agents.

For a deep diagnostic, bound each open question by the decision at stake.
Check the key causal link against independent observations and look for a
rival explanation. Show how missing customer, operating or financial data
limits the ranking. Do not substitute market anecdotes for product metrics.

Adapted from [Ivan Zamesin’s NMT skills](https://github.com/zamesin/Next-Move-Theory-Canon-and-Skills/tree/f8e87d10255b48d381ebc7fa65172960eb6d483f),
v0.6.18, [CC BY-NC-SA 4.0](../LICENSE). The [upstream instructions](upstream-SKILL.md.txt)
are preserved as historical material. Keep attribution and licence. No automatic
updates or telemetry. Use `nmt-update` only for explicit maintenance.
