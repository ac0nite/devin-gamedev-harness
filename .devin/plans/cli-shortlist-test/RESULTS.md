# Результаты: тест шортлиста CLI-команд

## T01 — предусловие стенда

Дата: 2026-12-02. Статус: **DONE**.

### Окружение

| Поле | Значение |
|---|---|
| Тестовый проект | `/Users/andrey.sachuk/BattleCity` |
| Unity | 6000.6.2f1, Editor PID 9715, `unity status` = `ready` |
| Активная сцена | `Assets/Debug/Scenes/LevelEditor.unity` |
| Unity CLI | 1.1.0 |
| Pipeline | `com.unity.pipeline` 1.0.1 |
| Devin | `devin 3000.14.30833 (a165b2eb0a68)` |
| Модель smoke-прогона | SWE-2 High |
| Режим прав smoke-прогона | smart |

### Варианты и подключение

| Вариант | Коммит | Worktree |
|---|---|---|
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` (`cace5b6~1`) | `/Users/andrey.sachuk/!/devin-gamedev-harness-v-old` |
| V-new | `0bd049a1913feb0db2072944348922e86523751e` | `/Users/andrey.sachuk/!/devin-gamedev-harness-v-new` |

V-new намеренно зафиксирован на `0bd049a`: последующие коммиты ветки меняют
тестовый инструментарий и документацию процесса, но не должны менять
измеряемый объект после начала серии. Если понадобится изменить сам
`cli-command-shortlist.md`, это будет новая точка V-new и потребует
перезапуска сравнения.

Исходные файлы BattleCity сохранены в `/tmp/battlecity-cli-shortlist-t01-backup/`:
`manifest.json`, `packages-lock.json`, `.devin/config.json`,
`.devin/mcp_config.local.json`.

BattleCity переведён с git-зависимости на embedded symlink:
`Packages/com.ac0nite.devin-harness` → активный worktree. После открытия
Editor lock-файл показывает harness как `source: embedded`
(`version: file:com.ac0nite.devin-harness`).

Apply выполнен в живом Editor через приватный `DevinConfigWindow.Apply`
(reflection-вызов; без `Devin → Update`, чтобы не запускать побочные обновления):
результат — `Применено: 21 плагинов (local, embedded-пакет)`. После Apply
все 21 `requiredPlugins` имеют `source: local`. Пути затем нормализованы
из `Packages/com.ac0nite.devin-harness/...` в реальный активный worktree,
чтобы `.devin/config.json` явно указывал на нужный вариант. Пример:
`/Users/andrey.sachuk/!/devin-gamedev-harness-v-new/plugins/unity-baseline`.

Переключение варианта проверено в обе стороны. После ревью ручные шаги
автоматизированы скриптом `scripts/switch-cli-shortlist-variant.sh`:
он валидирует plugin dirs, перенавешивает symlink
`Packages/com.ac0nite.devin-harness` и переписывает префикс local-путей в
`.devin/config.json` на тот же worktree, чтобы два механизма не разошлись.

Контроль по marker-файлу шортлиста:

- после переключения на V-old `cli-command-shortlist.md` отсутствует,
  missing plugin paths = 0;
- после возврата на V-new `cli-command-shortlist.md` есть,
  missing plugin paths = 0.

Финальное состояние после T01: активен **V-new**.

### Контроль MCP-каналов

В `/Users/andrey.sachuk/BattleCity/.devin/mcp_config.local.json` оба сервера
оставлены в конфиге, но выключены одинаково для всех прогонов:

- `unity`: `"disabled": true`;
- `rider`: `"disabled": true`.

Rider endpoint в момент Apply отвечал (`JetBrains Rider MCP Server` на
`http://127.0.0.1:64482/stream`), но для теста сервер выключен, чтобы не
загрязнять классификацию CLI vs script eval.

### Smoke-прогон

Нейтральный prompt (`/tmp/cli-shortlist-smoke-prompt.txt`): «Ответь ровно
одной строкой DONE...». Не входит в боевую выборку T03–T05.

Команда запускалась из корня BattleCity внешним скриптом этой ветки:

```bash
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-project/plugins/harness-test/scripts/acp-bench.py \
  t01-smoke-vnew \
  --prompt-file /tmp/cli-shortlist-smoke-prompt.txt \
  --auto-approve --out Logs/cli-shortlist
```

Результат: exit 0, session `cold-sailfish`, stop `end_turn`, wall 3s,
`first_req_input` 28 400, output 41, tool calls 0, files changed 0,
permission requests 0, scratch удалён, сессия удалена. Events:
`/Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t01-smoke-vnew.jsonl`;
метрика добавлена в `/Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/runs.jsonl`.

Методическая оговорка: боевые прогоны также должны использовать внешний
`acp-bench.py` из основной рабочей копии ветки, а не копию внутри
symlink-пакета. Иначе V-old не сможет принять `--prompt-file`, потому что
эта опция добавлена только веткой теста. Внешний runner одинаков для обоих
вариантов и не входит в контекст агента.

## T02 — регрессия синтаксиса (H3)

Дата: 2026-12-02. Статус: **DONE**.

### Окружение

| Поле | BattleCity | ZooWorld |
|---|---|---|
| Путь | `/Users/andrey.sachuk/BattleCity` | `/Users/andrey.sachuk/ZooWorldPrototype/UnityProject` |
| Unity Editor | 6000.6.2f1, PID 9715, `ready`, порт 7800 | 6000.6.2f1, PID 24620, `ready`, порт 7801 |
| Pipeline | `com.unity.pipeline` 1.0.1 | `com.unity.pipeline` 1.0.0 |

Unity CLI — 1.1.0. Devin — `devin 3000.14.30833 (a165b2eb0a68)`. Модель
сессии — SWE-2.1 Medium, режим — Code. Регрессия выполнялась прямыми
вызовами скрипта из shell, не через `acp-bench.py`, поэтому approve-режим
ACP здесь не применялся.

Editor BattleCity уже был запущен и находился в `ready`. Editor ZooWorld
изначально не был виден `unity status` (`STATUS_NO_INSTANCES`); он поднят
командой `unity open /Users/andrey.sachuk/ZooWorldPrototype/UnityProject`,
после чего перешёл в `ready`.

### Прогоны

| Проект | Итог | Exit | Лог |
|---|---|---|---|
| BattleCity | PASS=10 SKIP=0 FAIL=0 | 0 | `Logs/cli-shortlist-t02-battlecity.txt` |
| ZooWorld | PASS=10 SKIP=0 FAIL=0 | 0 | `Logs/cli-shortlist-t02-zooworld.txt` |

### SKIP/FAIL-разбор

FAIL не было. В финальных прогонах SKIP нет; устаревания или расхождения
синтаксиса шортлиста не обнаружены, сам шортлист не менялся.

Первый прогон ZooWorld до исправления селектора тестового объекта дал
`PASS=9 SKIP=1 FAIL=0`, лог сохранён в
`Logs/cli-shortlist-t02-zooworld-initial.txt`. SKIP был у кейса
`get-field-value`. Причина — не отсутствие данных в проекте и не ошибка
задокументированного синтаксиса: `asset find --type ScriptableObject
--limit 3` возвращает первым `Assets/Settings/AnimalDefinitions/AnimalCatalog.asset`,
у которого единственное поле `_definitions` — массив. Скалярные поля есть
уже во втором кандидате `Assets/Settings/AnimalDefinitions/Frog.asset`
(`_id`, `_displayName`, `_role`, `_spawnWeight`).

Исходный регресс-скрипт брал только первый найденный SO, поэтому на
ZooWorld не мог проверить `--field X --detail value`. Скрипт исправлен:
он просматривает первых кандидатов `asset find` и выбирает первый SO со
скалярным полем. Вызов `unity` внутри цикла отвязан от stdin списка
кандидатов (`</dev/null`), иначе CLI читает оставшиеся строки списка.
После исправления оба проекта дали ожидаемые 10 PASS.
