# Codex Agent Graphs

**Reusable AI workflows for building software, improving business processes, implementing CRM and delivering agents.**

[English](README.md) · [Русский](README.ru.md) · [Installation](docs/INSTALLATION.md) · [Documentation](docs/README.md) · [Changelog](docs/CHANGELOG.md)

[![Business](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FArtemArzi%2Fcodex-agent-graphs%2Fmain%2Fproducts%2Fbusiness-automation%2Fpack.json&query=%24.version&label=Business&color=2563eb)](products/business-automation/README.md)
[![CRM](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FArtemArzi%2Fcodex-agent-graphs%2Fmain%2Fproducts%2Fcrm-business-pack%2Fpack.json&query=%24.version&label=CRM&color=0891b2)](products/crm-business-pack/README.md)
[![Agents](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FArtemArzi%2Fcodex-agent-graphs%2Fmain%2Fproducts%2Fagent-lifecycle%2Fpack.json&query=%24.version&label=Agents&color=7c3aed)](products/agent-lifecycle/README.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)](docs/INSTALLATION.md)
[![Latest commit](https://img.shields.io/github/last-commit/ArtemArzi/codex-agent-graphs/main)](https://github.com/ArtemArzi/codex-agent-graphs/commits/main/)

Bring a real task, choose the matching entrypoint, and let the agent work from
context through implementation and verification. The same repository connects
business goals, software delivery, CRM configuration and the agent lifecycle.
Start at the stage you need and preserve decisions already made in the project.

Built for **Codex CLI and Codex Desktop**, with an explicit **native Claude Code installer** and a separate **Claude Code plugin**
distribution. An independent community project.

## Choose your starting point

| Your task | Start with | What you get |
| --- | --- | --- |
| Lead a business marketing cycle in Russia | [`$marketing-work`](products/marketing-cycle/README.md) | Research, strategy, campaigns, sales handoff, fulfilled orders, lifecycle and evidence-based decisions |
| Prepare a project copy in Codex Cloud | [`$cloud-project-copy`](skills/cloud-project-copy/SKILL.md) | Guided setup that reuses connections, checks the full skill bundle and verifies a new Cloud task |
| Prepare a new or inherited codebase | [`$project-start`](skills/project-start/SKILL.md) | Project context, architecture, engineering guidance and a usable plan |
| Build, fix or release software | [`$task-delivery`](skills/task-delivery/SKILL.md) | A scoped change, appropriate tests, review and handoff; [`$deployment`](skills/deployment/SKILL.md) owns release |
| Understand and improve a business process | [`$business-work`](products/business-automation/README.md) | Current work, a chosen improvement, a future process and checks for adoption |
| Find an opportunity or productize client work | [`$business-work`](products/business-model/README.md) | Connected business model, delivery economics, repeatability and the next evidence-based step |
| Configure Bitrix24 or amoCRM | [`$crm-implementation`](products/crm-business-pack/README.md) | A process translated into CRM configuration, integrations and launch checks |
| Design, verify or hand over an AI agent | [`$agent-project-design`](products/agent-lifecycle/README.md) | Agent behavior, tools, memory where needed, outcome E2E and pilot/handover |
| Investigate a question | [`$research`](skills/research/SKILL.md) | A sourced answer with evidence and uncertainty |
| Think through an unclear product or task | [`$grill-me`](skills/grill-me/SKILL.md) | Adaptive question rounds; [`$grill-with-docs`](skills/grill-with-docs/SKILL.md) also preserves agreed domain terms and decisions |
| Find useful architecture improvements | [`$improve-codebase-architecture`](skills/improve-codebase-architecture/SKILL.md) | Evidence-backed candidates and tradeoffs before a scoped implementation |
| Build or audit a public website | [`$website-standards`](skills/website-standards/SKILL.md) | Technical quality, SEO, measurement and reliable lead intake through existing delivery owners |
| Maintain a running product | [`$product-care`](skills/product-care/SKILL.md) | An observed problem, a useful next action or a reason to leave things as they are |

## One repository, complementary packs

| Area | Contents | Installation |
| --- | --- | --- |
| **[Marketing Cycle](products/marketing-cycle/README.md)** | 5 skills linking marketing decisions and service delivery; Russian market, existing specialist and company owners | `--skills-only --pack marketing-cycle` |
| **[Video Production](products/video-production/README.md)** | Four skills for planning, repurposing and reviewing video with existing tools | `--skills-only --pack video-production` |
| **Engineering workflows** | Project Start, Research, Task Delivery, Software Factory, Deployment, Product Care and supporting skills | Default installer; `--skills-only` preserves host settings |
| **[Business Automation](products/business-automation/README.md)** | 12 skills: customer research preparation, business workflow, hypothesis checks, NMT methods and recent external signals | `--skills-only --pack business-automation` |
| **[Business Model](products/business-model/README.md)** | Shared business-work entry and 3 skills: model design, delivery economics and process productization; Russian market by default | `--skills-only --pack business-model` |
| **[CRM Business Pack](products/crm-business-pack/README.md)** | One skill with Bitrix24/amoCRM references for design, integrations, launch and support | Published sources; not registered in the installer yet |
| **[Agent Lifecycle](products/agent-lifecycle/README.md)** | 4 skills: project design, memory lifecycle, outcome E2E and commercial delivery | `--skills-only --pack agent-lifecycle` |

Skill sources live once in `skills/`. Product folders contain manifests,
provenance and validation. Packs reuse existing capabilities when available;
installing one pack does **not** install every companion or every other pack.

## How the work connects

```mermaid
flowchart TD
    B["Business: understand the work and choose an improvement"] --> C["CRM: configure the agreed process"]
    B --> A["Agents: define behavior, tools and outcome checks"]
    B --> P["Project Start: establish the project foundation"]
    C -->|Custom code needed| T["Task Delivery: implement and verify"]
    A --> T
    P --> T
    T --> D["Deployment: release and check the target"]
    C --> R["Product Care: observe real use and outcomes"]
    D --> R
    R -->|Evidence for the next change| B
```

These are conditional routes. A CRM setting can stay inside the CRM workflow;
a small code fix can start directly in Task Delivery. **Software Factory** adds
isolated sequential or parallel work when the dependencies justify it.
**Research** supports any stage that needs evidence.

For example, a service company loses inbound enquiries. Business Work identifies
where the handoff breaks; the CRM pack designs the relevant fields and rules.
If a custom connector is needed, Task Delivery implements it and Deployment
releases it. An agent is added only if the process needs model decisions.
Product Care then checks whether people use the change and what actually improved.

## Quick start

Requirements: **Git, Python 3.11+, and Codex CLI or Codex Desktop**.

```bash
git clone https://github.com/ArtemArzi/codex-agent-graphs.git
cd codex-agent-graphs

# Preview the engineering skills update for one CLI/WSL home.
python3 scripts/install.py plan --skills-only --wsl
python3 scripts/install.py install --skills-only --wsl
python3 scripts/install.py verify --skills-only --wsl
```

This installs the engineering skills and shared runtime while preserving models,
profiles, roles, policies and credentials. On a fresh host, read the
[full setup instructions](docs/INSTALLATION.md) if you also need the supplied
agent roles and global policies.

Business and agent packs are selected separately. For example, preview the
business pack for your CLI home:

```bash
python3 scripts/install.py plan --skills-only --pack business-automation --wsl
```

Review the selected root, then use the same arguments with `install` and
`verify`. Use `--pack agent-lifecycle` for the agent pack. For both configured
WSL/Desktop environments use `--all`; shared-pack roots must be unambiguous.
[Target paths, shared roots, updates and Claude Code](docs/INSTALLATION.md).

Open a new session after installation. Then try a concrete request:

```text
$project-start Prepare this existing repository. Preserve its architecture and document material gaps.

$business-work Map how this company handles enquiries and propose one measurable improvement. Analysis only.

$agent-project-design Design a support agent for our current process, including authority boundaries and outcome checks.
```

For CRM, start by asking the agent to read
`skills/crm-implementation/SKILL.md` from your clone.
[CRM usage and installation status](products/crm-business-pack/README.md).

## What makes the workflows useful

- **Project context carries forward.** Plans, decisions and handoffs stay with the project; existing work is preserved.
- **Verification follows the task.** Appropriate tests, live checks and independent review support the relevant requirement.
- **Coordination scales with the work.** Ordinary tasks stay with the root agent; bounded helpers and durable controllers are used when justified.
- **Delivery and results stay distinguishable.** Local checks, live release, provider effects, human acceptance and business outcomes have separate evidence.

The four graph-backed workflows are Project Start, Research, Task Delivery and
Continuous Improvement. Other skills and product packs can work through native
project processes. [Workflow architecture and operating details](docs/WORKFLOWS.md).

## Versions, checks and updates

The badges read the **published pack manifests**; they update when the source
version changes, subject to badge caching. Each pack has its own version.
Graph versions describe execution contracts, rather than a single suite release.
[Changelog and version sources](docs/CHANGELOG.md).

```bash
python3 scripts/check_all.py
git diff --check
```

These checks validate repository structure, controllers, packaging and tests.
Real CRM operation, live-agent E2E, deployment and adoption need project evidence.
Publishing a commit and updating an installed copy are separate operations.

## Explore the repository

| Path | Purpose |
| --- | --- |
| [`skills/`](skills/) | Reusable instructions, references, scripts and graph contracts |
| [`products/`](products/) | Pack manifests, guides, sources and validation |
| [`agents/`](agents/) · [`policies/`](policies/) | Codex roles and managed host policies |
| [`agent-graph-runtime/`](agent-graph-runtime/) | Shared deterministic artifact lifecycle |
| [`scripts/`](scripts/) · [`tests/`](tests/) | Installation, packaging and verification |
| [`docs/`](docs/README.md) | Setup, workflow guides, research and historical task evidence |

Read [AGENTS.md](AGENTS.md) before contributing. Keep changes scoped, preserve
local work, and include reproducible evidence with an issue or pull request.

There is no repository-wide `LICENSE` file. Component notices are recorded in
[Business third-party sources](products/business-automation/THIRD_PARTY.md) and
[Agent third-party sources](products/agent-lifecycle/THIRD_PARTY.md); the Claude
plugin metadata has its own license label. Check the relevant source notices
rather than treating the entire collection as uniformly licensed.

## Website standards and the development pipeline

[Website Standards](skills/website-standards/SKILL.md), [SEO](skills/seo/SKILL.md),
[AI Search Visibility](skills/ai-search-visibility/SKILL.md),
[Interface Clarity](skills/interface-clarity/SKILL.md),
[Web Measurement](skills/web-measurement/SKILL.md) and
[Reliable Leads](skills/reliable-leads/SKILL.md) ship with the engineering skills.
See the [development pipeline](docs/DEVELOPMENT_PIPELINE.ru.md) for usage-first
architecture, code simplicity, testing and release responsibilities.

SEO covers indexing, error pages, editorial work, internal links and relevant
local/external presence. AI Search Visibility covers discovery, factual accuracy
and citations in the selected AI search products, reusing available SEO evidence.
Each skill can be selected independently; neither creates a mandatory two-stage
audit or promises rankings, citations or business results.

Interface Clarity covers text, placement and visual hierarchy for the visitor's
actual question and next action. It distinguishes expert observations from
measured human comprehension and task success, while existing design skills
retain broader visual implementation and review.

## Interface Design Pack

[Interface Design Pack](products/interface-design/README.md) adds one entry for
task flow, content, visual craft and frontend verification, plus a separate
measured-performance skill. It reuses enabled design capabilities on demand and
includes a pinned reference library and a frontend-only demo.

Codex: `python3 scripts/install.py plan --skills-only --pack interface-design --wsl`.
Claude native: `python3 scripts/install_claude.py plan --pack interface-design`.
The existing `cag` plugin also discovers both skills under root `skills/`; choose
native or plugin delivery for this pack. See its README for install/verify,
profile preservation, optional dependencies and activation limits.
