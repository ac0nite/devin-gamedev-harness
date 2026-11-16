---
name: mirror-scaffold
description: >
  Скаффолд сетевого слоя Mirror — NetworkManager, префаб игрока, спавн, настройка сцены
argument-hint: "<what to scaffold>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Scaffolding

Docs: https://mirror-networking.gitbook.io/docs/manual/general/getting-started

## 1. Network Manager
- GameObject "NetworkManager" + `NetworkManager` component (or create via Assets → Create → Mirror).
- Add `NetworkManagerHUD` for a quick dev UI.
- Transport sits on the same GameObject (see `/mirror-transports`).

## 2. Player prefab
- Add `NetworkIdentity` to the player prefab.
- Assign it to NetworkManager → Spawn Info → **Player Prefab**.
- Remove player instances from the scene (it must spawn via the network).

## 3. Player movement
- Add `NetworkTransform` and set **Sync Direction → Client To Server**
  (client-authority movement; there is no "Client Authority" checkbox on NT).
- Gate input behind `isLocalPlayer`; take over the camera in `OnStartLocalPlayer`:

```csharp
using UnityEngine;
using Mirror;

public class Controls : NetworkBehaviour
{
    void Update()
    {
        // exit from update if this is not the local player
        if (!isLocalPlayer) return;

        // handle player input for movement
    }
}
```
Source: https://mirror-networking.gitbook.io/docs/manual/general/getting-started

## 4. Game state & actions
- Scripts holding networked state → `NetworkBehaviour` + `[SyncVar]` fields.
- Player actions that change state → `[Command]` methods (prefix `Cmd`).

## 5. Non-player objects
- `NetworkIdentity` + `NetworkTransform` on each networked prefab.
- Register prefabs in NetworkManager → Registered Spawnable Prefabs.
- Spawners: run only on server (`isServer` / `OnStartServer`), then `NetworkServer.Spawn(go)`.

## 6. Spawn positions
- Empty GameObjects at spawn points + `NetworkStartPosition` component.

## Notes
- Script Templates are a **separate .unitypackage** since Aug 2023 (Asset Store
  no longer allows shipping them inside Mirror): import it + restart Unity,
  then Assets → Create → Mirror gives ready-made NetworkBehaviour/NetworkTransform/
  Room templates with all overrides and doc links:
  https://mirror-networking.gitbook.io/docs/manual/general/script-templates
- Custom player spawning / spawn functions:
  https://mirror-networking.gitbook.io/docs/manual/guides/gameobjects/custom-character-spawning
- Host-mode note: `[Command]` on host invokes immediately (≥96.8.1) — verify
  behavior with a remote client build, see `rules/mirror-conventions.md`.
- Follow `rules/mirror-conventions.md` for all generated code.
