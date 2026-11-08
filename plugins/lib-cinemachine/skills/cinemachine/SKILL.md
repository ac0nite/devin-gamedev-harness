---
name: cinemachine
description: >
  Процедурные камеры вместо ручного follow
---

# Cinemachine

Cinemachine (com.unity.cinemachine) — виртуальные камеры: Follow, Aim, blending, noise.

```csharp
var vcam = new GameObject("vcam").AddComponent<CinemachineVirtualCamera>();
vcam.Follow = player.transform;
vcam.LookAt = player.transform;
```

Не писать follow/lerp камеру руками — Cinemachine покрывает blending/impulse/dead zones.
