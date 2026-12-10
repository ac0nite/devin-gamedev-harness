---
name: rider-finding-tests
description: >
  Поиск существующих тестов для C#-класса и метода через coverage-данные Rider. Триггер:
  генерация новых тестов, добавление покрытия, поиск уже существующих тестов, непокрытые
  строки. Обязателен перед написанием C#-тестов, когда нужно найти существующие. Требуется
  активированный rider MCP (devin mcp enable rider) и прогон тестов под coverage; без него — ручной поиск по Tests/. Не
  вызывать для не-C# языков — только C#-символы.
triggers:
  - user
allowed-tools:
  - read
  - grep
  - glob
  - mcp__rider__findTests
  - mcp__rider__search_symbol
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

# Finding Existing Tests

**Applies to: C# code only.**
If the production code in question is not C# - do not use this skill. Skip it silently and use the host's normal test-discovery approach. The underlying coverage tool only understands C# symbols.

Always use the `findTests` tool (`mcp__rider__findTests`) to locate existing tests for a given C# class and method. This tool queries the IDE code coverage data directly and is:

- **Precise** — returns exact test locations without false positives
- **Token-efficient** — no need for glob, grep, or directory listing guesses
- **Fast** — a single call replaces multiple rounds of searching

## `findTests`

Find existing tests for a given production class and method. Supply the production code's class name, namespace, and file path — the tool returns the path of the single test file most relevant to the given method.

### Syntax

```
mcp__rider__findTests(className=<value>, classNamespace=<value>, filePath=<value>, methodName=<value?>, methodArguments=<value?>, rootFolder=<solution dir>)
```

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `className` | `string` | Yes | Name of the class |
| `classNamespace` | `string` | Yes | Namespace of the given class |
| `filePath` | `string` | Yes | File path to file with the given class |
| `methodName` | `string` | No | Name of the method |
| `methodArguments` | `string` | No | Names and types of the method arguments — use to target a specific overload (e.g. `"TextReader reader, Type objectType"`) |
| `rootFolder` | `string` | Recommended | The directory that holds the `.sln`; pass it whenever known |

### Examples

#### 1. Class only — no method name
User says: "Find the tests for the `JsonSerializer` class"

```
mcp__rider__findTests(className="JsonSerializer", classNamespace="Newtonsoft.Json", filePath="/projects/Newtonsoft.Json/Src/Newtonsoft.Json/JsonSerializer.cs")
```

#### 2. With method name
User says: "Find tests for the `Deserialize` method in `JsonSerializer`"

```
mcp__rider__findTests(className="JsonSerializer", classNamespace="Newtonsoft.Json", filePath="/projects/Newtonsoft.Json/Src/Newtonsoft.Json/JsonSerializer.cs", methodName="Deserialize")
```

#### 3. With method name and arg names — specific overload
User says: "Find tests for the `Deserialize(TextReader reader, Type objectType)` overload in `JsonSerializer`"

```
mcp__rider__findTests(className="JsonSerializer", classNamespace="Newtonsoft.Json", filePath="/projects/Newtonsoft.Json/Src/Newtonsoft.Json/JsonSerializer.cs", methodName="Deserialize", methodArguments="TextReader reader, Type objectType")
```

#### 4. Generic class and method
User says: "Find tests for the `ReadJson<TResult>` method in `JsonConverter<T>`"

```
mcp__rider__findTests(className="JsonConverter<T>", classNamespace="Newtonsoft.Json", filePath="/projects/Newtonsoft.Json/Src/Newtonsoft.Json/JsonConverter.cs", methodName="ReadJson<TResult>")
```

### Pitfalls

- Omit optional parameters entirely rather than passing empty strings
- `filePath` accepts absolute or solution-relative paths; absolute is safest
- `findTests` needs coverage data: the tests must have been run under coverage in Rider (dotCover) at least once, otherwise the result is empty even when tests exist

## Rules

1. **C# only.** Before invoking `findTests`, verify the production file is `.cs`. If it is any other language, do not invoke this skill or its tool — skip silently and fall back to standard test discovery.
2. **Prefer `findTests` over glob, grep, or directory listing** to find tests in C# code. These are wasteful and imprecise. If `mcp__rider__findTests` is unavailable, fall back to grep/glob (typically under `Tests/`) as a last resort and inform the user.
3. If `findTests` reports no tests exist, trust that result — do not retry with alternative search tools. Exception: when coverage was never collected (no dotCover run in this solution), an empty result means "unknown", not "no tests" — say so explicitly, then fall back to `grep`/`glob` (typically under `Tests/`, `*.Tests/`, `*Tests.cs`) and report that the result comes from text search, not coverage.
4. After finding tests, read them to understand the project's testing conventions before making any changes.

## Troubleshooting

### `mcp__rider__findTests` not available
If the `rider` MCP tools are not in the session, inform the user and fall back to grep/glob only as a last resort.

### `findTests` timeout
If calling `findTests` times out, inform the user and fall back to your standard test discovery method.
You may stop trying `findTests` if it timeouts for three times in a row.

### No tests found
If `findTests` returns empty results, trust the result. Do not retry with alternative search methods.
