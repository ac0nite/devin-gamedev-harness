---
name: mirror-netcode-perf
description: >
  Производительность Mirror — snapshot interpolation, prediction, lag compensation, bandwidth
argument-hint: "<problem: lag/desync/bandwidth/jitter>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
activation:
  class: routed
  priority: 70
  task_types: [perf, networking, debug]
  packages: [mirror]
  namespaces: [Mirror]
  symbols: [SnapshotInterpolation, LagCompensation]
  conflicts: []
  negative_triggers: [singleplayer-only]
  guidance:
    - "Лаги/десинх Mirror: snapshot interpolation — тюнить параметры буфера, не выключать; bandwidth — SyncVar-частота, компрессия, interest mgmt."
    - "Prediction/lag comp — client-side + reconcile, не догадки: /lib-mirror:mirror-netcode-perf."
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Netcode Performance

## Levers, in order of checking

1. **Measure first** — `NetworkStatistics`, `NetGraph`, `NetworkProfiler`,
   `NetworkPingDisplay`. Get real numbers before tuning.
   Docs: `https://mirror-networking.gitbook.io/docs/manual/general/netgraph.md`, `https://mirror-networking.gitbook.io/docs/manual/components/network-statistics.md`

2. **Bandwidth diet**
   - Interest Management — biggest win, see `/mirror-interest-mgmt`.
   - `sendRate` on NetworkManager (was `serverTickRate`) — lower = less traffic.
   - `NetworkBehaviour.syncInterval` — throttle chatty behaviours.
   - `SyncDirection.ServerToClient` where client→server sync isn't needed.
   - Prefer `SyncVar`/Sync collections over per-frame Commands/RPCs.
   - Unreliable channel (`Channels.Unreliable = 1`) for high-frequency,
     loss-tolerant data (position updates); reliable for events/state.
   - Timestamp batching: one 8-byte timestamp per ~MTU batch; read in handlers via `connection.remoteTimeStamp` (server: `connectionToClient.`, client: `NetworkClient.connection.`) — `https://mirror-networking.gitbook.io/docs/manual/general/timestamp-batching.md`

3. **Smooth movement**
   - `NetworkTransform` uses Snapshot Interpolation — don't hand-roll LERP.
     Docs: `https://mirror-networking.gitbook.io/docs/manual/components/network-transform/snapshot-interpolation.md`
   - RTT tuning: `https://mirror-networking.gitbook.io/docs/manual/general/round-trip-time-rtt.md`

4. **Fast-paced games**
   - Client-side prediction (`PredictedRigidbody`; docs mark it experimental) for player movement:
     `https://mirror-networking.gitbook.io/docs/manual/general/client-side-prediction.md`
   - Lag compensation (server rewind) for hit registration:
     `https://mirror-networking.gitbook.io/docs/manual/general/lag-compensation.md`
   - History bounds optimization for both:
     `https://mirror-networking.gitbook.io/docs/manual/general/history-bounds.md`

5. **Serialization cost**
   - Classes/ScriptableObjects in SyncVars/messages allocate garbage each sync —
     prefer structs, ids, or custom writers (see `rules/mirror-conventions.md`).
   - Custom `NetworkWriter`/`NetworkReader` extensions for hot types.

## Anti-patterns
- Commands/RPCs in `Update` every frame.
- Syncing `GameObject` refs that may not be spawned on the client yet — sync `netId`.
- Reliable channel for loss-tolerant high-frequency updates (head-of-line blocking on TCP).
