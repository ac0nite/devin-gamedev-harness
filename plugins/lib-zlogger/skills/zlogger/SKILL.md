---
name: zlogger
description: >
  Zero-alloc логирование вместо Debug.Log
---

# ZLogger

ZLogger (Cysharp/ZLogger) — source-gen логирование без аллокаций.

```csharp
using ZLogger;

logger.ZLogInformation($"Score: {score}"); // интерполяция без аллокаций
```

Для продакшн-логирования и профилирования; `Debug.Log` остаётся для отладки.
