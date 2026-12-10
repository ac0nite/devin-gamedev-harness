---
name: unity-debugging
description: >
  Систематичный 4-фазный фреймворк отладки Unity-проектов с генерацией обёртки GameDebug.
  Использовать при любом баге, падении теста или неожиданном поведении — до предложения фиксов.
  Триггер: «не работает», «баг», «крашится когда», «исправь ошибку», «почему происходит», «null
  reference», «тест падает», «что-то сломалось» — любая отладка. Четыре фазы (сбор доказательств,
  изоляция, гипотезы, фикс) — понимание до решения.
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

# Unity Debugging

4-phase debugging framework. Also generates the `GameDebug` wrapper class.

## Before You Start

0. If the Rider MCP server is live (project registers a `rider` server in `.devin/mcp_config*.json` and `mcp__rider__*` tools are available), prefer live IDE debugging via the `rider-debugging` skill for runtime bugs: attach to the Unity Editor process (`xdebug_attach_to_process`), set breakpoints/tracepoints instead of sprinkling `GameDebug.Log`, and inspect state with `xdebug_get_frame_values` / `xdebug_evaluate_expression`. Keep this skill's log-based path when there is no live Rider, for player/CI builds, and for postmortem log analysis — the 4 phases apply either way.
1. Determine the logging backend from `.devin/config.json → harness.choices.logging`: `zlogger` — log through ZLogger (`lib-zlogger`), GameDebug is NOT generated; `game-debug` or missing key — check if `GameDebug.cs` already exists in the project (search for `class GameDebug`) and generate it using the template below during project setup.
2. If `unity` CLI is connected to a live Editor, read the Editor console through it (eval `UnityEditor.ConsoleWindow` entries or Editor.log) instead of asking the user to paste errors.
3. Read the project's rules (`AGENTS.md` and path-scoped rules) for async patterns — bugs in async code often involve missing `CancellationToken` or unhandled `OperationCanceledException`.

## 4 Phases

### Phase 1: Gather Evidence
1. Read Unity console (via `unity` CLI when connected, or ask the user for errors).
2. Reproduce — exact steps to trigger.
3. Scope — single script, system interaction, or timing?
4. Check `git log -5` for recent changes.

### Phase 2: Isolate
1. Comment out systems to narrow the culprit.
2. Add targeted `GameDebug.Log` at decision points.
3. Check common causes:
   - Execution order (`Awake` vs `Start` vs `OnEnable`)
   - Null reference (destroyed object, unassigned field)
   - Unity API called from background thread
   - State not reset in `OnDisable`/`OnDestroy`
   - Physics in `Update` instead of `FixedUpdate`

### Phase 3: Hypothesize & Test
1. State: *"I believe X happens because Y."*
2. Write a test proving/disproving the hypothesis.
3. If test fails -> back to Phase 2.

### Phase 4: Fix & Verify
1. Implement minimal fix.
2. Re-run the hypothesis test.
3. Run full test suite for regressions.
4. Clean up temp debug logs.
5. Commit: `fix({scope}): {root cause description}`

## GameDebug Wrapper

Generate during project setup — only when the logging choice is `game-debug`. Uses `[Conditional("ENABLE_LOGS")]` so all calls are stripped in release builds. Includes `[CallerFilePath]`, `[CallerMemberName]`, and `[CallerLineNumber]` for automatic context — no need to manually describe where a log came from.

```csharp
using System.Diagnostics;
using System.Runtime.CompilerServices;

public enum LogTopic { General, Gameplay, Audio, UI, Network, Physics, AI }

public static class GameDebug
{
    [Conditional("ENABLE_LOGS")]
    public static void Log(
        string message,
        LogTopic topic = LogTopic.General,
        [CallerFilePath] string file = "",
        [CallerMemberName] string member = "",
        [CallerLineNumber] int line = 0) =>
        UnityEngine.Debug.Log(Format(topic, message, file, member, line));

    [Conditional("ENABLE_LOGS")]
    public static void LogWarning(
        string message,
        LogTopic topic = LogTopic.General,
        [CallerFilePath] string file = "",
        [CallerMemberName] string member = "",
        [CallerLineNumber] int line = 0) =>
        UnityEngine.Debug.LogWarning(Format(topic, message, file, member, line));

    [Conditional("ENABLE_LOGS")]
    public static void LogError(
        string message,
        LogTopic topic = LogTopic.General,
        [CallerFilePath] string file = "",
        [CallerMemberName] string member = "",
        [CallerLineNumber] int line = 0) =>
        UnityEngine.Debug.LogError(Format(topic, message, file, member, line));

    private static string Format(
        LogTopic topic, string msg, string file, string member, int line) {
        var fileName = System.IO.Path.GetFileNameWithoutExtension(file);
        return $"[{topic}] {fileName}.{member}:{line} — {msg}";
    }
}
```

**Usage:** `GameDebug.Log("Player spawned", LogTopic.Gameplay);`
**Output:** `[Gameplay] PlayerController.Start:42 — Player spawned`

Add `ENABLE_LOGS` to Scripting Define Symbols for Development builds only. Customize `LogTopic` enum per project.

## After Debugging

- **Write regression test:** Use `unity-test-runner` to add a test that catches the bug if it reappears.
- **Code review:** Use the `process-verify` review-gate to verify the fix doesn't introduce new issues.
- **Visualize debug data:** Use `unity-editor-tooling` to add Gizmos or Handles for spatial debugging (visualize raycast paths, trigger volumes, etc.).

## Rules

- Always follow the 4-phase framework — never jump to a fix before gathering evidence and forming a hypothesis.
- Logging backend comes from `.devin/config.json → harness.choices.logging`: `zlogger` → ZLogger API, otherwise → `GameDebug` wrapper. Raw `Debug.Log` / `Debug.LogWarning` / `Debug.LogError` — never, under either choice.
- Clean up all temporary debug logs after the fix is verified.
- Write a regression test for every bug fix.
- If the Rider MCP is live, inspect runtime state through `rider-debugging` (`xdebug_*`) instead of temporary logs; GameDebug stays the fallback without a connected IDE.
- If `unity` CLI is connected, read the console and run `unity test` through it to verify fixes.
