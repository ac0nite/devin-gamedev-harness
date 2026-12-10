---
name: messagepack
description: >
  Бинарная сериализация, mature fallback к MemoryPack
activation:
  class: routed
  priority: 80
  task_types: [implementation, refactor, serialization, save-system, networking]
  packages: [messagepack]
  namespaces: [MessagePack]
  symbols: [MessagePackObject, MessagePackSerializer, KeyAttribute]
  conflicts: [lib-memorypack]
  negative_triggers: [json-only]
  guidance:
    - "Бинарная сериализация проекта — MessagePack-CSharp: [MessagePackObject] + [Key(index)] на полях; индексы — контракт, переиспользовать нельзя."
    - "Serialize/Deserialize — MessagePackSerializer.Serialize/Deserialize<T>; Contractless — только для внутреннего кода."
    - "Детали: /lib-messagepack:messagepack."
---

# MessagePack-CSharp

MessagePack-CSharp — бинарный формат, шире MemoryPack по платформам и инструментам.

```csharp
[MessagePackObject]
public class SaveData { [Key(0)] public int Score; }

var bytes = MessagePackSerializer.Serialize(data);
```

MemoryPack быстрее (zero-copy, source-gen); MessagePack — когда нужна его экосистема.

Upstream: MessagePack-CSharp/MessagePack-CSharp, upstream-version: 4.0.0
