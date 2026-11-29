# Mirror Networking — Rules (lib-mirror)

<!-- docs version: Mirror v96.11.6 (latest release) -->

Applies to projects using [Mirror](https://mirror-networking.gitbook.io/docs) for multiplayer networking.

## Task → config map

| Scenario | Use |
|---|---|
| Any Mirror API question / "how do I …" | `/lib-mirror:mirror-docs` (official docs + DeepWiki) |
| NetworkBehaviour / NetworkManager / prefab setup | `/lib-mirror:mirror-scaffold` |
| DI into spawned objects / custom spawn factory | `/lib-mirror:mirror-scaffold` (§7) + `rules/mirror-conventions.md` |
| Components (NetworkTransform, Room, Discovery…) | `/lib-mirror:mirror-components` |
| Transport choice / config | `/lib-mirror:mirror-transports` |
| Visibility / observers / scaling | `/lib-mirror:mirror-interest-mgmt` |
| Latency, prediction, interpolation, bandwidth | `/lib-mirror:mirror-netcode-perf` |
| Old Mirror/UNet API in code | `/lib-mirror:mirror-migrate` + `skills/mirror-migrate/references/deprecated-api.md` |
| Dedicated server / hosting / Docker | `/lib-mirror:mirror-deploy` |
| Editing `*.cs` with `using Mirror` | `rules/mirror-conventions.md`, `rules/mirror-security.md` |

## Hard rules

- Server-authoritative: only the server mutates game state; validate all client input on the server — full list in `rules/mirror-security.md`.
- Architecture over API: where examples conflict with `unity-netcode-patterns`, the architecture wins — keep `NetworkServer`/`NetworkClient`/`Start*` statics inside the network layer/facade (prefer split `StartServer`/`StartClient` over combined `StartHost` in production). API examples show Mirror mechanics, not structure.
- Deprecated Mirror/UNet APIs are forbidden — see `skills/mirror-migrate/references/deprecated-api.md`; a PostToolUse hook also warns on edited `.cs` files.
- Target version: latest GitHub release tag; `≥96.x` entries require a GitHub/OpenUPM release — the Asset Store build lags, gitbook docs describe master and may include unreleased changes. Lookup mechanics — `/lib-mirror:mirror-docs`.
