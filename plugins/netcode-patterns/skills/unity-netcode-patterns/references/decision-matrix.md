# Опросник и типовые конфигурации

## Опросник — отвечать до выбора подходов

1. **Жанр и темп**: twitch (шутер, платформер) / средний (ARPG, кооп) /
   медленный (пошаговый, карточный)?
2. **Игроков в сессии**: 1v1 / 2–8 / десятки / MMO?
3. **Чувствительность к читам**: соревновательный / кооп-доверенный / соло-кооп?
4. **Хостинг**: есть бюджет на dedicated / только клиентские машины / relay-облако?
5. **Детерминизм достижим?** (сеточный/фиксированный мир — да; физика и
   аниматоры в sim — нет)
6. **Платформы**: мобильные (переменная сеть, NAT) / PC / web (WebTransport)?
7. **Сессия**: короткая матчевая / длинная персистентная? Важен ли reconnect?
8. **Целевой сетевой профиль**: LAN / типичный интернет / мобильный 3G?

## Типовые конфигурации

### Кооп 2–4, доверенные игроки (тип «Battle City вдвоём»)

- Listen server + relay-fallback (или dedicated при наличии).
- Server-auth, snapshots 20–30 Hz + reliable события.
- Prediction своего игрока, интерполяция чужих; lag comp — только если hitscan.
- Сеточный мир → движение дискретно, reconciliation — snap к клетке.
- Минимум: фасад над SDK, fixed tick, NetworkConfig — без interest mgmt,
  без шардинга.

### Соревновательный шутер

- Dedicated + server-auth + lag comp (rewind ≤ 300 ms).
- Snapshots 30–60 Hz, interp 100 ms, prediction полный.
- Interest mgmt (PVS/distance), bandwidth budgets.
- Валидация движения, rate limits, session tokens, анти-wallhack через
  info hiding.

### Файтинг / 1v1 платформер

- Rollback (GGPO-style): детерминированная sim, input delay 2–4 кадра,
  save/restore состояния.
- P2P direct (мало игроков) + relay fallback.
- Hash-sync для обнаружения десинков.

### RTS / много юнитов

- Deterministic lockstep (input-only по сети) при достижимом детерминизме;
  иначе server-auth snapshots с агрессивным интерес-менеджментом.
- P2P star или relay; barrier-логика и паузы при лагере.

### Пошаговая / карточная

- Reliable ordered события — всё; prediction/interp не нужны.
- Server-auth, turn tokens, допустим TCP/WebSocket.
- Reconnect + восстановление полного состояния — критично (длинные сессии).

### MMO / большой мир

- Шардинг по зонам, AOI/interest mgmt обязателен, dormancy.
- Event replication + snapshots для ближней зоны; низкий тик (10–20 Hz).
- Отдельные сервисы: auth, chat, persistence — не в игровом процессе.

### VR / физический конструктор

- Per-entity ownership (владелец пишет физический объект) + серверная
  ретрансляция; миграция ownership при перехвате.
- Высокий send rate на мелкие объекты с агрессивным interest mgmt.

## Анти-цели — когда НЕ надо

- Соло-игра «на будущее сделаем сетевую» — netcode-first искажает всю
  архитектуру; закладывайте чистую симуляцию и роли, а транспорт — потом.
- Полный rollback для игры с Physics-зависимым миром — детерминизм
  недостижим без переписывания sim.
- Dedicated-инфраструктура для прототипа на 2 игроков — сначала listen+relay.
