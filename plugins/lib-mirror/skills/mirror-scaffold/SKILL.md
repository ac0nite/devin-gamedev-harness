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
activation:
  class: routed
  priority: 80
  task_types: [implementation, networking]
  packages: [mirror]
  namespaces: [Mirror]
  symbols: [NetworkManager, NetworkIdentity, NetworkRoomManager]
  conflicts: []
  negative_triggers: [singleplayer-only]
  guidance:
    - "Скаффолд Mirror: NetworkManager + Transport в сцене, префаб игрока с NetworkIdentity, регистрация spawnable prefabs."
    - "Кастомный spawn/DI — через OnServerAddPlayer и factory, не статики; см. mirror-conventions."
    - "Пошагово: /lib-mirror:mirror-scaffold."
---

<!-- docs version: Mirror v96.11.6 (latest release) -->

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

## 7. DI into spawned objects (spawn factory)

Docs: https://mirror-networking.gitbook.io/docs/manual/guides/gameobjects/custom-spawnfunctions

### Contract
- Spawn handlers are SYNCHRONOUS factories: `SpawnHandlerDelegate(SpawnMessage)` /
  `SpawnDelegate(position, assetId)` return `GameObject` immediately — asset
  loading cannot be awaited before the return.
- Asset loading is two-phase: warm the catalog async before ANY spawn — client
  spawn handlers and server-side Instantiate→`NetworkServer.Spawn` must all hit a
  warm cache. Inside the handler serve synchronous cache hits only; `Load` on a
  cold key = contract violation.
- `assetId` is `uint`, mapped from the prefab GUID as `(uint)guid.GetHashCode()`.
  Treat it as a compact key with possible collisions, not as a .NET determinism
  contract: one shared `assetId ↔ asset key` catalog is read by client factories
  and server spawn points, and catalog validation rejects collisions.
- `UnSpawnDelegate` is MANDATORY in `RegisterSpawnHandler` — null logs an error
  and the handler is not registered. No pool → pass `go => Object.Destroy(go)`
  explicitly. In the client destroy-message path the order is
  `OnStopLocalPlayer`/`OnStopClient` → custom unspawn handler →
  `identity.ResetState()`; host-mode server unspawn uses a different order
  (the handler runs before the stop callbacks), so pooling must not depend on
  one universal callback order. `ResetState()` resets Mirror network state
  (`netId`, authority/local-player flags, connection/observer state), not
  gameplay state. Pooled objects still need user-side reset of HP/cooldowns/
  gameplay flags/subscriptions.
- Prefabs covered by a custom handler must NOT stay registered through
  `NetworkManager.spawnPrefabs` or `playerPrefab`. Overlap logs warning/error
  but does not abort registration; both entries may exist, and runtime checks
  the custom handler first. Keep those fields free of prefabs whose
  `NetworkIdentity.assetId` matches a catalog key; if an overlap is configured,
  call `NetworkClient.UnregisterPrefab(prefab)` before `RegisterSpawnHandler`.

### Layers
- Mirror types (`RegisterSpawnHandler`, `SpawnMessage`, `NetworkManager`) stay
  behind the network facade.
- The app-layer factory resolves the prefab via `IAssetProvider` and runs
  `container.InjectGameObject` on the instance — it knows nothing about Mirror.
- The facade accepts a delegate over its own request shape
  `(uint assetId, Vector3 position, Quaternion rotation)` — never over `SpawnMessage`.
- The interfaces below illustrate the pattern; they are example application
  contracts, not a prescribed DI-container implementation.

```csharp
// app layer — no Mirror types
public sealed class SpawnedObjectFactory
{
    readonly IAssetProvider assets;
    readonly IObjectResolver container;
    readonly IReadOnlyDictionary<uint, AssetKey<GameObject>> catalog;

    // sync — called from inside the spawn handler; catalog pre-warmed async at startup
    public GameObject Create(uint assetId, Vector3 pos, Quaternion rot)
    {
        GameObject prefab = assets.Load<GameObject>(catalog[assetId]);
        GameObject go = Object.Instantiate(prefab, pos, rot);
        container.InjectGameObject(go);
        return go;
    }
}

// network layer — the only place touching Mirror
public sealed class NetManager : NetworkManager
{
    // wired by the composition root before StartClient/StartHost — omitted here for brevity
    SpawnedObjectFactory factory;                          // built from catalog + provider + container
    IReadOnlyDictionary<uint, AssetKey<GameObject>> catalog;
    uint playerAssetId;                                    // catalog key for the player prefab

    public override void OnStartClient()
    {
        base.OnStartClient();
        UnregisterOverlappingPrefabs();
        foreach (uint assetId in catalog.Keys)
            NetworkClient.RegisterSpawnHandler(
                assetId,
                msg => factory.Create(msg.assetId, msg.position, msg.rotation), // sync, no await
                go => Object.Destroy(go));                                      // UnSpawnDelegate required
    }

    // playerPrefab stays assigned for the standard AddPlayerMessage flow; remove only
    // Mirror's client-side prefab registrations before installing custom handlers.
    void UnregisterOverlappingPrefabs()
    {
        UnregisterIfCatalogPrefab(playerPrefab);
        foreach (GameObject prefab in spawnPrefabs)
            UnregisterIfCatalogPrefab(prefab);
    }

    void UnregisterIfCatalogPrefab(GameObject prefab)
    {
        if (prefab != null &&
            prefab.TryGetComponent(out NetworkIdentity identity) &&
            catalog.ContainsKey(identity.assetId))
            NetworkClient.UnregisterPrefab(prefab);
    }

    public override void OnServerAddPlayer(NetworkConnectionToClient conn)
    {
        Transform start = GetStartPosition();
        Vector3 pos = start != null ? start.position : Vector3.zero;
        Quaternion rot = start != null ? start.rotation : Quaternion.identity;
        NetworkServer.AddPlayerForConnection(conn, factory.Create(playerAssetId, pos, rot));
    }
}
```

### Lifecycle
- `NetworkClient.Shutdown()` clears message handlers and spawn/unspawn handlers →
  (re)register on EVERY client start inside `public virtual OnStartClient()`.
  `RegisterClientMessages()` is `private` non-virtual — NOT an extension point.

### Server: inject at the creation point
- There is no server-side spawn handler — `NetworkServer.Spawn(go)` takes a ready
  instance. Build it through the same factory (Instantiate + `InjectGameObject`),
  then hand it to Mirror. The `Spawn(go, assetId, ownerConnection)` overload can
  assign a dynamic `assetId`, but it still consumes a ready instance.
- Player: override `OnServerAddPlayer` and call the ready-instance overload
  `NetworkServer.AddPlayerForConnection(conn, player)` — the default path is a
  bare `Instantiate(playerPrefab)` with no DI. See `OnServerAddPlayer` in the
  `NetManager` example above.

### Scene objects: injection pass, not a factory
- Unity instantiates scene objects during scene load; Mirror processes them
  through the scene-object path later — inject via a post-load pass over scene
  `NetworkBehaviour`s.
- Runtime server-spawned objects do not need this pass: create them through the
  factory in `OnStartServer()` or later, then call `NetworkServer.Spawn`.
- Server ordering fact: `NetworkServer.SpawnObjects()` runs inside
  `FinishLoadScene` before `OnServerSceneChanged`; `FinishLoadScene` is
  `protected` non-virtual. `ServerChangeScene` in order: sets `networkSceneName`,
  calls `OnServerChangeScene`, sets `NetworkServer.isLoadingScene`, starts the
  async load, and on an active server sends `SceneMessage` to clients.
- Do not impose a universal “subscribe in `Awake` before `base.Awake()`” rule.
  In a normal non-additive scene change Mirror's scene-loaded callback does not
  spawn objects directly; spawning is deferred to `FinishLoadScene`. If the
  project uses `SceneManager.sceneLoaded` for the injection pass, verify in the
  target Unity version that the pass completes before Mirror's `UpdateScene`
  reaches `FinishLoadScene` — Mirror does not control Unity callback ordering.
- The additive case is different: Mirror's own scene-loaded handler calls
  `NetworkServer.SpawnObjects()` on an active server. If injection must precede
  that additive pass, subscribe before Mirror's handler — in `Awake` before
  `base.Awake()` — or use another project-verified hook; unsubscribe in `OnDestroy`.
- Client pass in the default flow: override `OnClientSceneChanged` and inject
  BEFORE `base`. The default base implementation sends `NetworkClient.Ready()`
  when the connection is authenticated and not ready, then may request a player;
  if the override never calls `base`, that does not happen. Scene NBs materialize
  through `PrepareToSpawnSceneObjects` + `SpawnSceneObject(sceneId)`, not through
  custom spawn handlers. Spawn traffic follows the ready/add-player chain; it is
  not an immediate consequence of `Ready()` alone.
- Host mode: the client pass is not needed for host-spawned objects because the
  server pass injects the same object instances. The initial host online-scene
  load intentionally does not call `OnClientSceneChanged`
  ([NetworkManager.cs#L1046-L1053](https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1046-L1053));
  do not use that callback as the host injection point.

### Unknown assetId = composition invariant, not a runtime branch
- Enforce catalog completeness at registration: every entry has `NetworkIdentity`
  + `assetId != 0`, no collisions — plus a test.
- Debug/dev builds may keep an explicit check + log; release needs no branch —
  Mirror's last line of defense logs `Failed to spawn server object` and skips
  the spawn.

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
