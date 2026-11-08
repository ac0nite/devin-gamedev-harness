# Маппинг подходов на Unity-стек

## Выбор SDK

| SDK | Модель | Когда выбирать |
|---|---|---|
| **Mirror** | Event replication + NetworkTransform, server-auth | Зрелый community-стек, бесплатный dedicated/listen, широкие транспорты (kcp/ENet/WebSocket/Steam) |
| **Netcode for GameObjects (NGO)** | NetworkVariable + RPC, owner-auth по умолчанию | Официальный стек, интеграция с Unity-сервисами (Relay/Lobby) |
| **Fish-Net** | Snapshot-модель, prediction из коробки | Бесплатная альтернатива с лучшей prediction-поддержкой |
| **Photon PUN** | Client-auth, cloud rooms | Простые коопы, ноль своих серверов |
| **Photon Fusion** | Shared/server mode, prediction | Средний соревновательный сегмент без своего netcode |
| **Photon Quantum** | Deterministic ECS + rollback | Файтинги/RTS, готовый rollback-движок |
| **LiteNetLib / ENet** | Чистый RUDP-транспорт | Своя архитектура поверх транспорта |

## Mirror: где какой подход

| Подход | Реализация |
|---|---|
| Репликация состояния | `SyncVar`/`SyncList` + hook (reliable), `[SyncVar]` для семантики |
| Позиции/динамика | `NetworkTransform` (unreliable sequenced внутри kcp) |
| События | `[Command]` (client→server), `[ClientRpc]`/`[TargetRpc]` — только для семантических событий, не per-frame |
| Prediction/reconciliation | `PredictedRigidbody`-подход, либо вручную: инпуты через Commands + seq, клиент replay |
| Interest mgmt | `NetworkVisibility`-компоненты: distance, spatial hash grid, scene |
| Ошибки ролей | Отдельный запуск `StartServer`/`StartClient`; комбинированный host-режим маскирует баги — не использовать |
| Эмуляция | `LatencySimulation` transport или внешний netsim |

## Архитектурные правила поверх любого SDK

- **Фасады над статиками**: статические API (`NetworkClient`, `NetworkServer`,
  `NetworkManager.singleton`, `Transport.active`, `NetworkTime`) —
  вызываются только внутри сетевого модуля за интерфейсами типа
  `INetworkClientOps`/`INetworkServerOps`. Снаружи — интерфейсы, иначе
  домен женится на SDK и перестаёт тестироваться в EditMode.
- **Разделение ролей в процессе**: server-логика и client-логика — разные
  компоненты даже когда живут в одном процессе (listen). Общий код симуляции
  — чистая доменная библиотека без сетевых зависимостей.
- **asmdef-границы**: Domain (sim, без SDK) / Game (sim+net+prez) /
  Server (исключён из мобильных билдов через excludePlatforms) / App
  (composition root). После правок asmdef — проверка player-сборки.
- **Без статического mutable state и `.Instance`**: DI/Scoped lifetime;
  статика допустима только внутри сетевого фасада.
- **Конфиг наружу**: тикрейт, send rate, буферы, таймауты, пороги — в
  `NetworkConfig`-подобный SO/POCO, не в коде.

## Типовые ловушки Mirror/NGO

- `SyncVar`-хук на сервере не вызывается — сервер читает поле, клиент ловит hook.
- Spawn до ClientRpc: RPC до готовности объекта на клиенте → null refs;
  порядок через `OnNetworkSpawn`/callbacks.
- Пер-кадровые Commands/RPC — душат канал; позиционные обновления — только
  через transform-синк/delta-механизмы.
- Доверие `isOwned`-флагам на клиенте для геймплейных решений — серверная
  валидация всё равно обязательна.
