---
name: rider-navigating
description: >
  Навигация по коду через индекс Rider: usages, реализации и объявления символов в открытом
  солюшене (.NET/C#, Unity). Использовать перед правкой метода, поля, типа или интерфейса,
  при трассировке вызовов и поиске реализаций. Простые semantic-запросы идут через
  rider_nav.py без mcp_list_tools; без живого Rider — grep.
triggers:
  - user
  - model
allowed-tools:
  - exec
  - read
  - grep
  - mcp__rider__search_symbol
  - mcp__rider__search_text
  - mcp__rider__search_regex
  - mcp__rider__find_usages
  - mcp__rider__find_implementations
  - mcp__rider__get_symbol_info
activation:
  class: manual
  priority: 40
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Navigating Code

Use the bundled helper for read-only C# navigation. It talks to Rider MCP over Streamable HTTP directly: no `tools/list`/`mcp_list_tools` discovery, and the duplicated `content`/`structuredContent` pair is collapsed into one compact JSON result.

The helper is `<base directory of this skill>/../../scripts/rider_nav.py` — use the real base directory reported with this skill, not the current cwd. Always pass `--project` (or `--root`) as the directory holding the target `.sln`; cwd may be a different repository.

```bash
python3 "<skill-base>/../../scripts/rider_nav.py" --project /path/to/solution implementations IValidatable --count
python3 "<skill-base>/../../scripts/rider_nav.py" --project /path/to/solution usages Type.Member --limit 30
python3 "<skill-base>/../../scripts/rider_nav.py" --project /path/to/solution symbol TypeName
python3 "<skill-base>/../../scripts/rider_nav.py" --project /path/to/solution text "literal" --count
```

Commands: `symbol`, `implementations`, `usages`, `info`, `text`, `regex`. For `implementations`/`usages` the helper resolves an unknown declaring file internally (`search_symbol`, with a usage fallback while Rider is indexing) and returns only the final result. `--count` returns only the counter plus `more`/`note` when present (`total` when the server exposes it, otherwise honest `returned` for a truncated search) — use it for «сколько реализаций/использований». Do not open files merely to count results.

## When the helper is not enough

- Endpoint missing or not Rider: use `/ide-rider:rider-connect`; grep is the fallback only when Rider cannot be made live.
- Ambiguous symbols, overloads, exact line/column selection, unusual `paths` filtering: call the direct read-only MCP tool (`search_symbol`, `find_usages`, `find_implementations`, `get_symbol_info`, `search_text`, `search_regex`) with explicit arguments — always passing `rootFolder` (the `.sln` directory; without it the server answers `Unable to determine the target project`). Per-tool details live in [references/tools.md](references/tools.md); read only the file for the tool you are about to call.
- Never route through `execute_tool`: it has no `readOnlyHint` and is disabled in this harness.

## Rules

1. Prefer semantic navigation for identifiers; grep finds text, not references, and adds same-name symbols, comments and strings. Use grep when Rider is unavailable, times out, the file is outside the solution, or the language is outside Rider.
2. `total` answers “how many” without reading files. `more=true` means the limit cut the list; narrow with `--path` before raising `--limit`.
3. A `note` means loading/indexing/project-model problems can make the result incomplete — say so or retry after indexing.
4. “Zero usages” does not prove dead code: reflection, serialization, Unity messages and assets are outside the index.
5. For several independent symbols, issue the independent helper calls in parallel rather than serially.
