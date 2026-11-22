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
| `hasAuthority` → `isOwned`; `clientAuthorityOwner` → `connectionToClient`; `playerController` → `identity`; `clientOwnedObjects` → `owned`; `isLocalClient` → `isHostClient` | member renames |
| `OnNetworkDestroy` → `OnStopClient`; `OnSetLocalVisibility` → `OnSetHostVisibility` (moved to `NetworkVisibility`) | lifecycle renames |
| `NetworkProximityChecker`, `NetworkSceneChecker`, `NetworkMatchChecker`, `NetworkOwnerChecker` | Distance / Scene / Match / Team Interest Management |
| `[Command(ignoreAuthority=…)]` | `[Command(requiresAuthority=…)]` |
| `IsHeadless()` → `#if UNITY_SERVER` / headless build flag; `ConfigureServerFrameRate` → `ConfigureHeadlessFrameRate` | dedicated-server renames |
| `NetworkClient.singleton`, `allClients`, `NetworkManager.client`, `readyConnection`, `IsClientConnected()`, `ClientScene` | Static `NetworkClient` (`connection`, `isConnected`) |
| `NetworkClient.GetRTT()` → `NetworkTime.rtt` (+`rttVariance`, `rttStandardDeviation`); `NetworkTime.timeVar/timeSd/rttVar/rttSd` → `timeVariance`/`timeStandardDeviation`/`rttVariance`/`rttStandardDeviation` | renames |
| `SetDirtyBit` → `SetSyncVarDirtyBit`; `getSyncVarHookGuard`/`setSyncVarHookGuard` → `GetSyncVarHookGuard`/`SetSyncVarHookGuard`; `m_SyncObjects` → `syncObjects` | renames |
| `SyncObject` interface, `Flush()` | `SyncObject` class, `ClearChanges()` |
| `spawned` on NetworkIdentity → `NetworkServer.spawned` / `NetworkClient.spawned`; `NetworkServer.FindLocalObject` → `NetworkServer.spawned[netId].gameObject` | renames |
| `SpawnWithClientAuthority(...)` | `NetworkServer.Spawn(go, connection)` |
| `SendToAll(msgType,…)`, `SendToClient(id,msgType,…)`, `SendToClientOfPlayer`, `SendToReady(identity,msg,…)` | `SendToAll<T>(msg)`, `conn.Send(msg)`, `SendToReadyObservers` |
| `NoConnections`, `DisconnectAllExternalConnections`, `DisconnectAllConnections` | `NoExternalConnections`, `DisconnectAll` |
| `OnError` (server/client) → `OnTransportError`; `OnServerError(conn, int)`, `OnClientError(int)` → `(conn, Exception)` / `(Exception)` overloads | renames |
| `Transport.activeTransport` → `Transport.active`; `networkPort` on NetworkManager → `port` on the Transport component | renames |
| `sendInterval` attribute → `syncInterval` field; `serverTickRate` / `serverTickInterval` → `sendRate` / `NetworkServer.tickRate` internals | renames |
| `disconnectInactiveConnections`, `disconnectInactiveTimeout` | Removed |
| `OnStartClient(NetworkClient)` param → `OnStartClient()` — use `NetworkClient` statics; `OnServerAddPlayer(conn, AddPlayerMessage)` → `OnServerAddPlayer(conn)` | signature changes |
| `OnRoomServerCreateGamePlayer(conn)` → `(conn, roomPlayer)`; `OnRoomServerSceneLoadedForPlayer(roomPlayer, gamePlayer)` → `(conn, roomPlayer, gamePlayer)` | signature changes |
| `RemoveClientAuthority(conn)` | `RemoveClientAuthority()` |
| `NetworkAnimator.clientAuthority` (field) | `syncDirection = ClientToServer` — deprecated ≥96.6.0; **live field ≤96.5.x** (Asset Store build 96.0.1) |
| `dontListen` | `listen` |
| `OnApplicationQuit` overrides (NetworkManager/Transport) | `OnDestroy` |
| Snapshot settings on `NetworkClient` | `NetworkClient.snapshotSettings.*` |
| `GetSceneIdenity` (typo) | `GetSceneIdentity` |
| `NetworkManagerHUD.showGUI` | Disable the component |
| `NetworkClient.Ready(conn)`, `ShutdownAll()`, `DisconnectLocalServer()` | `Ready()`, `Shutdown()`, `Disconnect()` |
| `InvokeHandlerNoData`, conn-level `RegisterHandler`/`UnregisterHandler` | `InvokeHandler`, `NetworkServer`/`NetworkClient` statics |
| `NetworkReader.ReadBoolean/ReadInt16/ReadInt32/ReadSingle` → `ReadBool/ReadShort/ReadInt/ReadFloat`; `NetworkWriter.Write(value)` overloads → `WriteBool`, `WriteInt`, `WriteVector3`… explicit names | renames |
| 1-param SyncVar hooks | `hook(T oldValue, T newValue)` |
| `onlineScene`/`offlineScene` as scene names | Full scene paths |
| `NetworkServerSimple`, Match namespace & host migration, couch co-op | Removed — see Deprecations doc |
