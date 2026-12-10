---
name: dotween
description: >
  Классический твин-движок с богатым API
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

# DOTween

DOTween (Demigiant) — зрелый твин-движок: chaining, easing, sequences.

```csharp
using DG.Tweening;

transform.DOMove(target, 0.5f).SetEase(Ease.OutBack);
DOTween.Sequence().Append(transform.DOMoveX(5, 1)).Join(transform.DOScale(2, 1));
await transform.DOMove(target, 0.5f).AsyncWaitForCompletion();
```

Для новых проектов — PrimeTween (меньше аллокаций); DOTween — если уже в проекте или нужны его специфичные плагины.

Upstream: Demigiant/dotween, upstream-version: 1.2.815
