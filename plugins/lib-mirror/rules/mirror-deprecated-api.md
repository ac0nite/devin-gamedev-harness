---
description: "Deprecated/removed Mirror & UNet APIs and their replacements"
trigger: glob
globs:
  - "**/*.cs"
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Forbidden: deprecated Mirror/UNet APIs

Never generate or keep these. Source: https://mirror-networking.gitbook.io/docs/manual/general/deprecations

| Deprecated / removed | Use instead |
|---|---|
| `SyncListString`, `SyncListFloat`, `SyncListInt`, `SyncListUInt`, `SyncListBool`, `SyncListSTRUCT` | `SyncList<T>` |
| `[SyncEvent]` | Removed — SyncVar hook / RPC |
| `MsgType`, `Send(msgType,…)`, `RegisterHandler(msgType,…)` | Generic `Send<T>(msg, channelId)`, `RegisterHandler<T>()` |
| `StringMessage`, `IntegerMessage`, `ByteMessage`, `BytesMessage`, `DoubleMessage`, `EmptyMessage` | Custom struct messages |
| `NetworkMessage` as class | struct only |
| QoS flags | `Channels.Reliable` (0) / `Channels.Unreliable` (1) |
| `hasAuthority` | `isOwned` |
| `clientAuthorityOwner` | `connectionToClient` |
| `playerController` (on NetworkConnection) | `identity` |
| `clientOwnedObjects` | `owned` |
| `OnNetworkDestroy` | `OnStopClient` |
| `OnSetLocalVisibility` | `OnSetHostVisibility` (moved to `NetworkVisibility`) |
| `NetworkProximityChecker` | Distance / Spatial Hash Interest Management |
| `NetworkSceneChecker` | Scene Interest Management |
| `NetworkMatchChecker` | Match Interest Management |
| `NetworkOwnerChecker` | Team Interest Management |
| `[Command(ignoreAuthority=…)]` | `[Command(requiresAuthority=…)]` |
| `IsHeadless()` | `#if UNITY_SERVER` / headless build flag |
| `ConfigureServerFrameRate` | `ConfigureHeadlessFrameRate` |
| `NetworkClient.singleton`, `allClients`, `NetworkManager.client` | Static `NetworkClient` |
| `readyConnection` | `NetworkClient.connection` |
| `isLocalClient` | `isHostClient` |
| `IsClientConnected()` | `NetworkClient.isConnected` |
| `NetworkClient.GetRTT()` | `NetworkTime.rtt` (+`rttVariance`, `rttStandardDeviation`) |
| `NetworkTime.timeVar/timeSd/rttVar/rttSd` | `timeVariance`/`timeStandardDeviation`/`rttVariance`/`rttStandardDeviation` |
| `SetDirtyBit` | `SetSyncVarDirtyBit` |
| `getSyncVarHookGuard`/`setSyncVarHookGuard` | `GetSyncVarHookGuard`/`SetSyncVarHookGuard` |
| `m_SyncObjects` | `syncObjects` |
| `SyncObject` interface, `Flush()` | `SyncObject` class, `ClearChanges()` |
| `spawned` on NetworkIdentity | `NetworkServer.spawned` / `NetworkClient.spawned` |
| `NetworkServer.FindLocalObject` | `NetworkServer.spawned[netId].gameObject` |
| `SpawnWithClientAuthority(...)` | `NetworkServer.Spawn(go, connection)` |
| `SendToAll(msgType,…)`, `SendToClient(id,msgType,…)`, `SendToClientOfPlayer`, `SendToReady(identity,msg,…)` | `SendToAll<T>(msg)`, `conn.Send(msg)`, `SendToReadyObservers` |
| `NoConnections`, `DisconnectAllExternalConnections`, `DisconnectAllConnections` | `NoExternalConnections`, `DisconnectAll` |
| `OnError` (server/client) | `OnTransportError` |
| `Transport.activeTransport` | `Transport.active` |
| `networkPort` on NetworkManager | `port` on the Transport component |
| `sendInterval` attribute | `syncInterval` field |
| `serverTickRate` / `serverTickInterval` | `sendRate` / `NetworkServer.tickRate` internals |
| `disconnectInactiveConnections`, `disconnectInactiveTimeout` | Removed |
| `OnServerError(conn, int)`, `OnClientError(int)` | `(conn, Exception)` / `(Exception)` overloads |
| `OnStartClient(NetworkClient)` param | `OnStartClient()` — use `NetworkClient` statics |
| `OnServerAddPlayer(conn, AddPlayerMessage)` | `OnServerAddPlayer(conn)` |
| `OnRoomServerCreateGamePlayer(conn)` | `(conn, roomPlayer)` |
| `OnRoomServerSceneLoadedForPlayer(roomPlayer, gamePlayer)` | `(conn, roomPlayer, gamePlayer)` |
| `RemoveClientAuthority(conn)` | `RemoveClientAuthority()` |
| `NetworkAnimator.clientAuthority` (field) | `syncDirection = ClientToServer` — deprecated ≥96.6.0; **live field ≤96.5.x** (Asset Store build 96.0.1) |
| `dontListen` | `listen` |
| `OnApplicationQuit` overrides (NetworkManager/Transport) | `OnDestroy` |
| Snapshot settings on `NetworkClient` | `NetworkClient.snapshotSettings.*` |
| `GetSceneIdenity` (typo) | `GetSceneIdentity` |
| `NetworkManagerHUD.showGUI` | Disable the component |
| `ClientScene` | Merged into `NetworkClient` |
| `NetworkClient.Ready(conn)`, `ShutdownAll()`, `DisconnectLocalServer()` | `Ready()`, `Shutdown()`, `Disconnect()` |
| `InvokeHandlerNoData`, conn-level `RegisterHandler`/`UnregisterHandler` | `InvokeHandler`, `NetworkServer`/`NetworkClient` statics |
| `NetworkReader.ReadBoolean/ReadInt16/ReadInt32/ReadSingle` | `ReadBool/ReadShort/ReadInt/ReadFloat` |
| `NetworkWriter.Write(value)` overloads | `WriteBool`, `WriteInt`, `WriteVector3`… explicit names |
| 1-param SyncVar hooks | `hook(T oldValue, T newValue)` |
| `onlineScene`/`offlineScene` as scene names | Full scene paths |
| `NetworkServerSimple`, Match namespace & host migration, couch co-op | Removed — see Deprecations doc |
