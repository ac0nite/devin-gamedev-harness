# CLI command shortlist — map of ready-made commands

Use this table as a map of covered read/search tasks. First check whether a
ready command, alone or in a short batch, directly returns the answer; if so,
prefer that path. Read-only `script eval` remains appropriate for computed
inspection, filtering, comparison or aggregation over live objects when
neither a ready command nor a short batch returns the needed answer. Do not
build a long CLI chain solely to avoid eval; a short, precise chain is fine
when it answers the question directly and cheaply. This shortlist is not a
ban on eval. Verified live against CLI 1.1.0 +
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
hierarchy path. Prefer the `instanceId`/`globalId` returned by
`gameobject find` — a bare object name is parsed as a hierarchy path and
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
  command surface depends on the project's package versions. Discover with
  `unity command --detail full --format json` or search with
  `unity commands --grep <pattern>`.
