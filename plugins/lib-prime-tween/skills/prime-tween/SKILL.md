---
name: prime-tween
description: >
  Современный zero-alloc твин-движок вместо DOTween/корутин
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

# PrimeTween

PrimeTween — быстрый твин-движок без GC-аллокаций, современная замена DOTween.

```csharp
using PrimeTween;

Tween.Position(transform, endValue: targetPos, duration: 0.5f);
Tween.Scale(transform, 1.2f, 0.3f).OnComplete(() => Done());
await Tween.Delay(1f);
```

Вместо: ручной `lerp` в `Update`, корутины-таймеры, DOTween (PrimeTween легче и без аллокаций). DOTween остаётся рабочей альтернативой если уже в проекте.
