---
name: netcode
description: >
  Официальный сетевой стек Unity
---

# Netcode for GameObjects

Netcode for GameObjects (com.unity.netcode.gameobjects) — официальный NGO: NetworkObject, NetworkVariable, RPC.

```csharp
public sealed class Player : NetworkBehaviour
{
    public NetworkVariable<int> Health = new NetworkVariable<int>();

    [ServerRpc]
    public void DamageServerRpc(int amount) { Health.Value -= amount; }
}
```

Официальный путь: server-authoritative, ECS-совместимость. Mirror/Fish-Net — community-альтернативы с бОльшим набором фич.

Upstream: Unity-Technologies/com.unity.netcode.gameobjects, upstream-version: 12.1.7
