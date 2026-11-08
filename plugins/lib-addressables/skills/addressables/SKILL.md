---
name: addressables
description: >
  Async-загрузка ассетов вместо Resources.Load
---

# Addressables

Addressables (com.unity.addressables) — async, референс-каунтинг, remote/DLC.

```csharp
using UnityEngine.AddressableAssets;

var handle = Addressables.LoadAssetAsync<GameObject>("enemy/boss");
await handle.Task;
var obj = Instantiate(handle.Result);
Addressables.Release(handle);
```

`Resources.Load` — только для прототипов; Addressables для продакшн-ассетов и DLC.
