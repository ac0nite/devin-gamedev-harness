---
name: nsubstitute
description: >
  Моки для EditMode-тестов
---

# NSubstitute

NSubstitute — моки интерфейсов для юнит-тестов.

```csharp
var audio = Substitute.For<IAudioService>();
audio.Play("click").Returns(new Clip());
```

Moq — эквивалентная альтернатива; выбор по предпочтениям команды.
