# IDE: Rider (ide-rider) — dormant by default

MCP-сервер `rider` пишется в конфиг выключенным (`disabled`): схемы
`mcp__rider__*` не входят в контекст сессии. Дешёвая read-only навигация
по C# доступна всегда — `rider_nav.py` ходит в Rider по HTTP напрямую,
без регистрации MCP: инструкция в `/ide-rider:rider-navigating`
(`--project` обязателен, для «сколько» — `--count`, файлы ради числа
не читать). Нет живого Rider — grep.

Рефакторинг, дебаггер, поиск тестов, профайлер — только после явной
активации: `devin mcp enable rider` и новая сессия (горячей
перезагрузки нет); диагностика и синхронизация порта —
`/ide-rider:rider-connect`. После задачи — `devin mcp disable rider`.
