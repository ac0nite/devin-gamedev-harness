---
name: naughty-attributes
description: >
  Декларативные атрибуты инспектора без CustomEditor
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

# NaughtyAttributes

NaughtyAttributes — `ShowIf`, `Button`, `MinMaxSlider`, `Required` вместо ручного CustomEditor.

```csharp
[ShowIf(nameof(_useCustom))] [SerializeField] private int _customValue;
[Button("Respawn")] private void Respawn() { }
```

Odin Inspector — платная альтернатива с большим набором.

Upstream: dbrizov/NaughtyAttributes, upstream-version: 2.1.6
