---
name: zlogger
description: >
  Zero-alloc логирование вместо Debug.Log
activation:
  class: reference
  priority: 0
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# ZLogger

ZLogger (Cysharp/ZLogger) — source-gen логирование без аллокаций.

```csharp
using ZLogger;

logger.ZLogInformation($"Score: {score}"); // интерполяция без аллокаций
```

Эксклюзивный вариант логирования: применяется, когда в меню выбран `zlogger`
(`.devin/config.json → harness.choices.logging = "zlogger"`) — тогда заменяет
GameDebug из `unity-debugging`; обёртку не генерировать, raw `Debug.Log*` не
использовать. При выборе `game-debug` этот скилл не применяется.

Upstream: Cysharp/ZLogger, upstream-version: 2.6.2
