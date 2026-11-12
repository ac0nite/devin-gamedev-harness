# Mirror Networking — Rules (lib-mirror)

<!-- docs version: Mirror v96.11.4 (latest release) -->

Applies to projects using [Mirror](https://mirror-networking.gitbook.io/docs) for multiplayer networking.

## Task → config map

| Scenario | Use |
|---|---|
| Any Mirror API question / "how do I …" | `/lib-mirror:mirror-docs` skill (official docs + DeepWiki) |
| Create NetworkBehaviour / NetworkManager / prefab setup | `/lib-mirror:mirror-scaffold` |
| Choose/configure components (NetworkTransform, Room, Discovery…) | `/lib-mirror:mirror-components` |
| Choose/configure a transport | `/lib-mirror:mirror-transports` |
| Visibility / observers / scaling | `/lib-mirror:mirror-interest-mgmt` |
| Latency, prediction, interpolation, bandwidth | `/lib-mirror:mirror-netcode-perf` |
| Old Mirror/UNet API in code | `/lib-mirror:mirror-migrate` + `rules/mirror-deprecated-api.md` |
| Dedicated server / hosting / Docker | `/lib-mirror:mirror-deploy` |
| Editing `*.cs` with `using Mirror` | `rules/mirror-conventions.md`, `rules/mirror-deprecated-api.md`, `rules/mirror-security.md` |

## Hard rules

- Server-authoritative: only the server mutates game state; clients send intentions via `[Command]` or messages. Validate all client input on the server.
- Architecture over API: where examples conflict with `unity-netcode-patterns`, the architecture wins — keep `NetworkServer`/`NetworkClient`/`Start*` statics inside the network layer/facade (prefer split `StartServer`/`StartClient` over combined `StartHost` in production). API examples here show Mirror mechanics, not structure.
- Deprecated Mirror/UNet APIs are forbidden — see `rules/mirror-deprecated-api.md`. A PostToolUse hook also warns on edited `.cs` files.
- Docs source of truth: `https://mirror-networking.gitbook.io/docs` — index at `llms.txt`, append `.md` to any page URL for Markdown. For internals not covered there, use DeepWiki on `MirrorNetworking/Mirror`.
- Target version: latest GitHub release tag (Asset Store build v96.0.1 lags behind). Entries tagged `≥96.x` require a GitHub/OpenUPM release; gitbook docs describe master and may include unreleased changes.
