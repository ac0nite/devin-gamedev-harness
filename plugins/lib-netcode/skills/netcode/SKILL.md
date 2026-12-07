---
name: netcode
description: >
  Официальный сетевой стек Unity
activation:
  class: routed
  priority: 80
  task_types: [implementation, refactor, architecture, networking]
  packages: [com.unity.netcode.gameobjects, netcode]
  namespaces: [Unity.Netcode]
  path_patterns:
    - "Assets/**/Net/**/*.cs"
  symbols: [NetworkVariable, ServerRpc, ClientRpc, NetworkObject, UnityTransport]
  conflicts: [lib-mirror]
  negative_triggers: [singleplayer-only]
  guidance:
    - "Сетевой стек проекта — Netcode for GameObjects: NetworkVariable<T> и [ServerRpc]/[ClientRpc] (или unified [Rpc]), NetworkObject на префабе."
    - "Спавн — NetworkObject.Spawn на сервере; NetworkManager + UnityTransport в сцене."
    - "Server-authoritative: состояние пишет сервер, клиент шлёт ServerRpc; детали — /lib-netcode:netcode."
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
