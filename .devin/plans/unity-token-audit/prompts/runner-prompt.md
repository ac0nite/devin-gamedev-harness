Ты — runner токеновых проб Unity-контура. Задача: выполнить два прогона (u1, u2) через acp-bench против живого Editor проекта BattleCity, строго последовательно, и вернуть пути к артефактам. Анализ НЕ проводить — он будет в другой сессии.

## Контекст

- Промпты проб: `/Users/andrey.sachuk/!/devin-gamedev-harness-v-new/.devin/plans/unity-token-audit/prompts/u1-min-console-check.txt` и `u2-max-editor-verify.txt` там же.
- Проект: `/Users/andrey.sachuk/BattleCity` — живой Unity Editor открыт, harness-плагины подключены через v-new.
- Прогоны бьют по одному и тому же живому Editor, поэтому ПАРАЛЛЕЛЬНО запускать нельзя — только последовательно.

## Pre-flight (обязательно, до первого прогона)

1. `cd /Users/andrey.sachuk/BattleCity && unity status --until-ready` — Editor должен быть ready; если не запущен или компилируется — дождись готовности, не начинай прогоны на нестабильном состоянии.
2. Проверь, что оба MCP выключены: `cat .devin/mcp_config.local.json` — у `unity` и `rider` должно быть `disabled: true`. Если нет — остановись и сообщи, ничего не меняй.
3. `git -C /Users/andrey.sachuk/BattleCity status --short | head` — зафиксируй состояние (там есть известные пользовательские изменения, их не трогать).

## Прогоны

Из корня `/Users/andrey.sachuk/BattleCity`, по очереди:

```
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-v-new/plugins/harness-test/scripts/acp-bench.py u1-min --prompt-file /Users/andrey.sachuk/!/devin-gamedev-harness-v-new/.devin/plans/unity-token-audit/prompts/u1-min-console-check.txt --out Logs/unity-token-audit --auto-approve
```

дождаться завершения, затем:

```
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-v-new/plugins/harness-test/scripts/acp-bench.py u2-max --prompt-file /Users/andrey.sachuk/!/devin-gamedev-harness-v-new/.devin/plans/unity-token-audit/prompts/u2-max-editor-verify.txt --out Logs/unity-token-audit --auto-approve
```

u2 входит в Play Mode и гоняет EditMode-тесты — это долго, десятки минут допустимы, не прерывай runner по таймауту без признаков зависания (нет новых событий в events-файле > 10 минут).

## После каждого прогона

- Проверь в `Logs/unity-token-audit/events-<label>.jsonl`: `stop_reason=end_turn`, сессия завершилась `DONE` (если агент не написал DONE — зафиксируй как есть, не перезапускай).
- Строка в `Logs/unity-token-audit/runs.jsonl` появилась.

## Ограничения

- Ничего не менять в BattleCity и в harness-репозиториях; не коммитить; не править конфиги.
- Если прогон падает инфраструктурно (connection error, не стартовала сессия) — один перезапуск с суффиксом `-retry`; лог упавшей попытки не удалять.
- Если внутри пробы агент что-то сломал в проекте — не чини сам, зафиксируй `git status` после прогона и сообщи.

## Финальный ответ

Краткая таблица: label, exit runner'а, наличие DONE, путь к events-файлу, wall time — плюс отклонения от процедуры, если были. Без анализа токенов и поведения.
