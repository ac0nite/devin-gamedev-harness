---
name: mirror
description: >
  Community-замена Netcode — больше фич, зрелее
---

# Mirror

Mirror — community netcode: NetworkIdentity, SyncVar, Command/Rpc, транспорты.

```csharp
public sealed class Player : NetworkBehaviour
{
    [SyncVar] public int Health;

    [Command]
    public void CmdDamage(int amount) { Health -= amount; }
}
```

Больше транспортов и примеров, чем у NGO; Mirror — выбор большинства инди-проектов. Fish-Net — сильная альтернатива с похожим API.

Upstream: MirrorNetworking/Mirror, upstream-version: 96.11.4
