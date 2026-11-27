---
description: "Mirror multiplayer security rules — server authority, input validation, visibility"
trigger: glob
globs:
  - "**/*.cs"
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Security Rules

Docs: https://mirror-networking.gitbook.io/docs/security/security-overview

- The server is authoritative for all gameplay state. Clients send intentions (`[Command]`, messages); the server decides.
- Validate every Command/message parameter on the server: value ranges, cooldowns, resource costs, target validity, sender identity (`connectionToClient`, `sender` param).
- `[Command(requiresAuthority = false)]` only where genuinely needed — and always with strict server-side checks; it's an open door otherwise. Optional `NetworkConnectionToClient sender = null` identifies the sender — never set it yourself.
- Never rely on client-side validation alone; cheaters bypass clients. Server re-checks hits, purchases, pickups, movement plausibility.
- Minimize client knowledge: Interest Management (don't replicate hidden entities — wallhack resistance), `TargetRpc` for per-player data, `includeOwner = false` where the owner shouldn't see it.
- Never send secrets to clients: tokens, server internals, other players' private data.
- Rate-limit Commands that trigger expensive server work (DoS surface).
- Cheat protection stages: https://mirror-networking.gitbook.io/docs/security/cheat-protection-stages
