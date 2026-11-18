---
name: rider-refactoring
description: >
  Семантический рефакторинг в солюшене, открытом в Rider (.NET/C#, Unity): переименование типа,
  члена или namespace (в т.ч. опечатки), переименование свойства вместе со связанными параметрами,
  смена сигнатуры метода, перенос типа в другой namespace, безопасное удаление неиспользуемых
  типов и членов (dead-code cleanup, включая целые файлы), extract interface/base class/method,
  синхронизация namespaces со структурой папок. Использовать даже когда правка выглядит
  однофайловой — инструмент IDE применяет изменение и все ссылки одним вызовом. Требуется живой
  MCP-сервер rider (запущенный Rider с открытым проиндексированным солюшеном); без него —
  текстовые правки с пометкой о пропущенном IDE-шаге. Не использовать для перемещения файлов,
  ключей конфигурации, строковых литералов, комментариев, сгенерированного кода и правок логики
  без смены имён/сигнатур.
triggers:
  - user
  - model
allowed-tools:
  - read
  - edit
  - grep
  - exec
  - mcp__rider__rename_refactoring
  - mcp__rider__safe_delete
  - mcp__rider__extract_interface
  - mcp__rider__extract_base_class
  - mcp__rider__extract_method
  - mcp__rider__move_type_to_namespace
  - mcp__rider__reorganize_namespaces
  - mcp__rider__change_api_signature
  - mcp__rider__search_symbol
  - mcp__rider__find_usages
  - mcp__rider__build_solution_start
  - mcp__rider__build_solution_state
---

# Code Refactoring

Rider/ReSharper semantic refactorings on a solution open in Rider. Each tool rewrites **every** reference — `nameof`, `<see cref>`, XAML/Razor bindings, C++/Unreal — in one call. A grep-and-replace *looks* done but silently misses these, so prefer the tool over a text edit.

This skill calls the Rider MCP tools directly (`mcp__rider__*`). If they are absent from the session (no `rider` server configured, Rider not running, or the solution not open), fall back to text edits and state that the IDE step was skipped.

## Invoke a tool

Call the tool by name with JSON arguments — the argument names match the upstream `--flag` names. Always pass `rootFolder`, the directory that holds the `.sln` (usually your working directory); without it the IDE can refuse the call with `Unable to determine the target project`.

```
mcp__rider__rename_refactoring(rootFolder="/path/to/solution", filePath="API/Services/OrderService.cs", symbolName="OrderService", newName="OrderProcessor")
```

A refactoring on a large solution can run for 1 to 3 minutes. Do not treat a long call as a failure and do not repeat it: `The operation timed out` does not mean nothing changed (see rule 6). Several independent calls (for example one `safe_delete` per symbol) can go in one turn, awaited one after another.

| Refactor | Tool | Required args |
|---|---|---|
| Rename a type or member + all usages | `rename_refactoring` | `filePath symbolName newName` |
| Rename a namespace | `move_type_to_namespace`, once per type in it | `filePath typeName targetNamespace` |
| Change a method signature (add/remove/reorder params) | `change_api_signature` | `filePath methodName parameters` |
| Move a type to another namespace | `move_type_to_namespace` | `filePath typeName targetNamespace` |
| Sync namespaces to folders | `reorganize_namespaces` | `scope` |
| Delete a symbol only if unused | `safe_delete` | `filePath symbolName` |
| Extract an interface | `extract_interface` | `filePath typeName interfaceName members` |
| Extract a base class | `extract_base_class` | `filePath typeName baseClassName members` |
| Extract a method (C# only) | `extract_method` | `filePath startLine endLine methodName` |

- `filePath` is the file that **declares** the symbol, never `.` or a folder. `symbolName`/`typeName` take `Name` or `Type.Member`, written plainly: no `<T>`, no `(args)`.
- **Apply directly; do not preview.** A refused apply changes nothing and returns the same conflicts a preview would. Preview only a `change_api_signature` that **removes** a parameter, to read its `warnings`.
- `change_api_signature`: pass a **bare** `methodName` **and** `declaringType <FullyQualifiedType>` on the first call. `parameters` is a JSON array of **objects**, the **complete** new list in order: `[{"name":"count"},{"name":"id"}]` swaps two; `{"name":"limit","type":"int","defaultValue":"10"}` adds one.
- `rename_refactoring` renames types and members only. For a namespace, move each type in it; for a parameter, use a text edit, never `change_api_signature`.
- `safe_delete`: `cannot_delete_safely` names the `file` that holds the use. A use only in a comment or `<see cref>` is not a code use: remove it and retry. A use by another symbol you were asked to delete means delete that one first. It cannot pick an overload: check that `deleted` names the one you meant.
- A multi-part request ("rename `X` **and** move it to `Y`") is one tool call per step, in sequence.
- Details and edge cases per tool are in `references/tools/<tool>.md` (index: `references/tools.md`). Read it once before the first call of `extract_interface`, `extract_base_class`, `extract_method`, a namespace rename or a parameter rename, and otherwise only when a call is refused. There is no `--describe`.

## Rules

1. **Use the tool first; never hand-edit before a real call has run.** Never report that Rider or the `mcp__rider__*` tools are unavailable without having made a call. `Missing required parameters`, `Tool '<x>' not found`, conflicts and `ambiguous` are fixable input mistakes: correct the argument and retry once. If the tool cannot do the change, finish that part with a text edit and say so.
2. **Finish the task; never stop to ask.** The request authorizes the change: decide, complete it, and report each trade-off in the final message.
3. **Done means `"applied":true`.** A preview, `ok:false`, a conflict or an error wrote nothing.
4. **Trust an applied result.** `touched`/`affects`/`files` are the confirmation: do not re-read files, grep or diff to check it. Surface a count of **1** (declaration only, no callers). **Exception:** when the request covers several places (a namespace, a list of symbols, "all X"), run **one** search for the old name(s) after the last call.
5. **Build only when the request asks for it** ("must still build", "tests must pass"): once, at the end, via `mcp__rider__build_solution_start(rootFolder=<solution dir>)` — it returns a `sessionId`; poll `mcp__rider__build_solution_state(sessionId=<id>)` until `state` is terminal and read `buildIsSuccess` plus the problem list (errors first). Fix problems caused by your change and build again; if the whole solution fails for an unrelated reason, say so instead of chasing it. Only if the build tools are absent, fall back to `dotnet build <solution> -v q -clp:ErrorsOnly` via `exec`.
6. **Don't retry blindly**: change an argument between calls. **`The operation timed out` does not mean nothing changed**: the IDE can still finish. Before you call again or edit by hand, check once (one search for the new name, or for the deleted symbol). Never run the same refactoring twice. Args are camelCase; pass real values or omit optional ones, and copy paths and names verbatim.
7. **Library / external symbols can't be refactored**: say so in the summary.
8. **Unity:** renaming a `[SerializeField]` field breaks serialized scene/asset data — Unity stores values by field name. The no-`[FormerlySerializedAs]` rule from unity-baseline still applies: for serialized fields, migrate data through the Editor API instead of a plain rename.

## Conflicts, ambiguity, limits

A non-empty `conflicts` list means **no files changed** (except `reorganize_namespaces`, whose conflicts are advisory). An `ambiguous`/`candidates` list means the name matched several symbols: narrow it (`Type.Member`, or the current overload types). What to do per conflict kind and the known gaps are in [references/conflicts.md](references/conflicts.md); read it only when a response contains conflicts or an error.
