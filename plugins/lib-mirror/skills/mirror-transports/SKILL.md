---
name: mirror-transports
description: Choose and configure a Mirror transport (KCP, Telepathy, WebSockets, relays, multiplex)
argument-hint: "<platform/requirements>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Transports

Docs: https://mirror-networking.gitbook.io/docs/manual/transports

## Built-in transports

| Transport | Protocol | Use for |
|---|---|---|
| KCP | UDP | Default choice for games — reliable UDP, low latency |
| Telepathy | TCP | Simple TCP, MMO-scale, where UDP is blocked |
| Simple Web Sockets | WebSocket | **Required for WebGL/browser clients**; supports SSL & reverse proxies. `unreleased` (v97 in-progress): drops Unity ≤2021 |
| Multiplexer | — | Bridge: serve desktop (Telepathy/KCP) + WebGL clients on one server |
| Latency Simulation | middleman | Testing: adds configurable latency/loss/jitter |
| Encryption | middleman | Wraps another transport with encryption |
| Edgegap Relay | relay | Edgegap distributed relay service |

## Third-party & relay transports

| Transport | Notes |
|---|---|
| Ignorance | UDP via ENet, reliable+unreliable channels |
| LiteNetLibTransport | UDP via LiteNetLib |
| Monke | Plug-and-play encrypted middleman layer (third-party) |
| FizzySteamworks | Steam P2P relay (Steamworks.NET) — no port forwarding. Supersedes the older FizzyFacepunch (Facepunch lib deprecated) |
| Epic Online Transport | Free EOS relay |
| Light Reflective Mirror | Relay for WebGL clients |

## How to change transports
1. Select the GameObject with `NetworkManager`.
2. Add Component → the new transport script.
3. Drag it into NetworkManager's **Transport** field.
4. Remove the old transport component (optional).

## Rules
- Port forwarding: match the transport's protocol — TCP for Telepathy/WebSockets, UDP for KCP/Ignorance/LiteNetLib.
- Channels (transports that support them): `Channels.Reliable = 0`, `Channels.Unreliable = 1`. Telepathy is TCP — no channels.
- No open ports / no dedicated server available → use a relay transport (Steam, EOS, Edgegap, LRM).
- WebGL requires Simple Web Sockets; for hybrid desktop+browser servers use Multiplexer.
- Per-transport config details: fetch `https://mirror-networking.gitbook.io/docs/manual/transports/<name>.md`
  (e.g. `kcp-transport.md`, `websockets-transport.md`, `websockets-transport/ssl.md`,
  `websockets-transport/reverse-proxy/linux/nginx.md`).
