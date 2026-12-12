# Installation and updates

[Repository](../README.md) · [Русский README](../README.ru.md) · [Documentation map](README.md)

For a self-contained personal skills/context bundle in a separate Linux/WSL
Codex home, use the [portable kit guide](PORTABLE-KIT.ru.md). Its source capture,
immutable releases and rollback are separate from updating an existing host below.

Use the installer from a reviewed checkout. **Choose the scope before running
`install`**: the default engineering set, a selected product pack, host routing,
and full host setup are different operations.

## 1. Get the source

Requirements: Git, Python 3.11+ and the target Codex CLI/Desktop installation.
Commands below run from a shell with access to the target paths, typically WSL.

```bash
git clone https://github.com/ArtemArzi/codex-agent-graphs.git
cd codex-agent-graphs
python3 scripts/install.py --help
```

To inspect instructions before installation, ask your agent to read the relevant
`skills/<name>/SKILL.md` from this checkout. That is explicit source use, rather
than proof that the skill is installed or automatically discovered.

## 2. Choose the scope

| Scope | Managed content | Host settings |
| --- | --- | --- |
| `--skills-only` | Engineering skill set and shared artifact runtime | Models, profiles, roles, policies and credentials preserved |
| `--skills-only --pack business-automation` | Only the 12 skills in the business manifest | Preserved; shared modern skill root |
| `--skills-only --pack agent-lifecycle` | Only the 4 skills in the agent manifest | Preserved; shared modern skill root |
| `--skills-only --pack business-model` | Shared business-work and 3 Business Model skills | Preserved; shared modern skill root |
| `--skills-only --pack marketing-cycle` | Only the 5 Marketing Cycle skills; Russian-market methods | Preserved; shared modern skill root |
| `--skills-only --pack video-production` | Four skills for video planning, animation and review | Preserved; shared modern skill root |
| `--storage-only` | Reviewed disk lifecycle file deltas, maintained overlays and the orchestration policy block | Settings, roles, other skill files and plugin availability preserved |
| `--routing-only` | Managed role files, routing block, subagent defaults and usage hint | Previous managed root models upgrade within their family. Manual effort and other settings are preserved |
| No scope flag | Engineering skills/runtime, supplied roles, managed host policies and configuration | Applies the configured root defaults and managed registrations |

The current source of the default skill set is `SKILLS` in
[scripts/install.py](../scripts/install.py). Product membership is owned by
[business pack.json](../products/business-automation/pack.json) and
[agent pack.json](../products/agent-lifecycle/pack.json) and
[Business Model pack.json](../products/business-model/pack.json) and
[Marketing Cycle pack.json](../products/marketing-cycle/pack.json) and
[Video Production pack.json](../products/video-production/pack.json).
**`--all` selects WSL and Desktop environments; it does not select every pack.**

The legacy `playwright-interactive` companion is updated by the default
skills-only installer only where it already exists.

## 3. Select the environment

| Selector | Target |
| --- | --- |
| `--wsl` | CLI/WSL Codex home; defaults to the running user's `~/.codex` |
| `--desktop` | Desktop Codex home, detected when possible |
| `--all` | Both environments; also the default when no selector is provided |
| `--wsl-home PATH` / `--desktop-home PATH` | Explicit Codex home override |

On a machine where the default homes are unsuitable, supply known paths with
**every** `plan`, `install` and `verify` invocation. For example, adapt the
Desktop username to your machine:

```bash
python3 scripts/install.py plan --skills-only --all \
  --wsl-home "$HOME/.codex" \
  --desktop-home /mnt/c/Users/YOUR_NAME/.codex
```

Repeat the same arguments with `install` and `verify` after reviewing the plan.
The default engineering set lives in `<CODEX_HOME>/skills`, with the runtime
beside it. Shared product packs use the modern discovery roots described below.

## 4. Install the engineering workflows

For an existing host whose settings should remain intact:

```bash
python3 scripts/install.py plan --skills-only --wsl
python3 scripts/install.py install --skills-only --wsl
python3 scripts/install.py verify --skills-only --wsl
```

Replace `--wsl` with `--all` to target both configured homes. This mode does not
register missing custom roles or change global policies. If a task requires an
unavailable role, report that gap or use a supported native route.

For **full host setup**, preview the additional configuration changes explicitly:

```bash
python3 scripts/install.py plan --wsl
python3 scripts/install.py install --wsl
python3 scripts/install.py verify --wsl
```

The full mode installs the roles and managed policy/configuration surfaces owned
by this repository. Inspect [model-routing.toml](../policies/model-routing.toml)
before choosing it. Full setup keeps a selected GPT-6.2 Sol or Astra root and its valid effort.
New homes default to Sol.

## 5. Install a product pack

The default engineering installation contains 42 maintained skills. Codex can
select Grilling automatically. Grill Me and Grill with Docs are explicit named
aliases. Improve Codebase Architecture keeps its own selection criteria. Open a new conversation
after installation and check fresh native `skills/list` in each host; matching
files do not prove selection by an existing conversation or use on a real task.

Each pack is selected and verified separately:

```bash
# Business Automation
python3 scripts/install.py plan --skills-only --pack business-automation --all
python3 scripts/install.py install --skills-only --pack business-automation --all
python3 scripts/install.py verify --skills-only --pack business-automation --all

# Agent Lifecycle
python3 scripts/install.py plan --skills-only --pack agent-lifecycle --all
python3 scripts/install.py install --skills-only --pack agent-lifecycle --all
python3 scripts/install.py verify --skills-only --pack agent-lifecycle --all

# Business Model
python3 scripts/install.py plan --skills-only --pack business-model --all
python3 scripts/install.py install --skills-only --pack business-model --all
python3 scripts/install.py verify --skills-only --pack business-model --all

# Marketing Cycle
python3 scripts/install.py plan --skills-only --pack marketing-cycle --all
python3 scripts/install.py install --skills-only --pack marketing-cycle --all
python3 scripts/install.py verify --skills-only --pack marketing-cycle --all

# Video Production
python3 scripts/install.py plan --skills-only --pack video-production --all
python3 scripts/install.py install --skills-only --pack video-production --all
python3 scripts/install.py verify --skills-only --pack video-production --all
```

These examples assume an existing, unambiguous shared modern skill root visible
to both selected environments. The installer considers
`<CODEX_HOME>/.agents/skills` and `<CODEX_HOME parent>/.agents/skills`, preserving
intentional aliases to the same physical directory. It checks known legacy
roots for duplicate names as well.

Business Automation and Business Model share one business-work source. Install
both from the same reviewed checkout; installing an older Business Automation
checkout can replace shared guidance. Business Model rejects target drift before
writing. Inspect differences first. If an existing Business Automation installation
matches a known older source, reconcile that update and use its supported installer
from the selected checkout before installing Business Model. Unknown local edits
must remain preserved; a backup alone does not authorize overwriting them.

For a new single environment without an existing modern root, select `--wsl`
or `--desktop`; the default new root is its `<CODEX_HOME parent>/.agents/skills`.
For a fresh or ambiguous dual-home setup, explicitly select a known shared
physical root with `--skill-root /absolute/path/to/skills`, or configure one
environment at a time. `--business-root` remains a compatible alias. Use the
same root and home selectors throughout plan/install/verify.

The installer does not create discovery aliases or configure a new host's
loader for you. Confirm that your chosen root is visible to the selected hosts.
For the shared layout, confirm native discovery through each environment's
user-level `$HOME/.agents/skills` (Windows USERPROFILE and WSL HOME differ).
A physical copy under `CODEX_HOME/.agents/skills` alone does not establish
Desktop discovery. The [agent pack native-root guide](../products/agent-lifecycle/README.md#native-каталог-каждой-среды)
explains host-specific aliases, conflicts and checks. Avoid installing a second
physical copy of the same declared skill name.

See [Business Automation](../products/business-automation/README.md) and
[Agent Lifecycle](../products/agent-lifecycle/README.md) for their exact
membership, sources, validation and use cases. Referenced companion skills
are not installed automatically.

### CRM status

[CRM Business Pack](../products/crm-business-pack/README.md) is published as
sources. It is **not registered** in the general installer: there is no
supported `--pack crm-business-pack` command. To use it from the clone, ask the
agent to read `skills/crm-implementation/SKILL.md`. A separately installed copy
must follow your host's discovery and duplicate checks. CRM connections,
accounts and permission to change a portal remain separate prerequisites.

## 6. Verify and load the result

`verify` compares the selected installed content against this checkout.
Open a new CLI session or Desktop task to load the updated instructions and
confirm the required names in that session's active catalog.

A successful copy/hash check establishes installed bytes. It does not establish
implicit invocation, a working CRM connection, a live agent, deployment or
business effect. Run the relevant project scenario to establish those results.

## Update an existing installation

1. Preserve local source changes and inspect the target revision before updating
   your checkout. Avoid pulling over unreviewed local work.
2. Read the [changelog](CHANGELOG.md) and the affected pack manifest.
3. Run `plan` for the exact scopes, roots and environments you intend to update.
4. Reconcile unexpected local drift before replacement; inspect duplicate-name
   or source/version conflicts instead of removing another installation blindly.
5. Run `install`, then `verify` with the same arguments. Repeat the installation
   to confirm that the same version produces no further changes.
6. Start a new session and check the relevant task with the installed version.

Default installer backups live under `<CODEX_HOME>/backups/agent-graphs/`.
Shared-pack backups live outside discoverable skills, on the target filesystem;
the command output records their location. Staged writes check source and target
preimages and finish with manifests/hashes. Error rollback restores only owned
writes when the current state still matches; it does not erase concurrent edits.
Agent-pack drift is refused pending explicit reconciliation. Other modes may
replace planned differences with backups; inspect the plan rather than assuming
every mode rejects every kind of drift.

Publishing source on GitHub does not update installed files. There is no
background updater. Keep backups containing private configuration local.

## Selective disk lifecycle update

Use this narrow mode to deliver the reviewed storage fixes to existing skills:

```bash
python3 scripts/install.py plan --storage-only --all
python3 scripts/install.py install --storage-only --all
python3 scripts/install.py verify --storage-only --all
```

Supply the same explicit home overrides when needed. Both homes are checked
before the first target change. Only fixed paths in `policies/storage-files.json`,
exact text overlays in `policies/storage-overlays/manifest.json` and the existing
orchestration managed block are eligible. Unknown source/target drift is a
conflict. Absent skills stay absent; plugin caches, enablement and model settings
are not installation targets. The exact lifecycle overlay preserves existing
Design/remote guidance in Software Factory.

Original files remain outside skill discovery in private recovery capsules.
Before capture the installer syncs intent and every ancestor through the home.
It retains the actual displaced inode, then publishes a complete staged file
with an exclusive hard link. Unknown captured bytes/types and recreated targets
are preserved and reported. Rollback uses the same no-clobber method and an
independent restored copy. Late writes through old file descriptors remain in
the retained inode and cause refusal when detected during readback.

Publication, restoration, backup writes and installer locks use verified open
POSIX directory descriptors. Parent substitution cannot redirect these writes;
changed directory identities reject the update while recovery remains bound to
the original directory. This backend requires Linux/WSL with `/proc/self/fd`;
a native Windows execution backend is not certified.

The target may briefly be absent between capture and publication; readers should
retry during installation. This is not atomic compare-and-swap or isolation from
non-cooperating writers. Unsupported filesystems refuse before target changes;
there is no overwrite fallback. A crash requires reconciliation from the saved
capsule mapping. Repeating an unchanged install creates no backup.

Review manifest pre/postimage hashes when maintaining these fixes; edited source
does not silently become a new approved update. New sessions load the policy;
file readback alone does not prove UI discovery or provider execution. This mode
does not clean existing workspaces or old backups.

## Optional routing and full Desktop synchronization

The routing-only update assigns Astra 6.3 Medium to the 19 ordinary roles and
Astra 6.3 Extra High to the deep reviewer. A released Sol-era deep-review
description is migrated with its registration. Keep each home's manual root
choice and effort separately. To compare usage, start a fresh chat after the
update and check the reported model and effort on actual child tasks. It leaves the separate
OpenRouter far-glm profile in place when all its roles use private profile files.
Review and verify each home with these commands.

```bash
python3 scripts/install.py plan --routing-only --all
python3 scripts/install.py install --routing-only --wsl
python3 scripts/install.py verify --routing-only --wsl
python3 scripts/install.py install --routing-only --desktop
python3 scripts/install.py verify --routing-only --desktop
```

After a successful verified installation the installer records the applied routing policy checksum in `model-routing.applied.sha256` within that Codex home. A later role-only tuning can match that local baseline. Older supported policies use the release hashes in `policies/routing-preimages.json`. Unknown edits or custom role registrations still stop the affected operation. Equivalent Desktop registrations can be read back even after the app rewrites TOML without managed comments.

Full Desktop sync copies the installed roles. If a managed home still has an
older or mixed set, review the routing-only plan and reconcile that home
before full sync. For a new unmanaged home, first review the full install plan
for that home. Full sync requires both sides to use the same management mode.
Check and verify use the same guard. Desktop restore checks staged roles,
guidance and configuration against the retained policy before replacing files.
Use the matching routing backup for a policy rollback.

For the separately intended portable WSL/Desktop configuration snapshot:

```bash
python3 scripts/sync_desktop.py --check
python3 scripts/sync_desktop.py --apply
python3 scripts/sync_desktop.py --verify
```

This is a configuration operation, not a pack update. It preserves valid
per-home root effort and platform-specific settings under its own contract.
Close Desktop before applying a full portable snapshot to avoid app writes.
See [workflow and routing ownership](WORKFLOWS.md).

## Native Claude Code installation

Adapted native skills are a separate supported target, not a Codex home passed
through `--wsl-home`. Use this route when ordinary personal skills are needed,
including preparation for Desktop WSL where plugin availability differs:

```bash
python3 scripts/install_claude.py plan --claude-home ~/.claude \
  --skill-creator /path/to/reviewed/skill-creator
python3 scripts/install_claude.py install --claude-home ~/.claude \
  --skill-creator /path/to/reviewed/skill-creator
python3 scripts/install_claude.py verify --claude-home ~/.claude
```

The default is the maintained engineering set in `install.SKILLS`, its required
skill-creator dependency, the shared runtime and all canonical Claude roles.
This does not install every product pack or every source directory. An explicit
`--skill NAME` selection must be repeated when updating or verifying it.

The supplied skill-creator source is copied with its support files and licence;
Claude does not need a Codex installation at runtime. Supply this source on a
fresh installation. Later verification can use the managed installed dependency.

Inspect the plan before adopting a name that already exists. Unknown or private
drift stops installation; `--adopt research`, for example, authorizes adoption of
that one inspected skill after backup. Future private edits remain conflicts.
The installer never replaces the whole personal skills/agents directories.

Native calls use `/research` or `/task-delivery`, without a plugin prefix.
Generated roles live in `agents/cag/` with `cag-` frontmatter names, avoiding
private generic agents. `agent-graph-runtime/claude-native.json` maps canonical
role IDs to native and plugin aliases. Keep graph artifact IDs and released
state paths unchanged; provider model identity must stay truthful. Existing
Claude model mappings are preserved; previously unmapped roles explicitly
inherit the user's selected Claude model, rather than guessing a GPT equivalent.

The native installer preserves AGENTS.md, settings, permissions, models, auth,
MCP definitions, plugin registry and Codex profiles. It creates no CLAUDE.md.
Do not keep an outdated CAG plugin active alongside a different native source;
choose one delivery channel for the same workflow. Disabling that exact plugin
is a separate local profile decision, not an installer side effect.

Transactions reuse source/target preimage checks, a shared install lock, hash
readback and conflict-preserving rollback. Owned staging is capped at 128 MiB;
native backup history is capped at 256 MiB under `backups/agent-graphs-native`.
Reaching a cap stops admission; unknown or useful backups are not auto-deleted.
Backups are private. Keep their exact ownership and restoration obligation in
the installing task. Plan/verify do not change the target profile.

Claude-context discovery selects its installed/source Claude roots, not default
Codex copies. An explicit legacy root override retains its contract. Capability
inventory reports Claude JSON MCP/plugin/hook/agent metadata without credential
values; a configured server remains a candidate until checked through a safe
live call. Native helper commands work from a project CWD without plugin vars.

Offline checks establish packaging, helper execution, isolation and preservation.
They do not establish actual model behavior or Desktop session discovery. In
Claude 2.1.289, `claude agents --json` lists active/background sessions, not the
configured subagent types, so it cannot validate discovery. Use the documented
recursive personal-agent contract and verify actual selection in a session.

## Claude Code distribution

The repository contains `.claude-plugin/` metadata and uses the shared `skills/`
tree. Codex's Python installer and Claude's marketplace are separate channels.

```bash
claude plugin marketplace add ArtemArzi/codex-agent-graphs
```

Inside a Claude Code session:

```text
/plugin install cag@codex-agent-graphs
/reload-plugins
/cag:research investigate a small question in this scratch repository
```

The skill namespace is `cag`; roles are generated by
`scripts/claude_agents_sync.py` from the canonical Codex role definitions.
The plugin selects the shared skills directory, rather than the Codex installer's
individual `--pack` options. That packaging does not establish that every pack
has been executed successfully in Claude; the Software Factory guide records
its Codex-native validation boundary.

- Reviewer tool restrictions in Claude are not equivalent to a Codex OS
  read-only sandbox; a role with Bash may still write through it.
- Omitting web tools is a tool restriction, rather than a network sandbox.
- Refresh both installation channels before sharing a controller run after a
  graph change. A run pins its graph version and hash.
- Use one active harness per run directory; the state lock rejects concurrent
  operators. Do not restart an active run blindly after an uncertain operation.

To uninstall this plugin, use `/plugin uninstall cag` and
`claude plugin marketplace remove codex-agent-graphs`. Those commands do not
uninstall Codex's independent copies.
## Interface Design Pack on Codex and Claude Code

The [UX pack](../products/interface-design/README.md) owns only interface-design
and interface-performance. It is separate from the maintained engineering skill
selection. Optional visual plugins are resolved from the current host catalog;
installation never enables them or changes profile settings.

```sh
python3 scripts/install.py plan --skills-only --pack interface-design --wsl
python3 scripts/install.py install --skills-only --pack interface-design --wsl
python3 scripts/install.py verify --skills-only --pack interface-design --wsl
python3 scripts/install_claude.py plan --pack interface-design
python3 scripts/install_claude.py install --pack interface-design
python3 scripts/install_claude.py verify --pack interface-design
```

Codex uses its existing WSL/Desktop selectors and shared root rules. Claude
defaults to `<claude-home>/skills`; `--claude-home PATH` selects the profile and
`--skill-root PATH` selects an explicit native discovery root. Pack selection
cannot be combined with engineering `--skill`, `--skill-creator` or `--adopt`.
Drift requires explicit reconciliation; this route has no force overwrite.
Codex skill copies are not treated as Claude duplicates. A duplicate name in the
selected host's known native roots stops the operation before writes.
The same `install_claude.py plan|install|verify --pack ID` route accepts every
shared pack: business-automation, agent-lifecycle, business-model,
marketing-cycle, interface-design and video-production. Pack skills are copied
verbatim without the native adapter header, so Codex wording such as `$skill`
or `request_user_input` maps to `/skill` and an ordinary chat question.

The cag plugin also discovers the pack. Choose plugin or native delivery, since
the native installer does not automatically inventory all enabled plugin caches.
File installation and structural plugin discovery do not prove actual Claude
session activation or real model execution. Existing native-engineering ownership,
roles, runtime, settings and instructions are preserved by pack-only installation.
