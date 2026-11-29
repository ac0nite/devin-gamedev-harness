---
description: "Mirror networking C# coding conventions"
trigger: glob
globs:
  - "**/*.cs"
---

<!-- docs version: Mirror v96.11.6 (latest release) -->

# Mirror Conventions

Applies to files using `Mirror` types.
Docs: https://mirror-networking.gitbook.io/docs/manual/guides/attributes

## Structure
- Networked objects: `NetworkBehaviour`, never `MonoBehaviour`. Every networked prefab needs `NetworkIdentity`.
- `[SyncVar]`: server→clients only, server writes; client writes are pointless. Never null. ≤64 SyncVars per NetworkBehaviour (incl. Sync collections). Inspector changes don't trigger sync.
- SyncVar state is applied before `OnStartClient()` — object state is already up-to-date there.
- SyncVar hook: `[SyncVar(hook = nameof(OnXChanged))]` → `void OnXChanged(T oldValue, T newValue)` — two params, value already updated when hook runs.
- Hooks/SyncCollection Actions on clients are deferred until end of initial spawn (≥96.9.x) — safe to cross-reference other spawned objects in them; on host they respect AOI.
- RPCs: `[Command]` client→server (prefix `Cmd`), `[ClientRpc]` server→clients (prefix `Rpc`), `[TargetRpc]` server→one client (prefix `Target`). Never static.
- `[Command]` can't be invoked from the server — wrap shared logic in a plain method and call that from both.
- Attributes are NOT inherited — re-apply them on `override` methods.
- Guards on Unity message methods: `[Server]`/`[Client]` (warn on wrong side), `[ServerCallback]`/`[ClientCallback]` (silent skip).
- Client-only logic behind `if (!isLocalPlayer) return;` or `identity.isOwned`. Camera takeover in `OnStartLocalPlayer`. Server-only logic behind `isServer` / `OnStartServer`. `isHost` = isServer && isClient (≥96.8.0).

## Commands & RPCs
- On host, `[Command]` invokes immediately — no writer/reader round-trip (BREAKING, ≥96.8.1). Timing and custom serializer paths differ from remote clients — verify with a remote build, not host-only testing.
- No Commands/RPCs every frame — batch, throttle, or use SyncVars/Sync collections.
- `TargetRpc`: first param `NetworkConnection` → that connection receives it; otherwise the object's owner. `[ClientRpc(includeOwner = false)]` to skip the owner.
- Allowed types: C# primitives, enums, Unity math/struct types (Vector3, Quaternion, Color…), structs/classes of supported fields, arrays/ArraySegments (not in Sync collections), `GameObject`/`NetworkIdentity` only if already spawned on both sides.
- No polymorphism without custom `NetworkWriter`/`NetworkReader` extensions. No component/Transform args — pass `netId`/`NetworkIdentity`.
- Prefer syncing `netId` (uint) + `NetworkClient.spawned` lookup over syncing GameObject refs (can be null due to spawn order / interest management).
- Struct/class SyncVars: replace the whole value — mutating a member doesn't resync. Classes/ScriptableObjects allocate garbage per sync.
- Custom types: extension methods `WriteX(this NetworkWriter)` / `ReadX(this NetworkReader)`; for assets prefer syncing a name/id + lookup over serializing the object.

## State sync
- Use `NetworkTransform` (+`NetworkRigidbody`) for movement — snapshot interpolation built in; don't hand-roll position sync.
- Client authority: `Spawn(go, connectionToClient)`, `identity.AssignClientAuthority(conn)` (e.g. on pickup); `identity.RemoveClientAuthority()`; `OnStartAuthority`/`OnStopAuthority` fire on change. Player authority can't be revoked — use `ReplacePlayerForConnection`.
- Runtime objects: `NetworkServer.Spawn(go)` or `Spawn(go, connection)` for client authority. `AddPlayerForConnection` grants authority automatically.
- Bare `Instantiate` on a networked object (has `NetworkIdentity`) without `NetworkServer.Spawn` → the object exists only locally and is never replicated. Spawn on the server only.

## Spawning & DI
- Treat spawn handlers as synchronous factories: warm the asset catalog async before any spawn; inside handlers serve only cache hits. `RegisterSpawnHandler` requires a non-null `UnSpawnDelegate` — without a pool pass `go => Object.Destroy(go)` explicitly.
- Re-register client spawn/unspawn handlers on every client start in `NetworkManager.OnStartClient()`; `NetworkClient.Shutdown()` clears them.
- Keep Mirror spawn types behind the network facade; the app factory creates and injects ready instances.
- No server-side spawn handler exists — inject before `NetworkServer.Spawn` / ready-instance `AddPlayerForConnection`.
- Avoid double registration: a prefab covered by a custom handler must not stay registered through `playerPrefab`/`spawnPrefabs`; unregister overlaps before `RegisterSpawnHandler`.
- Scene objects are a post-load injection pass, not a factory; timing depends on the scene-loading path. Validate the shared `assetId` catalog for completeness and collisions.
- Full pattern + example: `/lib-mirror:mirror-scaffold` §7.
