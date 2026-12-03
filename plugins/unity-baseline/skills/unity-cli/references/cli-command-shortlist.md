# CLI command shortlist — map of ready-made commands

For an intent covered here, run its mapped command (or a short batch) first
when it returns the requested data. Do not start with `script eval` as an
equivalent shortcut for that read. Use read-only eval if the command result is
incomplete or the request needs computation, filtering, comparison or
aggregation over live objects. Do not build a long CLI chain solely to avoid
eval; a short, direct chain is fine when it answers the question cheaply.
This shortlist is not a ban on eval. Verified live against CLI 1.1.0 +
com.unity.pipeline 1.0.0/1.0.1 — re-verify with
`unity command --detail full --format json` on other versions, since names and
parameters come from the Editor.

Every example assumes `--project-path <project>` passed before the command
name. Multi-result commands stream **one JSON object per line** under
`--format json` — not a single envelope. Errors print as a plain
`error: <message>` line even under `--format json`; hard failures exit
non-zero (2 = invalid args, 6 = command failed, 13 = not found — a missing
menu item or an unresolvable `--target`), but
an empty result (e.g. `gameobject find` with no matches) is also silent with
exit 0 — no output means "no matches", not proof of success or failure.

## Intent → command

| You were about to script | Use instead |
|---|---|
| Read fields of a ScriptableObject / asset | `component get_fields --target <asset path>` |
| Read one field incl. array elements | `component get_fields --target <ref> --field items.Array.data[0] --detail value` |
| Find GameObjects by name/tag/type/path | `gameobject find [--name X] [--type Rigidbody] [--tag Player] [--hierarchy-path /Root/Child]` |
| Read a component's properties | `component get_properties --target <instanceId> --type Camera` |
| List assets by type/name/label | `asset find --type Material [--name X] [--label Y] [--search-in folder]` |
| Several dependent steps in one Undo/transaction | `job batch --operations '[...]'` |
| Count console errors/warnings without pulling entries | `console status` — counters + compile-failure flag, no entries |
| Read console entries | `console get --level error --tail 5` — always bounded, see filtering below |
| Editor state: compiling, domain reload, play mode, version | `editor status` — play state is its `playMode` field; there is no `editor.playmode status` command |
| List open scenes, dirty/active flags, root counts | `scene list_open` |
| Enter/exit Play Mode | `editor.playmode start` / `editor.playmode stop` |
| Screenshot of game/scene view | `capture game_view --output-path /tmp/x.png` / `capture scene_view` |
| Run tests against the live Editor | `test run --mode editor` then poll `test status` — details in `unity-cli-live-workflow` |
| Render/frame stats incl. timing | `diagnostics get_performance` — drawCalls, memory, frameTiming (verified) |
| Prove frames advance in Play Mode | `Time.frameCount` has no command — read-only eval at two moments stays legitimate; `diagnostics get_performance` twice is a command-only alternative when timing deltas suffice |

Full scene tree (`scene get_hierarchy`) is intentionally not here — it is
cheap to discover, but when the task is "show me the scene" prefer it over
per-object probing with `gameobject find`.

Write counterparts exist when the task *is* a change — never for read-only
verification: `component set_field --target <ref> --field speed --value 5`
(one field) and `editor invoke_menu --path "Assets/Refresh"` (reimport after
external file edits). Both mutate Editor state; see the pitfalls before
using them.

## Object references

`--target` accepts an asset path (`Assets/…`), GUID, instanceId, globalId or
hierarchy path. Prefer the `instanceId`/`globalId` you already hold —
`scene get_hierarchy` returns one `instanceId` per object, so a separate
`gameobject find` after a hierarchy read is a wasted round-trip. A bare
object name is parsed as a hierarchy path and
fails to resolve unless it sits at the scene root. `instanceId`/`globalId`
are ephemeral: they die with the domain reload, scene reload or Editor
restart — re-resolve them instead of caching across commands. Asset paths
and GUIDs are persistent.

## Verified syntax (live calls that worked)

```bash
# All serialized fields of a SO asset — one JSON object per field,
# object references come back as re-usable handles {globalId, assetPath, guid}:
unity command --project-path <p> component get_fields \
  --target <asset path> --format json
#   verified example: --target Assets/Settings/AnimalDefinitions/Frog.asset

# One field, raw value only (prints the bare JSON value, e.g. "Prey"):
unity command --project-path <p> component get_fields \
  --target <asset path> --field <field name> --detail value --format json
#   verified example: --field _role → prints "Prey"

# Find, then read a component — note --type is mandatory when target is a GameObject:
unity command --project-path <p> gameobject find --type Camera --format json
#   → {"instanceId":1099511647617,"hierarchyPath":"/Main Camera",...}
unity command --project-path <p> component get_properties \
  --target 1099511647617 --type Camera --format json

# Asset search:
unity command --project-path <p> asset find --type ScriptableObject --limit 5 --format json

# Menu item — a missing/disabled item exits 13 with an error line naming it;
# run without --path to list what exists:
unity command --project-path <p> editor invoke_menu --path "Assets/Refresh" --format json
```

## Verified syntax — verification surface (live calls that worked)

```bash
# Console counters WITHOUT entries — cheap, use this first when the task
# is "are there errors?". counts{} = retained buffer, groundTruth{} =
# the Editor console itself, compilationFailed is here too:
unity command --project-path <p> console status --format json
#   → {"cursor":110,"session":"66255d...","counts":{"error":12,"warn":7,"log":91},...}
#   For COUNTING questions groundTruth is authoritative — the captured
#   buffer (console get) starts only when the listener attaches and misses
#   entries written during Editor startup, so counts{} can lag behind
#   groundTruth. Do not spelunk UnityEditor.LogEntries via reflection eval
#   to close that gap unless exact pre-listener entry TEXT is the task —
#   it costs many eval rounds for an edge case.

# Entries — ALWAYS bounded. Each entry carries a full stackTrace, which is
# what makes unfiltered output huge (32 KB for a handful of errors):
unity command --project-path <p> console get --level error --tail 5 --format json
#   one JSON object per line per entry: {seq, level, message, stackTrace,...}

# Only new entries since a previous read — cursor+session come from
# console status / the previous console get:
unity command --project-path <p> console get \
  --level error --since <cursor> --since-session <session-id> --format json

# Never pull a full/unfiltered console dump into the conversation. If the
# volume is large, filter inside the same shell call and let only the
# digested rows enter history:
unity command --project-path <p> console get --level error --tail 100 --format json \
  | python3 -c "import sys,json; [print(json.loads(l)['message'][:200]) for l in sys.stdin if l.strip()]"

# Editor state — compiling, domainReloadInProgress, playMode, autoRefresh:
unity command --project-path <p> editor status --format json
#   → {"status":"ready","compiling":false,"playMode":"stopped",...}
#   there is no editor.playmode status command — this playMode field is it.

# Open scenes:
unity command --project-path <p> scene list_open --format json
#   → {"name":"LevelEditor","isLoaded":true,"isDirty":false,"isActive":true,"rootCount":2}

# Play Mode (verified end-to-end: start → frames advance → capture → stop):
unity command --project-path <p> editor.playmode start --format json
unity command --project-path <p> editor.playmode stop --format json
#   start turns Run In Background on until play mode exits, so frames
#   advance even with the Editor unfocused. Pausing: editor.playmode pause.

# Screenshot to a path OUTSIDE the project:
unity command --project-path <p> capture game_view --output-path /tmp/shot.png --format json
#   source=screen (default) captures ScreenSpaceOverlay uGUI in Play Mode;
#   a backgrounded Editor without Run In Background yields the last frame —
#   prove liveness by frame count instead.

# Tests against the live Editor — full pattern incl. async polling,
# cancellation and the batch fallback lives in unity-cli-live-workflow:
unity command --project-path <p> test run --mode editor --format json
unity command --project-path <p> test status --format json
```

## Known gaps where read-only eval stays legitimate (verified)

- **Quaternion fields**: `component get_properties` returns
  `<unsupported:Quaternion>` for rotations — eval the rotation/ eulerAngles
  when the task needs them. Position and scale come through fine.
- **`Time.frameCount`**: no command exposes the counter itself — eval at
  two moments a few seconds apart is the direct proof that frames advance
  in Play Mode. Two samples suffice; more is waste. When frame-timing
  evidence is enough, `diagnostics get_performance` (drawCalls, memory,
  frameTiming — verified) sampled twice is the command-only alternative.
- Anything computational: filtering, comparing, aggregating over live
  objects — per the header rules.

## job batch — dependent steps in one transactional request

```bash
unity command --project-path <p> job batch --format json --operations '[
  {"command":"gameobject find","params":{"type":"Camera"}},
  {"command":"component get_properties","params":{"target":"$0.[0].instanceId","type":"Camera"}}
]'
```

- Commands inside `params` are written `"<group> <name>"`; parameters in
  kebab-case as in the schema.
- Later ops reference earlier results as `$<index>.<jsonPath>`. When the
  earlier result is an **array** (`gameobject find` returns one), the element
  syntax is `$0.[0].instanceId` — `$0[0].instanceId` and `$0.result[0]...`
  both fail with "did not resolve" (verified).
- `transactional` defaults to true: one Undo group, and every applied op is
  reverted if any op fails. A failed batch exits 6; check per-op `success`
  in `results[]`, not just the exit code.
- `--dry-run true` validates command names, parameters and reference
  topology without mutating anything — use it before a destructive batch.

## Pitfalls (all verified live)

- **`--type` is required** in `component get_properties` when `--target` is a
  GameObject (exit 2 otherwise); omit it when the target is already a
  component handle. Same for `--component` in `get_fields`/`set_field`.
- **Parameters are kebab-case**: `--hierarchy-path`, `--include-inactive`,
  `--search-in`, `--detail`. An unknown parameter errors with the valid
  list — read it instead of guessing again.
- `gameobject find` has **no `--detail`** flag; the row already is the full
  identity. `component get_fields` has `--detail full|value`.
- A missing serialized field errors by name
  (`Field 'speed' was not found on '<type>'`) — the field list is
  the ground truth, don't retry with guessed renames.
- `editor invoke_menu` is destructive-flagged: it can run *any* menu item,
  including ones that delete or overwrite. Read-only verification never
  needs it.
- Don't conclude a command is missing because you remember otherwise: the
  command surface depends on the project's package versions. Discovery is
  priced by size (measured live): search first with
  `unity command --query <term>` (~1.5 KB of matching rows, each with its
  exact `invoke` syntax) — never open with full listings:
  `--detail compact` is ~34 KB, `--detail full` ~103 KB. Note `--query`
  is a `unity command` flag — the bare `unity commands` listing does not
  accept `--project-path`.
