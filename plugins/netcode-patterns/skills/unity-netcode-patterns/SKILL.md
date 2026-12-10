---
name: unity-netcode-patterns
description: >
  Каталог подходов к проектированию мультиплеера: топологии и модели авторитета,
  синхронизация состояния, скрытие латентности (prediction/interpolation/rollback),
  транспорт и надёжность, interest management, ownership, сессии, безопасность,
  детерминизм, тестирование и антипаттерны. Использовать при выборе сетевой
  архитектуры, проектировании netcode и разборе сетевого кода на антипаттерны.
  Это меню решений с trade-offs, а не готовый стек.
activation:
  class: routed
  priority: 70
  task_types: [architecture, networking, design]
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: [singleplayer-only]
  guidance:
    - "Сетевые решения — из каталога паттернов: сначала опросник (жанр, темп, игроки, читы, хостинг, детерминизм), потом топология → модель синхронизации → скрытие латентности."
    - "Подход — инструмент, не цель; mapping на SDK проекта (Mirror/NGO/Fish-Net/Photon) — в references."
    - "Полный каталог: /netcode-patterns:unity-netcode-patterns."
---

# Unity Netcode Patterns

Карта «вопрос проектирования → варианты → критерий выбора» для сетевых игр.

Правила применения:

- Сначала ответьте на опросник в `references/decision-matrix.md` (жанр, темп,
  число игроков, чувствительность к читам, хостинг, детерминизм) — только потом
  выбирайте подходы. Решения связаны: топология определяет модель синхронизации,
  та — способы скрытия латентности.
- Подход — инструмент, не цель. Для коопа на 2–4 игрока dedicated+lag comp —
  оверкилл; для соревновательного шутера lockstep — ошибка.
- Разделы ниже — карта; полные разборы с trade-offs — в `references/`.
- Маппинг подходов на конкретные SDK (Mirror, NGO, Fish-Net, Photon) —
  `references/unity-stack.md`.

## Вопрос → варианты → критерий

### Топология и авторитет (`references/architectures.md`)

| Вопрос | Варианты | Когда |
|---|---|---|
| Кто владеет истиной мира | **Authoritative server** / client-authoritative + валидация / распределённая (per-entity ownership) / полностью детерминированная у всех (lockstep, rollback) | Server-auth — почти всегда; client-auth — только доверенные коопы; lockstep/rollback — при доказуемом детерминизме |
| Где крутится сервер | **Dedicated** / listen server (игрок=сервер) / relay+auth sim / peer с host migration | Публичные матчи — dedicated; кооп — listen+relay; соревновательное с relay — dedicated за relay |
| P2P или через сервер | Full mesh / star (host) / всё через сервер | Mesh плохо масштабируется и даёт читы; >4 игроков — сервер |
| Масштаб | Один процесс / зоны-инстансы / шардинг / server mesh | До ~100 в мире — один процесс + interest mgmt; дальше — шардинг |

### Синхронизация состояния (`references/state-sync.md`)

| Вопрос | Варианты | Когда |
|---|---|---|
| Что идёт по сети | **Snapshots + delta** / event replication (RPC-модель) / input-only / полные состояния | Быстрые игры — snapshots; медленные/туr-based — события; RTS/файтинги — input-only |
| Надёжность событий | Reliable ordered / reliable sequenced / unreliable | События, меняющие мир — reliable; частые обновления позиций — unreliable sequenced |
| Сериализация | Reflection-based / кодоген / ручной bitpacking + quantization | Bitpacking при узкой полосе; кодоген (MemoryPack и т.п.) — разумный дефолт |
| Частота | Send rate = tick / ниже с интерполяцией / адаптивный по бюджету | 20–30 Hz часто достаточно при interp; адаптировать под bandwidth |

### Скрытие латентности (`references/latency-hiding.md`)

| Объект | Приём | Когда |
|---|---|---|
| Свой игрок | **Client prediction + reconciliation** / server-auth без prediction | Prediction при twitch-геймплее и ping >30 ms; пошаговое — не нужно |
| Чужие игроки | **Interpolation** (буфер ~2 снапшота) / extrapolation (dead reckoning) | Interp — дефолт; extrap — короткие разрывы, не >250 ms |
| Попадания | **Lag compensation** (rewind) / projectile sim на сервере / client claim + серверная проверка | Hitscan — lag comp; снаряды — симуляция, клиент предсказывает только визуал |
| Вся игра целиком | **Rollback netcode** (GGPO-style) | Файтинги, платформеры 1v1, детерминированная симуляция |

### Время и тик (`references/tick-time.md`)

- Симуляция — фиксированный тик (20/30/60/128 Hz), отделённый от рендер-кадра через accumulator.
- Клиент и сервер синхронизируют часы (offset + drift correction); все инпуты и
  снапшоты маркируются tick-таймстампами — без них невозможны prediction,
  reconciliation и отбраковка устаревших пакетов.
- Input rate, sim tick, snapshot rate, render rate — четыре независимые частоты;
  фиксировать в конфиге, не в коде.

### Транспорт и надёжность (`references/reliability-transport.md`)

| Вопрос | Варианты | Когда |
|---|---|---|
| Протокол | UDP + RUDP-каналы / TCP / QUIC/WebTransport / WebSocket | Игровое состояние — UDP; TCP только для lobby/чат/REST-like; WebTransport — web-клиенты |
| Трафик по каналам | События — reliable ordered; состояние — unreliable sequenced; критика — reliable | Микс каналов — стандарт, не один канал на всё |
| MTU и фрагментация | Держать пакет < MTU (~1200–1400 B), ручной split больших blob | Превышение MTU → фрагментация → каскадные потери |

### Полоса и видимость (`references/interest-management.md`)

- Spatial relevance (зоны/дистанция), accumulated prioritization (Quake-style),
  dormancy для неподвижного, hysteresis на границах зон.
- Bandwidth budget на клиента + адаптивный send rate.
- Одноэкранная арена/маленький мир — interest mgmt не нужен, всё релевантно.

### Ownership и спавн (`references/ownership-spawning.md`)

- Net identity (id + prefab/asset id), владелец vs авторитет — разные оси.
- Спавн — reliable; predicted spawn с placeholder и реконсиляцией id.
- Late-join — initial snapshot + догоняющие события, гейт на загрузку.
- Id reuse через generation counter, не голый инкремент.

### Сессии и подключение (`references/sessions.md`)

- NAT traversal: STUN/TURN/ICE, hole punching (60–80% успеха) → обязателен
  relay-fallback для listen-серверов.
- Матчмейкинг/лобби — отдельный сервис от игровой симуляции.
- Reconnect с session token; host migration — только если миграция состояния
  спроектирована заранее.

### Безопасность (`references/authority-security.md`)

- Never trust client: скорость, телепорты, кулдауны, LoS, range — валидировать
  на сервере; клиент шлёт intent, не результат.
- Не отправлять то, что клиент не должен видеть (интерес-менеджмент = часть
  античита против wallhack).
- Rate limiting, sanity-check таймстампов, отказ от доверия клиентскому времени.

### Детерминизм (`references/determinism.md`)

- Нужен только для lockstep/rollback/replay-by-input: fixed-point math,
  seeded RNG, детерминированный порядок итерации, snapshottable state.
- Physics/Animator/NavMesh/float-математика детерминизм ломают.
- При snapshot-auth детерминизм не требуется — не платите за него без нужды.

### Тестирование (`references/testing-observability.md`)

- Эмуляция сети обязательна: latency/jitter/loss/reorder/duplication —
  без неё код «работает на localhost» и ломается в проде.
- Метрики: RTT, jitter, loss %, prediction-error rate, buffer depth, tick time,
  bytes/s на клиента.
- Тестовые матрицы: localhost → LAN → WAN-эмуляция → реальные сети.

## Антипаттерны (проверять при ревью)

Полный разбор — `references/anti-patterns.md`. Критичные:

- **Client-authoritative state** — клиент сообщает позицию/попадание как факт → читы. Клиент шлёт инпут, сервер считает.
- **Комбинированный host-режим** (один процесс = клиент+сервер, `StartHost` и аналоги) — двойная симуляция, баги «на хосте работает». Только раздельные `StartServer`/`StartClient`.
- **Статики транспорта по всему коду** (`NetworkClient`, `NetworkServer`, `NetworkManager.singleton`, `Transport.active`, `NetworkTime` вне сетевого слоя) — фасады `I*Ops`, иначе нетестируемо и не заменить SDK.
- **Симуляция в Update/по рендер-кадру** — поведение зависит от FPS. Fixed tick.
- **Физика как истина мира** — float-физика недетерминированна между машинами и платформами; рассинхрон и непредсказуемые коррекции.
- **Per-frame RPC / события без снапшота-базиса** — потеря пакета = навсегда рассинхрон.
- **Интерполяция своих / предсказание чужих** — двойная латентность и телепорты.
- **Без seq/tick-stamps** — нельзя отбрасывать устаревшее и делать reconciliation.
- **Поиск объектов сцены и синглтоны для связки net↔sim** — `FindObjectsByType` и `.Instance` в горячем пути; DI/инъекция.
- **Magic numbers сети** (тикрейт, буферы, таймауты в коде) — только конфиг.

## References

`architectures.md` — топологии, модели авторитета, масштабирование.
`state-sync.md` — snapshots/delta, event replication, input-only, сериализация.
`latency-hiding.md` — prediction, reconciliation, interpolation, extrapolation,
lag compensation, rollback.
`tick-time.md` — fixed tick, синхронизация часов, четыре частоты.
`reliability-transport.md` — UDP/RUDP/TCP/QUIC, каналы, MTU, ack, congestion.
`interest-management.md` — relevance, prioritization, budgets, dormancy.
`ownership-spawning.md` — identity, владение/авторитет, спавн, late-join.
`sessions.md` — NAT traversal, relay, лобби, реконнект, host migration.
`authority-security.md` — валидация, античит, rate limiting, info hiding.
`security-checklist.md` — ревью-чеклист для netcode-диффов: что искать,
severity, как эксплуатируется (для reviewer-агентов и самопроверки).
`determinism.md` — требования lockstep/rollback, hash-синки, replay.
`testing-observability.md` — net emulation, метрики, отладочные оверлеи.
`unity-stack.md` — Mirror/NGO/Fish-Net/Photon/LiteNetLib: что где поддержано.
`decision-matrix.md` — опросник + типовые конфигурации по жанрам.
`anti-patterns.md` — таблица «антипаттерн → признак → последствие → лекарство».
