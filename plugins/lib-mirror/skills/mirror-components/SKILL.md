---
name: mirror-components
description: >
  Выбор и настройка встроенных компонентов Mirror (NetworkTransform, Room, Discovery,
  Authenticators…)
argument-hint: "<component or use-case>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
activation:
  class: routed
  priority: 75
  task_types: [implementation, refactor, networking]
  packages: [mirror]
  namespaces: [Mirror]
  symbols: [NetworkTransform, NetworkRoomManager, NetworkDiscovery, NetworkAuthenticator, NetworkVisibility]
  conflicts: []
  negative_triggers: [singleplayer-only]
  guidance:
    - "Готовые компоненты Mirror вместо ручной синхронизации: NetworkTransform (позиция), NetworkAnimator, NetworkRoomManager + NetworkDiscovery (комнаты), Authenticators (логин)."
    - "Компонент — на том же GameObject, что и NetworkIdentity; Sync Direction/Authority/Reliability — в инспекторе компонента."
    - "Каталог компонентов и настройки: /lib-mirror:mirror-components."
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Components Guide

Component catalog: https://mirror-networking.gitbook.io/docs/manual/components

## Selection guide

| Need | Component | Notes |
|---|---|---|
| Sync position/rotation/scale | `NetworkTransform` (Reliable/Unreliable/Hybrid) | Snapshot interpolation; spawned objects only. `updateMethod` dropdown Update/FixedUpdate/LateUpdate (≥96.5.0). Derive via Script Template |
| Sync physics rigidbody | `NetworkRigidbody` / `NetworkLerpRigidbody` | Velocity vs position+velocity sync |
| Client-side physics prediction | `PredictedRigidbody` | Docs mark it experimental — see `/mirror-netcode-perf` |
| Sync Animator params | `NetworkAnimator` | Batches all params into one message. **Triggers are not synced** — call `NetworkAnimator.SetTrigger`. `syncDirection` for client→server; legacy `clientAuthority` field obsolete ≥96.6.0 |
| Player login/credentials | `NetworkAuthenticator` subclasses (Basic, Device, `UniqueNameAuthenticator` ≥96.9.0) | Or custom authenticator |
| Sync GameObject name to clients | `NetworkName` (≥96.7.0) | Server→clients name sync |
| LAN server discovery | `NetworkDiscovery` | UDP broadcast |
| Lobby / room flow | `NetworkRoomManager` + `NetworkRoomPlayer` | Room needs its own room-player prefab |
| Player spawn points | `NetworkStartPosition` | NetworkManager picks position/rotation |
| Dev UI host/client buttons | `NetworkManagerHUD` | Dev only — replace with real UI |
| Net stats overlay | `NetworkStatistics`, `NetworkPingDisplay`, `NetGraph` | OnGUI-based, debugging |
| Message profiling | `NetworkProfiler`, `Remote Statistics` | Per-message analysis; RemoteStatistics can skip auth check for testing (≥96.4.0) |
| Visibility control | Interest Management component | See `/mirror-interest-mgmt` — NOT the deprecated `Network*Checker` components |
| URP migration of examples/materials | `MirrorRenderPipelineConverter` (editor tool, ≥96.x unreleased-marked) | Converts example assets to URP |

## Rules
- `NetworkTransform` synchronizes **spawned** objects only — scene objects still need `NetworkIdentity` and proper spawn flow.
- Rigidbody sync was split out of NetworkTransform — always pair `NetworkRigidbody` for physics-driven objects.
- Deprecated checker components (`NetworkProximityChecker`, `NetworkSceneChecker`, `NetworkMatchChecker`, `NetworkOwnerChecker`) → replaced by Interest Management (`/mirror-interest-mgmt`).
- Room API: current signatures take `(conn, roomPlayer)` / `(conn, roomPlayer, gamePlayer)` — see `../mirror-migrate/references/deprecated-api.md`.
- Entries marked `≥96.x` post-date the last Asset Store build (v96.0.1) — they require a GitHub/OpenUPM release.

## Deeper docs
Fetch `https://mirror-networking.gitbook.io/docs/manual/components/<name>.md`
(e.g. `network-transform.md`, `network-transform/snapshot-interpolation.md`) for per-component options.
