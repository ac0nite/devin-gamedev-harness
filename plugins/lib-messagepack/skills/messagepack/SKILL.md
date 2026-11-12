---
name: messagepack
description: >
  Бинарная сериализация, mature fallback к MemoryPack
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
