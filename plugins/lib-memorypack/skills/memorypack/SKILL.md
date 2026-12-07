---
name: memorypack
description: >
  Source-gen бинарная сериализация вместо BinaryWriter/JsonUtility
activation:
  class: routed
  priority: 85
  task_types: [implementation, refactor, serialization, networking, save-system]
  packages: [com.cysharp.memorypack, memorypack]
  namespaces: [MemoryPack]
  path_patterns: []
  symbols: [MemoryPackable, MemoryPackSerializer, MemoryPackUnion]
  conflicts: [lib-messagepack]
  negative_triggers: [json-only]
  guidance:
    - "Сериализация проекта — MemoryPack: [MemoryPackable] на partial-классах, MemoryPackSerializer.Serialize/Deserialize<T>; source-gen AOT — не рукописный BinaryWriter и не JsonUtility."
    - "Union-иерархии — [MemoryPackUnion]; версионирование — новые поля только в конец, порядок полей = контракт."
    - "Детали и ограничения: /lib-memorypack:memorypack."
---

# MemoryPack

MemoryPack (Cysharp/MemoryPack) — zero-copy сериализация, source-gen, быстрее JsonUtility.

```csharp
[MemoryPackable]
public partial class SaveData { public int Score; public string Name; }

var bytes = MemoryPackSerializer.Serialize(data);
var back = MemoryPackSerializer.Deserialize<SaveData>(bytes);
```

Для сейвов, реплеев, сети. MessagePack-CSharp — mature альтернатива с шире платформенной поддержкой.

Upstream: Cysharp/MemoryPack, upstream-version: 1.22.0
