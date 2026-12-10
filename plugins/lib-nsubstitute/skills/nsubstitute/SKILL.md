---
name: nsubstitute
description: >
  Моки для EditMode-тестов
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

# NSubstitute

NSubstitute — моки интерфейсов для юнит-тестов.

```csharp
var audio = Substitute.For<IAudioService>();
audio.Play("click").Returns(new Clip());
```

Moq — эквивалентная альтернатива; выбор по предпочтениям команды.

Upstream: nsubstitute/NSubstitute, upstream-version: 6.2.0
