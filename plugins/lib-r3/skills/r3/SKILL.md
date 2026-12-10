---
name: r3
description: >
  Reactive streams для Unity — наследник UniRx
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

# R3

R3 (Cysharp/R3) — reactive extensions: Observable, Subject, throttling, binding.

```csharp
using R3;

score.Subscribe(v => _view.SetScore(v)).AddTo(this);
observable.ThrottleLast(TimeSpan.FromSeconds(0.2)).Subscribe(OnChanged);
```

UniRx deprecated → R3 (меньше аллокаций, лучше API). Для пары подписок `Action` достаточно — R3 за цепочки/throttle/combine.

Upstream: Cysharp/R3, upstream-version: 1.3.1
