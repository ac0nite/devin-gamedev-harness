---
name: mirror-deploy
description: >
  Деплой выделенного сервера Mirror — варианты хостинга, headless-сборка, Docker, reverse proxy
argument-hint: "<hosting target or constraint>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
  - exec
activation:
  class: routed
  priority: 60
  task_types: [deploy, networking, architecture]
  packages: [mirror]
  namespaces: [Mirror]
  symbols: []
  conflicts: []
  negative_triggers: [singleplayer-only]
  guidance:
    - "Dedicated-сервер Mirror — headless Linux-сборка (-batchmode -nographics), Server Build для стрипа клиентского кода."
    - "Docker-образ, reverse proxy для WebGL, fleet-хостинг — по целевой платформе."
    - "Чеклисты деплоя: /lib-mirror:mirror-deploy."
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Deployment

Pragmatic hosting guide: https://mirror-networking.gitbook.io/docs/hosting/pragmatic-hosting-guide

## Pick a hosting model

| Model | For | Notes |
|---|---|---|
| Self-host / player-host | LAN only | 24/7 uptime, security, NAT problems — not recommended |
| Player-host + Relay/NAT | Session games, no server budget | Edgegap Relay (paid, best latency), EOS relay (free), Steam via FizzySteamworks |
| Dedicated server | Persistent worlds (MMO, survival) | Hetzner commonly recommended; contracts, manual maintenance |
| Cloud VM (GCP/AWS/Azure) | All games, convenience | ~20% slower vCPUs, higher price; per-provider guides in docs |
| Orchestration (Docker + Edgegap) | Session games at scale | Edgegap plugin ships inside the Mirror folder — deploy from Unity Editor |

## Dedicated server build
- Build headless: `-batchmode -nographics` / Dedicated Server build target;
  detect server in code via `#if UNITY_SERVER` (NOT `IsHeadless()` — removed).
- `NetworkManager.ConfigureHeadlessFrameRate` for server tick FPS.
- Open the right protocol: TCP for Telepathy/WebSockets, UDP for KCP/Ignorance.
- WebSockets in production → reverse proxy + SSL (nginx, caddy, apache, ha-proxy,
  IIS guides under `https://mirror-networking.gitbook.io/docs/manual/transports/websockets-transport/reverse-proxy/`).
- Docker image: `https://mirror-networking.gitbook.io/docs/community-guides/mirror-docker-guide.md`

## Checklist
- Transport matches deployment (WebGL → SimpleWebSocket+proxy, else KCP).
- `sendRate`/tick configured; `NetworkManager` headless framerate set.
- Firewall/forwarding on the correct protocol+port.
- Auth & security rules from `rules/mirror-security.md` hold on the build.
- Logs/metrics plan: `NetworkStatistics`, server-side monitoring.

## Provider guides
- `https://mirror-networking.gitbook.io/docs/hosting/server-hosting/aws.md`
- `https://mirror-networking.gitbook.io/docs/hosting/server-hosting/google-cloud.md`
- `https://mirror-networking.gitbook.io/docs/hosting/server-hosting/oracle-free-tier.md`
- `https://mirror-networking.gitbook.io/docs/hosting/edgegap-hosting-plugin-guide.md`
- `https://mirror-networking.gitbook.io/docs/hosting/hosting-with-a-remote-desktop.md`
