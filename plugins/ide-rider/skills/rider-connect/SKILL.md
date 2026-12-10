---
name: rider-connect
description: >
  Активация и подключение Rider MCP: снять disabled, найти реальный порт,
  прописать в .devin/mcp_config.local.json, проверить ответ endpoint'а.
  Использовать для активации Rider-инструментов (рефакторинг, дебаггер,
  профайлер) и когда mcp__rider__* недоступны, MCP не подключается, сменился
  порт или MCP только что включён. Триггер: «активируй rider», «rider mcp
  не работает», «синхронизируй порт», «tools not appearing»,
  «Unable to determine the target project».
triggers:
  - user
  - model
allowed-tools:
  - exec
  - read
  - edit
activation:
  class: manual
  priority: 40
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Rider Connect — активация и синхронизация MCP-порта

Сервер `rider` по умолчанию записан в конфиг выключенным
(`"disabled": true`) — это dormant-режим плагина, а не поломка:
схемы `mcp__rider__*` не тратят контекст, пока инструменты не нужны.
Активация = снять флаг + дать живой endpoint; деактивация после
задачи = `devin mcp disable rider`.

Порт Rider MCP машинно-локальный: по умолчанию вычисляется как
`64342 + смещение продукта (Rider = 140)` → `64482`, а при ручной смене
в Settings → AI → MCP Server сохраняется в
`<config>/options/mcpServer.xml` опцией `mcpServerPort`. Задача —
найти реальный живой endpoint и зафиксировать его в конфиге проекта.

## Процедура

1. Прочитай текущую запись: `.devin/mcp_config.local.json`, затем
   `.devin/mcp_config.json` → `mcpServers.rider`. Если запись есть
   с `"disabled": true` — сними флаг (`devin mcp enable rider` или
   правкой), иначе сервер пропускается при старте сессии. Если записи
   нет — создай по шагу 4 и сразу без `disabled`, раз активация
   запрошена явно.

2. Собери кандидатов (по порядку):
   - `url` из существующей записи (шаг 1), если есть;
   - кастомные порты из `options/mcpServer.xml`: опция
     `name="mcpServerPort" value="N"` → `http://127.0.0.1:N/stream`.
     Корень конфига JetBrains:
     macOS `~/Library/Application Support/JetBrains/Rider*/options/`,
     Windows `%APPDATA%\JetBrains\Rider*\options\`,
     Linux `~/.config/JetBrains/Rider*/options/` — бери все `Rider*`;
   - дефолт: `http://127.0.0.1:64482/stream`.

3. Пробей кандидатов по порядку — POST `initialize`:
   `{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"rider-connect","version":"1"}}}`
   с заголовками `Content-Type: application/json` и
   `Accept: application/json, text/event-stream`, таймаут ~2 с.
   Живой ответ — JSON или SSE (`data:`-строка) с `result.serverInfo`.
   Проверь, что `serverInfo.name` содержит `Rider` — на порту может
   отвечать чужой MCP/сервис. Первый живой кандидат — итоговый url.

4. Запиши итог в `.devin/mcp_config.local.json`:
   `mcpServers.rider = {"url": "<url>", "transport": "http"}` —
   сохрани прочие серверы и сторонние поля записи (`disabled`,
   `disabledTools`). Файл machine-local и gitignored — правь смело.

5. Проверь регистрацию: `devin mcp list` / `devin mcp get rider`
   должны показать сервер с новым url. MCP-подключение применяется
   при старте сессии Devin — горячей перезагрузки нет: в текущей
   сессии `mcp__rider__*` появятся только если сервер уже был
   сконфигурирован на старте. Живость подтверждает probe из шага 3 —
   сообщи её честно, без «на глаз».

## Endpoint жив, но вызовы падают

- Вызов отклонён как disabled → инструмент скрыт `disabledTools` каталога
  (см. `.devin/mcp_config.local.json`). `references/toolset.json`
  перечисляет все инструменты сервера, включая скрытые — источник истины
  о доступности: живой список `tools/list` или фактический вызов.
- Endpoint отвечает на probe, `mcp__rider__*` видны, но вызовы падают
  с `Unable to determine the target project` при явно сформированных
  аргументах и проверенном `rootFolder` → сервер исправен, причина в
  клиенте/модели (аргументы не доходят). Порт и конфиг не трогать —
  сообщить пользователю.

## Если никто не ответил

- Нет каталога `Rider*` в JetBrains-конфиге → «Rider не найден на
  этой машине — укажите url вручную или установите Rider».
- `enableMcpServer=false` в `mcpServer.xml` → «MCP выключен:
  Settings → AI → MCP Server → Enable MCP Server, затем повторите».
- Включён, но все probe молчат → «Rider не запущен — откройте
  солюшен в Rider, дождитесь индексации, повторите скилл».
- Несколько запущенных Rider = несколько портов: если живой endpoint
  отвечает чужим солюшеном — закройте лишние инстансы.
- Запись в конфиг всё равно оставь (existing или дефолт) — при
  поднятии Rider на дефолтном порту она заработает сама.

## Правила

- Порт не угадывать — источники: конфиг проекта, `mcpServer.xml`,
  вычисленный дефолт; каждый кандидат — через реальный probe.
- Не затирай чужие серверы и поля в `mcp_config.local.json`.
- `devin mcp enable/disable` — механизм активации/деактивации, но не
  «перезапуск» подключения: флаг применяется на следующей сессии,
  живое переподключение не поддержано. Не используй его как способ
  починить зависшее соединение внутри текущей сессии.
- Активация завершена — сообщи честно: инструменты появятся в новой
  сессии; read-only навигация доступна уже сейчас через `rider_nav.py`
  (ему регистрация MCP не нужна). После завершения rider-задач
  напомни про `devin mcp disable rider` — возврат в dormant-режим.
