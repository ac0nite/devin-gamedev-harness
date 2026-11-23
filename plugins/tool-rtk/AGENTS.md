# Tool: rtk (tool-rtk)

PreToolUse-хук переписывает read-only exec-команды через [rtk](https://github.com/rtk-ai/rtk)
— прокси, сокращающий вывод CLI для экономии токенов input. Бинарь `rtk-oss`
(Apache-2.0) ставится и обновляется из меню `Devin →` (одно подтверждение,
проверка SHA-256 ассета релиза, пин — `pinnedVersion` в `catalog.json`);
статус и удаление — там же. Нет бинаря — хук no-op, сессия не ломается.

Подменяются только безусловно read-only команды, deny/ask-правила
конфигов отключают подмену; `permissionDecision` хук не выставляет —
права и подтверждения решает Devin (код 3 `rtk rewrite` подменяется
без ask: канала подтверждения в PreToolUse нет). Белый список,
deny/ask-контур и протокол `rtk rewrite` — `SOURCE.md`.
