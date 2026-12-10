---
name: animancer
description: >
  Код-дривен анимация без .controller FSM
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

# Animancer

Animancer (Kybernetik) — анимация кодом: blending, события, FSM без Animator Graph.

```csharp
using Animancer;

_animancer.Play(_runClip, 0.25f);
_animancer.Play(_attackClip, 0.1f).Events.OnEnd = () => _animancer.Play(_idleClip);
```

Для сложных state machines чище Animator Graph; для простых Animator достаточен.
