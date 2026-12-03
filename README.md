# devin-gamedev-harness

English | [Русский](README.ru.md)

Devin CLI configuration harness for Unity gamedev projects.

One repository, three parts:

- **UPM package** (`package.json`, root) — Unity Editor menu `Devin →`
  for per-project configuration. The single entry point.
- **Devin plugin manifest** (`.devin-plugin/plugin.json`) — repo identity
  only; declares no plugin dependencies — installation goes through the
  Unity menu, not through plugin resolution.
- **Catalog** (`catalog.json`) — source of truth for the Configure window:
  plugins, profiles, exclusive choices, MCP servers and permission toggles.

## What's inside

| Plugin | Contents |
|---|---|
| unity-baseline | Always-on rules + skills: C# conventions, unity-cli workflow, project hygiene |
| unity-mcp | Unity MCP workflow skills and docs (Editor bridge server via the menu) |
| unity-knowledge | Deep Unity 6 API knowledge: scripting, physics, UI, animation, input, testing, performance (26 skills, vendored) |
| unity-workflow | Codegen workflows: feature scaffold, NUnit tests, UI Toolkit binding, FSM, SO architecture, game feel, debugging, editor tooling |
| ui-ux | uGUI layout/checklist rules |
| game-patterns | Problem → pattern map: spawn, events, state, UI, DI, anti-patterns |
| netcode-patterns | Multiplayer approaches: topologies, authority, sync, prediction/interpolation, transport, security review checklist |
| process-story | Task lifecycle (story-loop), design docs (design-lite + full design-docs templates), workflow log, session checkpoint/restore |
| process-verify | verify/commit/trace/ai-slop-cleaner skills, reviewer + plan-reviewer agents, mutation checks, visual evidence gates + advisory hooks |
| process-contracts | Multi-layer doc consistency: a rule lives once in a contract source file, derived docs link `contract:Name`, checker + advisory commit gate; configured per project via `.devin/docs-contracts.json` |
| ide-rider | Rider MCP skills: semantic refactoring, IDE-index navigation with a compact `rider_nav.py` helper, debugger, test discovery, Unity profiler + `rider-connect` port sync (needs running Rider with MCP enabled) |
| tools-codenav | Headless C# navigation via CLI code indexes: read-only `codenav_cli.py` wrapper over graphify-csharp / roslyn-nav / code-index / code-cortex-mcp / gortex — no MCP registered; setup + index-health hook |
| harness-guide | /general-guideline + /liveops-guidelines — usage guides generated for the plugins actually enabled in the project |
| harness-test | /harness-test — fixed-task benchmark run in a child `devin -p` session with a resource report (model, tokens, wall time) for A/B plugin on/off comparison |

| Library | Replaces / covers |
|---|---|
| lib-unitask | Task/coroutines → GC-free async |
| lib-prime-tween, lib-dotween | coroutines/lerp → tween engines |
| lib-vcontainer | ad-hoc wiring → DI container with scoping |
| lib-r3 | UniRx → reactive streams |
| lib-memorypack, lib-messagepack | Binary serialization |
| lib-netcode, lib-mirror, lib-litenetlib | Networking stacks (NGO, Mirror, RUDP) |
| lib-input-system | Input: remapping, gamepads |
| lib-cinemachine | Procedural cameras |
| lib-animancer | Animator .controller → code-driven animation |
| lib-addressables | Async asset loading, DLC |
| lib-naughty-attributes | Inspector attributes without CustomEditor |
| lib-zlogger | Zero-alloc logging |
| lib-nsubstitute | EditMode test mocks |
| lib-unity-localization | Localization, string tables |

| Repo tooling | Purpose |
|---|---|
| Configure window (`Devin →`) | catalog.json → `.devin/config.json` in the consumer project |
| Permission toggles | allow/deny/ask lists, `denyWhenOff` hard-blocks |
| harness-check | Repo audit: `validate`, `meta_audit`, `freshness`, `collect_claims` (MCP + CLI + `/harness-check`) |
| /mirror-*, /rider-* skills | Maintainer drift-audit + re-port of vendored plugins vs upstream (lib-mirror, ide-rider) |
| scripts/audit.py | CLI mirror of the validator (Python 3, no Node) |
| scripts/validate.mjs | Same structural checks for CI (Node 20) |

## Layout

```
├── package.json               # UPM package manifest (com.ac0nite.devin-harness)
├── .devin-plugin/plugin.json  # Devin meta-plugin
├── catalog.json               # plugins/profiles/MCP/permissions for the Editor window
├── COOKBOOK.md                # task→tool routing and combined workflows
├── .devin/
│   ├── mcp_config.json        # harness-check MCP server (repo-local, committed)
│   └── skills/                # repo-local: /harness-check, /mirror-*, /rider-*
├── Editor/                    # Unity editor code (DevinHarness.*)
├── plugins/
│   ├── unity-baseline/        # rules + skills (C# style, unity-cli, …)
│   ├── unity-mcp/             # Unity MCP workflow docs (server via menu)
│   ├── unity-knowledge/       # deep Unity 6 API knowledge (vendored)
│   ├── unity-workflow/        # codegen workflows (scaffold, tests, FSM, SO)
│   ├── ui-ux/                 # uGUI checklists
│   ├── game-patterns/         # problem → pattern map
│   ├── netcode-patterns/      # multiplayer architecture catalog
│   ├── process-story/         # story lifecycle, design-lite, workflow log, checkpoint
│   ├── process-verify/        # verify/commit/trace/cleanup, review agents, guards
│   ├── process-contracts/     # doc-contract consistency: named rules + link checker + commit gate
│   ├── ide-rider/             # Rider MCP skills + rider_nav.py (refactoring, navigation, debug, tests, profiler)
│   ├── tools-codenav/         # CLI code-index navigation: codenav_cli.py wrapper + backend skills/hooks
│   ├── harness-guide/         # /general-guideline + /liveops-guidelines
│   ├── harness-test/          # /harness-test — resource-usage benchmark session
│   └── lib-*/                 # library references (UniTask, VContainer, …)
└── scripts/
    ├── validate.mjs           # structural validation (CI, Node 20)
    ├── audit.py               # same checks as CLI (local, no Node needed)
    └── harness_check_mcp.py   # MCP stdio wrapper over audit.py
```

## Install in a Unity project

Add to `Packages/manifest.json`:

```json
"com.ac0nite.devin-harness": "https://github.com/ac0nite/devin-gamedev-harness.git"
```

Then use the `Devin` editor menu: **Update**. On a fresh project it
provisions `.devin/` and writes the default `requiredPlugins`; use
**Configure** afterwards to change the plugin set.

Requires: Devin CLI/Desktop, `unity` CLI, `com.unity.pipeline` in the project
(Unity 6+).

## The Configure window

`Devin → Configure` reads `catalog.json` and writes
`<project>/.devin/config.json`:

- **Plugins** — checkboxes per catalog entry; applied as `requiredPlugins`.
  For a git-installed package: `git-subdir` sources against `repoUrl`
  pinned via `"sha"` to the installed package commit (from
  `packages-lock.json`), so plugin content tracks the harness version in
  the project rather than a stale remote-HEAD resolution. For an
  embedded install (`Packages/com.ac0nite.devin-harness`): `local`
  sources linked at the live package copy.
- **Profiles** — preset plugin sets (e.g. `default` = unity-baseline + unity-mcp).
- **MCP servers** — entries are written to `.devin/mcp_config.local.json`
  (gitignored; secrets stay local). The `rider` server uses HTTP and is
  written **disabled** on first registration (`"disabled": true`,
  dormant-by-default: no `mcp__rider__*` schemas in the session context
  until the tools are actually needed). Activation: `devin mcp enable
  rider` — tools appear in the next session, there is no hot reload;
  `devin mcp disable rider` returns to dormant. The flag is
  user-managed afterwards — Apply never overwrites it. Apply probes the
  recorded url, custom `mcpServerPort` from Rider settings and the 64482
  default, and writes the first live endpoint. From a Devin session,
  `/ide-rider:rider-connect` does activation + port sync + diagnostics
  in one place. Read-only C# navigation does not need activation at
  all: `rider_nav.py` talks to Rider over HTTP directly.
- **Exclusive choices** (`exclusiveGroups`) — radio-style picks where one
  option cancels the others. `logging`: `game-debug` (the generated wrapper
  from `unity-debugging`) or `zlogger`. Written to
  `harness.choices.<group>`; an option's `pluginPath` is force-synced with
  the plugin checkboxes on Apply.
- **Permissions** — see below.

Everything the window writes is marked managed; rules you added by hand are
preserved on the next Apply.

## Updating the harness

1. Update the UPM package in Unity Package Manager (re-resolve).
2. Run `Devin → Update`.
3. Restart the Devin session — plugins are loaded at session start.

`Update` refreshes the machine tools, ensures the project wiring and rewrites
only the `"sha"` field of existing harness entries in `requiredPlugins`. It
does not rebuild the list, reorder entries, rewrite urls/paths, or touch
third-party plugin entries; the plugin set is changed explicitly in
`Devin → Configure`. When the default profile in a new package version
contains plugins absent from the project config, `Update` reports them in the
result dialog but does not enable them automatically.

## Permissions

Devin's permission model has three states: `allow` runs silently, an unlisted
command prompts, `deny` blocks. The window writes all three lists.

`permissionsBaseline` always applies: read-only commands
(`git status`, `diff`, `log`, `show`, `blame`, `ls-files`, `rev-parse`,
`describe`) are allowed; destructive operations (`push --force`,
`reset --hard`, `clean`, `reflog expire`, `filter-branch`, `git config`)
are denied.

Three git toggles gate mutating work. A toggle's `denyWhenOff` rules are
written to `deny` when it is unchecked — so "off" is a hard block, not a
prompt:

| Toggle | ON allows | OFF denies |
|---|---|---|
| git-repo | `init`, `clone`, `remote add` | same |
| git-commit | `add`, `commit`, `stash`, `restore --staged` | `add`, `commit`, `stash` |
| git-push | `push`, `pull`, `fetch` | same |

A fourth toggle, `rider-mcp`, is not git: ON allows all `mcp__rider__*`
tool calls (navigation, refactoring, debugger, tests, Unity profiler),
OFF writes them to `deny`.

### Known limit

Permission rules match command prefixes. They do not see inside compound
commands (`git remote -v && git push --force`), subshells or pipes. The
`exec-guard` hook in `process-verify` closes that gap for the obvious
long-form destructive operations; short flags like `push -f` are covered by
the baseline deny entries, not by full shell parsing. This is intentional —
treat it as guardrails, not a sandbox.

## Process plugins

Three optional plugins add a workflow layer on top of the library skills.

**process-story** — `story-loop` (readiness → implement → verify → done),
`design-lite` (GDD-lite, ADR, acceptance-criteria templates), `checkpoint`
+ `restore` (save session state to `CHECKPOINT.md`, resume after
clear/compaction with a drift check). Always-on rules:
plans and design docs are the source of truth; verified workflows go into
`.devin/workflow-log.md`; unrun checks are reported as `pending`, never
"done".

**process-verify** — `verify` (find and run the project's own checks,
report Verified/Unverified), `commit` (convention-aware commits split by
intent, secret-scan of added lines), `trace` (competing-hypotheses
debugging via parallel read-only subagents), `ai-slop-cleaner`
(behavior-preserving cleanup locked by tests), `review-gate` (independent
read-only reviewer agent, fallback `subagent_explore`), `plan-reviewer`
agent (diff vs plan), `mutation-check` (one behavioral change at a
time in a detached worktree), `evidence-check` (visual changes need a real
screenshot, not green tests), `claim-check` (factual claims about external
systems — reverse-engineered originals, libraries, protocols — require
tool-produced evidence; `review-gate` has a reverse spec-vs-source mode,
matrix template `source-evidence.md` in design-docs). Advisory hooks: `read-guard` warns on large
markdown reads, `commit-guard` warns on staged `.env`/TODO/broken JSON,
`exec-guard` warns on destructive git hidden in compound commands,
`unity-files-guard` warns on edits to `.meta`/`.csproj`/`.sln` and
`Library`/`Temp`/`obj`/`UserSettings` paths.

**process-contracts** — consistency for layered docs (spec → derived task
envelopes/checklists) where one rule paraphrased in several files silently
drifts. The rule is written once in a contract source file under a stable
name; derived documents reference it (`contract:Name`) instead of
paraphrasing. `contracts-check.py` resolves every reference against the
registry extracted from the source files (marker regex), reports broken
links, `requireRef` files with no references, duplicate names and missing
sources — it cannot detect a paraphrase without a reference, that part is
convention. Advisory hooks: `contracts-commit-guard` runs the checker when
`git add`/`git commit` touches the contract scope (staged content on
commit, worktree on add/`-a`), `contracts-edit-warn` adds context when a
source or derived file is edited. The project opts in by writing
`.devin/docs-contracts.json` (source files + marker, reference pattern,
derived globs); without the config everything is a silent no-op. Skill:
`/process-contracts:contract-edit`.

For the enforcing variant, wire the same scripts into the consuming
project's `.devin/hooks.v1.json` in block mode — plugin hooks are advisory
(fail-open) by design.

For task→tool routing and combined workflows see [COOKBOOK.md](COOKBOOK.md).

## harness-check (repo audit)

Repo-local tooling that checks the harness itself. It lives in this
repository only — consuming projects don't get it.

- MCP: `.devin/mcp_config.json` registers `harness-check`
  (`validate`, `meta_audit`, `freshness`, `collect_claims`) in any Devin
  session opened here.
- CLI: `python3 scripts/audit.py [validate|meta|freshness|claims]` —
  same checks without a session. `freshness` compares `lib-*` plugins
  against upstream GitHub tags (needs network; each skill pins its version
  via `upstream-version:` in SKILL.md; honest SKIP for repos without
  semver tags). `claims` extracts imperative rules from all `.md`
  files for a contradiction pass — the tool collects, the agent judges.
- Slash command: `/harness-check [validate|meta|freshness|claims|all]`
  prefers MCP, falls back to the CLI.
- Same pattern for vendored-plugin drift: `/mirror-check` +
  `/mirror-update` (lib-mirror vs MirrorNetworking/Mirror),
  `/rider-check` + `/rider-update` (ide-rider vs JetBrains/rider-skills
  and the live local toolset).

## harness-test (session benchmark)

`plugins/harness-test` ships `/harness-test [label]` to consuming
projects. One run = one child `devin -p` session inside the project that
executes a fixed task (`harness-bench v2`): create three C# files under
`.harness-test-scratch/` — a utility class, its consumer, and an NUnit
test fixture — then rename one method and move the class into a new
namespace, fixing all references. The task is plugin-neutral and
identical on every run; the plugin under test does not matter to it.
Tests are written but never executed (exec is forbidden inside the child
session), and expected values are chosen to be derivable by reasoning —
`Sha8` asserts its format, not a hash literal.

A/B usage: run twice with the plugin/MCP toggled in between —
`devin mcp disable rider` / `devin mcp enable rider` or the Devin →
menu — e.g. `/harness-test rider-off` then `/harness-test rider-on`, and
compare the report lines. Each report is a table: serving model, token
usage, wall time, step/tool-call count, exit code.

Nuances:

- Requires `devin` CLI (PATH or the Devin.app bundle path) and a logged-in
  account — the child run bills like a normal session.
- The child runs with `--permission-mode smart`: workspace edits
  auto-approve and MCP tool calls can run unattended — `accept-edits`
  would block MCP prompts and neuter the A/B comparison. `smart` still
  blocks high-risk commands (`rm`, `sudo`, mutating `git`, installs). If
  `smart` is unavailable on the account, the run falls back to
  `accept-edits` and the report flags the distortion. The benchmark
  prompt additionally forbids terminal/exec use.
- Token/model metrics come from the `--export` ATIF transcript, whose
  field names are not a documented contract — the skill inspects the real
  schema and reports `n/a` rather than inventing numbers. Wall time and
  exit code are always measured.
- Cleanup is mandatory even on failure: the scratch directory is deleted,
  the child session record removed via `devin rm --force`, and
  `git status` is checked for stray files.

What the result means: the test *measures* the delta, it does not promise
one. A plugin helps only where the task exercises what it provides — for
Rider that is the rename/navigation steps. On a task this small, enabling
an MCP also adds tool definitions to the context, so an honest result can
be a gain, parity, or slight overhead; that delta is exactly what the
A/B pair is for.

## Validation

- `python3 scripts/audit.py validate` — manifests, catalog↔filesystem,
  skill/agent frontmatter, hooks.json (events, regex, script paths),
  `.meta` coverage, duplicate GUIDs, orphan references. Runs anywhere
  Python 3 exists.
- `node scripts/validate.mjs` — the same structural layer for CI
  (`.github/workflows/validate.yml`, Node 20).

Both must report `0 errors, 0 warnings` before a commit.

## Licensing

The harness itself is MIT (see plugin manifests). Files that its skills
write into a consuming project — `.devin/config.json`, `.editorconfig`,
`CHECKPOINT.md`, workflow logs, scaffolded code — are MIT No Attribution
(MIT-0): use them without keeping any notice.
