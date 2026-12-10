---
name: mirror
description: >
  Community-замена Netcode — больше фич, зрелее. Хаб пакета lib-mirror.
activation:
  class: routed
  priority: 90
  task_types: [implementation, refactor, architecture, networking]
  packages: [mirror]
  namespaces: [Mirror]
  path_patterns:
    - "Assets/**/Net/**/*.cs"
    - "Assets/Mirror/**/*.cs"
  symbols: [NetworkBehaviour, NetworkManager, NetworkIdentity, SyncVar, Command, Rpc]
  conflicts: [lib-netcode]
  negative_triggers: [singleplayer-only]
  guidance:
    - "Сетевой стек проекта — Mirror, не NGO: NetworkBehaviour + [SyncVar], [Command] (client→server), [ClientRpc]/[TargetRpc] (server→client); не NetworkVariable/ServerRpc."
    - "Спавн — только через NetworkServer.Spawn с NetworkIdentity на префабе; NetworkManager + Transport в сцене обязательны."
    - "Сервер авторитетен по умолчанию: state меняется на сервере, клиент шлёт Command."
    - "Подтемы — полные skills пакета: /lib-mirror:mirror-components, mirror-transports, mirror-interest-mgmt, mirror-netcode-perf, mirror-scaffold, mirror-deploy, mirror-migrate, mirror-docs."
argument-hint: "[topic]"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
---

<!-- docs version: Mirror v96.11.6 (latest release) -->

# Mirror

Mirror — community netcode: NetworkIdentity, SyncVar, Command/Rpc, транспорты.

```csharp
public sealed class Player : NetworkBehaviour
{
    [SyncVar] public int Health;

    [Command]
    public void CmdDamage(int amount) { Health -= amount; }
}
```

Больше транспортов и примеров, чем у NGO; Mirror — выбор большинства инди-проектов. Fish-Net — сильная альтернатива с похожим API.

## Скиллы пакета

| Задача | Скилл |
|---|---|
| Вопрос по Mirror API (официальные доки + DeepWiki) | `/lib-mirror:mirror-docs` |
| NetworkManager, player prefab, спавн, сцены | `/lib-mirror:mirror-scaffold` |
| Спавн через фабрику / DI в спавнимые объекты | `/lib-mirror:mirror-scaffold` (§7) + `rules/mirror-conventions.md` |
| Выбор и настройка компонентов | `/lib-mirror:mirror-components` |
| Выбор и настройка транспорта | `/lib-mirror:mirror-transports` |
| Видимость / observers / масштабирование | `/lib-mirror:mirror-interest-mgmt` |
| Латентность, prediction, bandwidth | `/lib-mirror:mirror-netcode-perf` |
| Миграция deprecated Mirror/UNet API | `/lib-mirror:mirror-migrate` |
| Dedicated server, хостинг, Docker | `/lib-mirror:mirror-deploy` |

Правила (`rules/`): `mirror-conventions` и `mirror-security` срабатывают на
`*.cs`; таблица deprecated API — в `skills/mirror-migrate/references/`.
Хуки (`hooks/`): PostToolUse предупреждает
о deprecated API в отредактированных `.cs`, SessionStart детектит Mirror в проекте.

Upstream: MirrorNetworking/Mirror, upstream-version: 96.11.6
