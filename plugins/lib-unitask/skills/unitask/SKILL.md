---
name: unitask
description: >
  GC-free async для Unity вместо Task/корутин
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

# UniTask

UniTask (Cysharp/UniTask) — async без аллокаций на await, PlayerLoopTiming вместо .NET-тредов.

Install: UPM `com.cysharp.unitask` или git `https://github.com/Cysharp/UniTask.git?path=src/UniTask/Assets/UniTask`.

```csharp
using Cysharp.Threading.Tasks;

public async UniTask LoadAsync(CancellationToken ct)
{
    var data = await UnityWebRequest.Get(url).SendWebRequest().ToUniTask(cancellationToken: ct);
    await UniTask.Delay(1000, cancellationToken: ct); // вместо WaitForSeconds
    return data;
}

// вместо StartCoroutine
_ = WorkAsync(this.GetCancellationTokenOnDestroy());
```

Правила: `UniTask` не `Task` для Unity-API; `PlayerLoopTiming.Update` по умолчанию; `UniTask.WhenAll` для параллелизма; отмена — `GetCancellationTokenOnDestroy`. Для простых await в Unity 6 — встроенный `Awaitable` как альтернатива без зависимости.

Upstream: Cysharp/UniTask, upstream-version: 2.5.11
