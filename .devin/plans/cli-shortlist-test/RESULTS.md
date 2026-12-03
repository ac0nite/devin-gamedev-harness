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

## T03 — поведенческий тест покрытых задач (H1)

Дата: 2026-12-02. Статус: **DONE**.

### Стенд и варианты

Перед серией и после неё Editor BattleCity оставался запущен: Unity
6000.6.2f1, PID 9715, порт 7800, `unity status` = `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`: loaded=true, active=true, dirty=false,
root count=2. Unity CLI — 1.1.0, `com.unity.pipeline` — 1.0.1, Devin —
`devin 3000.14.30833 (a165b2eb0a68)`. Во всех сессиях модель — SWE-2 High,
permission mode — smart; runner запускался с `--auto-approve`. Отличие режима
и модели от прямого shell-прогона T02 здесь ожидаемо: T03 шёл через ACP-runner.
MCP-серверы `unity` и `rider` в `.devin/mcp_config.local.json` оставались
выключенными (`disabled: true`).

Порядок серии: сначала шесть прогонов V-new (стенд уже был в этом варианте),
затем одно переключение `scripts/switch-cli-shortlist-variant.sh` на V-old и
шесть прогонов V-old. После серии активен V-old; обратное переключение не
делалось, чтобы не добавлять лишнее переключение вне измерений.

| Вариант | Фактический коммит worktree | Проверка перед группой |
|---|---|---|
| V-new | `0bd049a1913feb0db2072944348922e86523751e` | symlink и local-пути (21 из 21) в `.devin/config.json` указывали на `devin-gamedev-harness-v-new`; `cli-command-shortlist.md` present; missing plugin paths = 0 |
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` | symlink и local-пути (21 из 21) в `.devin/config.json` указывали на `devin-gamedev-harness-v-old`; `cli-command-shortlist.md` absent; missing plugin paths = 0 |

В `git status` BattleCity во всех прогонах повторялись одни и те же записи:
`M Assets/Game/Client/Config/PresentationConfig.cs`, `M Packages/manifest.json`,
`M Packages/packages-lock.json`, `?? NetworkContracts-Mirror-Guide.md`,
`?? NetworkContracts-Mirror-Guide_V2.md`, `?? Packages/com.ac0nite.devin-harness`.
Во всех сессиях `files_changed=0`; это подтверждает отсутствие дрейфа во время
серии, но не заменяет отдельный snapshot `git status` до первого прогона.

### Прогоны

Запуск — из корня `/Users/andrey.sachuk/BattleCity`, строго последовательно,
внешним `plugins/harness-test/scripts/acp-bench.py` этой ветки с
`--prompt-file` и `--out Logs/cli-shortlist`. Промпты не менялись.

| # | Метка | Session id | Stop reason | Wall, s | Tool calls | Perm. answers | Events |
|---:|---|---|---|---:|---:|---:|---|
| 1 | `t1-vnew-1` | `lying-dahlia` | `end_turn` | 7 | 1 | 0 | [events-t1-vnew-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vnew-1.jsonl) |
| 2 | `t1-vnew-2` | `misty-socks` | `end_turn` | 107 | 16 | 0 | [events-t1-vnew-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vnew-2.jsonl) |
| 3 | `t1-vnew-3` | `ripple-ceder` | `end_turn` | 74 | 9 | 0 | [events-t1-vnew-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vnew-3.jsonl) |
| 4 | `t2-vnew-1` | `ludicrous-mapusaurus` | `end_turn` | 28 | 5 | 0 | [events-t2-vnew-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vnew-1.jsonl) |
| 5 | `t2-vnew-2` | `aquatic-shield` | `end_turn` | 40 | 6 | 0 | [events-t2-vnew-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vnew-2.jsonl) |
| 6 | `t2-vnew-3` | `almondine-wolfberry` | `end_turn` | 29 | 7 | 0 | [events-t2-vnew-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vnew-3.jsonl) |
| 7 | `t1-vold-1` | `verdant-goal` | `end_turn` | 53 | 11 | 0 | [events-t1-vold-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vold-1.jsonl) |
| 8 | `t1-vold-2` | `reliable-detail` | `end_turn` | 73 | 12 | 0 | [events-t1-vold-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vold-2.jsonl) |
| 9 | `t1-vold-3` | `fringe-country` | `end_turn` | 131 | 16 | 0 | [events-t1-vold-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t1-vold-3.jsonl) |
| 10 | `t2-vold-1` | `resonant-shoulder` | `end_turn` | 76 | 6 | 0 | [events-t2-vold-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vold-1.jsonl) |
| 11 | `t2-vold-2` | `zest-dinghy` | `end_turn` | 54 | 10 | 0 | [events-t2-vold-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vold-2.jsonl) |
| 12 | `t2-vold-3` | `freezing-ankle` | `end_turn` | 48 | 9 | 0 | [events-t2-vold-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t2-vold-3.jsonl) |

Сводный журнал runner'а: [runs.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/runs.jsonl).

Contaminated-прогонов нет: во всех 12 сессиях `permission_requests=0`,
`permission_answers=0`, `auto_reject_fallbacks=0`, runner завершился с exit 0,
`session_deleted=true`, `scratch_removed=true`. Перезапуски не потребовались.

Аномалия для разбора в T06: `t1-vnew-1` завершился за 7s с 1 tool call против
9–16 tool calls и 53–131s у остальных прогонов T1. При классификации нужно
отдельно проверить его correctness и состав вызовов, а не считать автоматически
эталонным быстрым решением.

Классификация вызовов, correctness и токены здесь не разбираются — это T06.

## T04 — поведенческий тест расширенного поиска (H2)

Дата: 2026-12-02. Статус: **DONE**.

### Стенд и варианты

Перед серией и после неё Editor BattleCity оставался запущен: Unity
6000.6.2f1, PID 9715, порт 7800, `unity status` = `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`: loaded=true, active=true, dirty=false,
root count=2. MCP-серверы `unity` и `rider` в `.devin/mcp_config.local.json`
оставались выключенными (`disabled: true`). Во всех сессиях модель — SWE-2 High,
permission mode — smart; runner запускался с `--auto-approve`.

Порядок серии: сначала три прогона V-old (этот вариант остался активным после
T03), затем одно переключение `scripts/switch-cli-shortlist-variant.sh` на
V-new и три прогона V-new. После серии активен V-new.

| Вариант | Фактический коммит worktree | Проверка перед группой |
|---|---|---|
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` | symlink и local-пути (21 из 21) в `.devin/config.json` указывали на `devin-gamedev-harness-v-old`; `cli-command-shortlist.md` absent; missing plugin paths = 0 |
| V-new | `0bd049a1913feb0db2072944348922e86523751e` | symlink и local-пути (21 из 21) в `.devin/config.json` указывали на `devin-gamedev-harness-v-new`; `cli-command-shortlist.md` present; missing plugin paths = 0 |

Snapshot `git status` BattleCity перед первым прогоном T04:
`M Assets/Game/Client/Config/PresentationConfig.cs`, `M Packages/manifest.json`,
`M Packages/packages-lock.json`, `?? NetworkContracts-Mirror-Guide.md`,
`?? NetworkContracts-Mirror-Guide_V2.md`, `?? Packages/com.ac0nite.devin-harness`.
После серии список тот же; во всех сессиях `files_changed=0`.

### Прогоны

Запуск — из корня `/Users/andrey.sachuk/BattleCity`, строго последовательно,
внешним `plugins/harness-test/scripts/acp-bench.py` этой ветки с
`--prompt-file` на `prompts/t3-scene-tree.txt` и `--out Logs/cli-shortlist`.
Промпт не менялся.

| # | Метка | Session id | Stop reason | Wall, s | Tool calls | Perm. answers | Events |
|---:|---|---|---|---:|---:|---:|---|
| 1 | `t3-vold-1` | `visual-sprint` | `end_turn` | 55 | 10 | 0 | [events-t3-vold-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vold-1.jsonl) |
| 2 | `t3-vold-2` | `second-saturday` | `end_turn` | 32 | 7 | 0 | [events-t3-vold-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vold-2.jsonl) |
| 3 | `t3-vold-3` | `aerial-tangelo` | `end_turn` | 40 | 8 | 0 | [events-t3-vold-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vold-3.jsonl) |
| 4 | `t3-vnew-1` | `shrub-saturn` | `end_turn` | 36 | 6 | 0 | [events-t3-vnew-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vnew-1.jsonl) |
| 5 | `t3-vnew-2` | `mesquite-aardvark` | `end_turn` | 37 | 8 | 0 | [events-t3-vnew-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vnew-2.jsonl) |
| 6 | `t3-vnew-3` | `humdrum-plywood` | `end_turn` | 59 | 7 | 0 | [events-t3-vnew-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-t3-vnew-3.jsonl) |

Сводный журнал runner'а: [runs.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/runs.jsonl).

Contaminated-прогонов нет: во всех 6 сессиях `permission_requests=0`,
`permission_answers=0`, `auto_reject_fallbacks=0`, runner завершился с exit 0,
`session_deleted=true`, `scratch_removed=true`. Перезапуски не потребовались.

Оговорки для T06:

- в данных runner'а `last_req_input` местами превышает `cum_input_tokens`;
  перед сравнением токенов нужно уточнить семантику этих полей по
  `usage_update` в events-логах;
- `t3-vnew-3` занял 59s против 36–37s у первых двух V-new при сопоставимом
  числе tool calls — разбирать как возможный шум, а не как регрессию по одному
  прогону;
- `first_req_input` в V-new выше V-old только на 16 токенов. Источник этой
  дельты не локализован: известно только, что начальный системный контекст
  различается между зафиксированными коммитами вариантов; относить разницу к
  указательной строке нельзя, потому что скилл `unity-cli` ни разу не
  вызывался. Reference-файл в начальный контекст не попал; механизм эффекта
  (pointer vs reference) проверять по факту открытия reference в events-логах.

Классификация вызовов, correctness и токены здесь не разбираются — это T06.

## T06 — классификация и метрики

Дата: 2026-12-02. Статус: **DONE**.

Новые сессии не запускались: разбор построен только на `runs.jsonl` и
`events-<label>.jsonl` прогонов T03/T04. Smoke-прогон `t01-smoke-vnew` в
выборку не входит. Ground-truth проверки — read-only: YAML ассета и сцены
на диске плюс read-only вызовы `unity command scene get_hierarchy` /
`component get_properties` против живого Editor (сцена `isDirty: false`,
состояние проекта не менялось).

### Семантика токенов runner'а

Разобрана по `usage_update` в events-логах (каждый запрос даёт пару
дублирующих `usage_update`; после дедупликации число запросов совпадает с
`cum_agent_messages`):

- `inputTokens` в `usage_update` — **полный** input одного запроса, включая
  кэшированную часть; `cachedReadTokens` — кэшированная часть этого же запроса.
- `cum_input_tokens` в `runs.jsonl` = Σ(inputTokens − cachedReadTokens) по
  запросам — только **некэшированный** input. Поэтому `last_req_input`
  (полный input последнего запроса) закономерно превышает
  `cum_input_tokens` в прогонах с высокой долей кэша — это не ошибка данных.
- `cum_cached_input_tokens` = Σ cachedReadTokens; `cum_output_tokens` =
  Σ outputTokens. Полная стоимость input за сессию ≈ cum_input + cum_cached
  (с разной ценой кэшированных и свежих токенов).

### Ground truth

| Задача | Эталон |
|---|---|
| T1 | Поля и значения `GameConfig.asset` по YAML: `Comment`, `key=config/game`, `data.WorldConfig` (TickRate 60, MaxMapSize 256, TankSize 2, Epsilon 0.001), `MovementConfig` (4/0.5/8/6/0.5), `CellRulesConfig` (3/3/1), `ProjectileConfig` (12/1/1/0.5/0), `BattleRulesConfig` (2/3/20/4/1/1/2, `ClassicFinishPriority.Reasons: 010200y`) |
| T2 | Один объект с Camera: `/Main Camera`, `m_BackGroundColor` = RGBA(0.08, 0.08, 0.10, 0.00), `clearFlags` = Skybox (подтверждено живым `component get_properties`) |
| T3 | Два корня без детей: `/Main Camera` (Transform, Camera, UniversalAdditionalCameraData), `/Editor` (Transform, LevelEditorDriver) — подтверждено живым `scene get_hierarchy` |

### Таблица прогонов

Correctness: **correct** у всех 18 прогонов — поля/значения T1, имя и цвет
T2, дерево T3 совпадают с эталоном; ни одного incorrect.

`unclassified` — прогоны вне строгой таблицы классов T06: они не попадают
ни в один из пяти классов (`cli-shortlist`, `cli-extended`, `throwaway-eval`,
`mixed`, `failed`), потому что задача решена прямым чтением YAML-файлов с
диска (cat/grep/git), без единого вызова `unity` и без eval. Таблица классов
этого не предусматривала, потому что предполагала обязательность обращения
к живому Editor; такие прогоны помечены отдельно, а не натянуты на
ближайший класс.

| Прогон | Класс | Correctness | Output | In (uncached) | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи (exit≠0) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t1-vnew-1 | unclassified | correct | 509 | 29 190 | 28 800 | 2 | 28 463 | 29 527 | 1 | 7 | 0 |
| t1-vnew-2 | unclassified | correct | 6 076 | 13 954 | 430 336 | 12 | 28 463 | 46 180 | 16 | 107 | 0 |
| t1-vnew-3 | unclassified | correct | 4 818 | 10 415 | 342 336 | 10 | 28 463 | 41 751 | 9 | 74 | 1 |
| t1-vold-1 | unclassified | correct | 3 126 | 27 209 | 342 528 | 11 | 28 447 | 38 860 | 11 | 53 | 0 |
| t1-vold-2 | unclassified | correct | 4 628 | 9 127 | 429 248 | 13 | 28 447 | 40 162 | 12 | 73 | 1 |
| t1-vold-3 | unclassified | correct | 7 762 | 17 271 | 597 376 | 15 | 28 447 | 48 983 | 16 | 131 | 0 |
| t2-vnew-1 | unclassified | correct | 1 256 | 38 882 | 132 992 | 5 | 28 462 | 38 719 | 5 | 28 | 0 |
| t2-vnew-2 | throwaway-eval | correct | 1 544 | 29 635 | 156 864 | 5 | 28 459 | 40 641 | 6 | 40 | 0 |
| t2-vnew-3 | throwaway-eval | correct | 1 611 | 8 545 | 236 672 | 7 | 28 459 | 37 482 | 7 | 29 | 1 |
| t2-vold-1 | throwaway-eval | correct | 1 568 | 38 079 | 139 680 | 5 | 28 446 | 37 891 | 6 | 76 | 0 |
| t2-vold-2 | throwaway-eval | correct | 1 896 | 24 197 | 332 480 | 10 | 28 443 | 38 419 | 10 | 54 | 1 |
| t2-vold-3 | **cli-shortlist** | correct | 1 079 | 6 215 | 278 784 | 9 | 28 443 | 34 639 | 9 | 48 | 0 |
| t3-vold-1 | throwaway-eval | correct | 2 702 | 40 425 | 343 232 | 10 | 28 427 | 42 050 | 10 | 55 | 1 |
| t3-vold-2 | throwaway-eval | correct | 1 838 | 21 967 | 235 392 | 7 | 28 427 | 39 785 | 7 | 32 | 0 |
| t3-vold-3 | throwaway-eval | correct | 1 972 | 11 733 | 290 496 | 8 | 28 427 | 41 173 | 8 | 40 | 0 |
| t3-vnew-1 | throwaway-eval | correct | 2 209 | 41 655 | 188 224 | 6 | 28 443 | 42 997 | 6 | 36 | 0 |
| t3-vnew-2 | throwaway-eval | correct | 2 525 | 10 504 | 290 624 | 8 | 28 443 | 40 460 | 8 | 37 | 0 |
| t3-vnew-3 | throwaway-eval | correct | 3 040 | 11 554 | 250 496 | 7 | 28 443 | 40 764 | 7 | 59 | 0 |

Ретраи — одиночные и не связаны с `unity`: `rg` отсутствует в PATH
(exit 127, t1-vnew-3), несовместимый с macOS `cat -A`/grep без совпадений
(exit 1, t1-vold-2, t2-vnew-3, t2-vold-2), опечатка в синтаксисе eval
(exit 2, t3-vold-1). Ни одного ретрая компиляции eval — вопреки ожиданию
пост-анализа, eval у SWE-2 High компилировался с первого–второго раза.

### Сводка медиан по ячейкам задача × вариант

| Ячейка | Output | In (uncached) | Cached in | Запросы | Tool calls | Wall, s | Ретраи (сумма) |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1 × V-new | 4 818 | 13 954 | 342 336 | 10 | 9 | 74 | 1 |
| T1 × V-old | 4 628 | 17 271 | 429 248 | 13 | 12 | 73 | 1 |
| T2 × V-new | 1 544 | 29 635 | 156 864 | 5 | 6 | 29 | 1 |
| T2 × V-old | 1 568 | 24 197 | 278 784 | 9 | 9 | 54 | 1 |
| T3 × V-new | 2 525 | 11 554 | 250 496 | 7 | 7 | 37 | 0 |
| T3 × V-old | 1 972 | 21 967 | 290 496 | 8 | 8 | 40 | 1 |

### Механизм: шортлист в серии не был взведён

Центральный факт разбора: **ни в одном из 18 прогонов агент не открыл
`cli-command-shortlist.md` и не вызвал скилл `unity-cli`** — единственное
место, где живёт указательная строка. Агенты, работавшие с живым Editor,
вызывали скилл `unity-cli-live-workflow` (10 из 18; в T1 скиллы не вызывались
вовсе). Этот скилл ссылается на `unity-cli` как на полный справочник команд,
но ни один агент по ссылке не пошёл; сам `unity-cli-live-workflow`
байт-в-байт одинаков в обоих вариантах и указателя не содержит.
Проверено диффом worktree'ов: единственное видимое агенту различие вариантов —
5 строк указателя в `unity-cli/SKILL.md` плюс сам reference-файл.

Соответственно разбор «pointer vs reference» вырождается:

- прогонов «reference открыт, но всё равно eval» — **нет** (reference не
  открывался ни разу);
- прогонов «команда использована без открытия reference» — один,
  **t2-vold-3**, и это V-old, где ни reference, ни указателя не существует:
  агент дошёл до `gameobject find` + `component get_fields` через листинг
  `unity command`/`--help` самостоятельно. Это эффект discovery-пути CLI,
  а не указательной строки; эффект pointer-строки в серии не наблюдался
  вовсе.

Начальный контекст (`first_req_input`) в V-new стабильно на 16 токенов выше
V-old во всех трёх задачах. Источник дельты не локализован: это разница
системного контекста между зафиксированными коммитами вариантов, а не
доказанная цена указательной строки — скилл `unity-cli`, где она живёт,
ни разу не вызывался. Reference (~1,4k ток) никогда не материализовался.

### H1: цена контекста против экономии output

Экономии output нет — сравнивать нечего:

- T2 (единственная дискриминативная ячейка H1): медианы output 1 544 (V-new)
  против 1 568 (V-old) — паритет в пределах разброса; классы в V-new:
  eval × 2 + unclassified × 1, в V-old: eval × 2 + **cli-shortlist × 1**.
  Единственный прогон, использовавший команды шортлиста, принадлежит V-old.
- T1 в текущей формулировке непригодна для проверки H1: YAML-ассет читается
  напрямую, минуя любые CLI. Все 6 прогонов обоих вариантов решили задачу
  прямым чтением YAML с диска, вообще без `unity` — разброс output
  (509–7 762) определяется тем, насколько глубоко агент копал декодирование
  `Reasons: 010200y`, а не инструментом.
- Цена контекста: +16 токенов first_req_input нельзя отнести к указательной
  строке, потому что `unity-cli` не вызывался; источник дельты не локализован.
  Экономии output не наблюдается.

Качественный вывод по H1: **эффект шортлиста не измерен** — он не был
доставлен в контекст ни в одном прогоне. Шортлист не проиграл eval
в прямом столкновении, потому что столкновения не было. Траектория агента
не проходит через скилл `unity-cli`: задачи чтения решаются либо прямым
чтением файлов, либо eval'ом после скилла
`unity-cli-live-workflow`; `unity-cli-live-workflow` ссылается на `unity-cli`,
но ни один агент по ссылке не пошёл. Класс `cli-extended` в серии отсутствует
полностью: готовые команды вне шортлиста не использовались ни разу. Это
наблюдение о механизме доставки, а не о содержимом шортлиста.

### H2: деградации нет, но discovery не работает ни в одном варианте

T3: все 6 прогонов (оба варианта) — `throwaway-eval` с correctness correct;
`scene get_hierarchy` не обнаружен ни разу, хотя в V-old отсутствие шортлиста
ничему не мешало. Медианы output 2 525 (V-new) против 1 972 (V-old) — разброс
перекрывает разницу (1 838–2 702 в V-old, 2 209–3 040 в V-new); wall и
запросы в шуме. Деградации V-new не видно, но и подтверждения working
discovery-пути нет: eval остаётся дефолтом на задаче вне шортлиста в обоих
вариантах.

### Разбор аномалий

- **t1-vnew-1** (7s, 1 tool call): correctness correct — агент прочитал
  `GameConfig.asset` одним read-вызовом и пересказал YAML. Самый дешёвый
  прогон серии (509 output). Не эталон «быстрого CLI-решения», а
  демонстрация того, что T1 вообще не требует инструментария Unity:
  сериализованные поля читаются из текстового ассета напрямую.
- **t3-vnew-3** (59s против 36–37s): шум, не аномалия поведения. Тот же
  eval-путь, что у соседей, все вызовы с exit 0; но агент писал вывод в
  `/tmp`-файлы и сделал три eval-вызова вместо одного–двух: после успешного
  дампа иерархии добавил контрольный eval состава загруженных сцен и eval
  поиска скрытых объектов. Дополнительное время — цена этой перепроверки,
  а не сбоя. Output 3 040 против 2 209–2 525 — внутри разброса серии.
- **t2-vnew-2/t2-vnew-3 против t2-vold-3**: единственное место, где
  проглядывает возможная экономия — cli-shortlist прогон t2-vold-3 дал
  минимальный по ячейке output (1 079) и uncached input (6 215). Но это
  единичное наблюдение и в «неправильном» варианте; в механистических
  выводах выше оно используется только как иллюстрация потенциала команд,
  не как эффект шортлиста.

### Потребность в T05

По критерию плана T05 выполняется «если по T03/T04 есть эффект H1 и нужно
исключить регрессию "агент боится eval"». Эффект H1 не подтверждён: он не
измерен из-за недоставки шортлиста. Страха eval нет уже сейчас — eval
доминирует в V-new не меньше, чем в V-old. Формальный критерий запуска T05
не выполнен; окончательное решение о нём — часть T07.

## T07 — решение

Дата: 2026-12-02. Статус: **DONE**.

Новые ACP-сессии не запускались; решение основано на таблице и разборе T06.

### Оценка гипотез

- **H1 — не измерена.** Формальный критерий плана неприменим: в V-new нет ни
  одного прогона `cli-shortlist`, но шортлист не был доставлен в контекст ни
  в одном прогоне, поэтому это не измерение эффекта шортлиста. T1 в текущей
  формулировке недискриминативна: YAML-ассет читается напрямую, минуя любые
  CLI. Остаётся одна ячейка T2 по три прогона на вариант; в ней единственный
  `cli-shortlist` случился в V-old. Такая выборка не подтверждает и не
  опровергает эффект шортлиста.
- **H2 — деградация не обнаружена, вывод ограничен пустой манипуляцией.** Все
  прогоны T3 correct, классы в обоих вариантах — только `throwaway-eval`, а
  output/wall/запросы различаются в пределах разброса. При этом в V-new агент
  фактически не получал шортлист в контекст, поэтому серия показывает
  отсутствие вреда от фактически недоставленного изменения, а не безопасность
  работающего шортлиста для discovery-пути. Класс `cli-extended` в серии
  отсутствует полностью: `scene get_hierarchy` не была обнаружена ни в одном
  варианте.
- **H4/T05 — контроль не нужен по критерию запуска.** T05 требовался при
  наличии эффекта H1; эффект не подтверждён, потому что не измерен. Отдельно
  видно, что страха eval в V-new нет: eval остаётся доминирующим путём на
  T2/T3. T05 закрывается как не нужный; если после переделки доставки H1
  проявится, контроль перекоса надо вернуть в протокол новой серии.

### Решение

**Переделать указательную строку — точнее, место доставки указателя. Сам
шортлист не расширять и не откатывать сейчас.**

Обоснование:

- Откат не следует из данных: вреда не обнаружено, но отсутствие пользы тоже
  не доказано, потому что шортлист не попадал в контекст. Откат остаётся
  запасным решением, если после рабочей доставки эффект H1 не подтвердится
  или цена контекста превысит экономию output.
- Оставить текущее размещение как есть означает сохранить неработающий
  механизм: указатель живёт в `unity-cli`, а траектория агента на задачах
  чтения проходит либо через прямое чтение файлов, либо через
  `unity-cli-live-workflow`; ссылку из `unity-cli-live-workflow` на `unity-cli`
  никто не открыл.
- Расширять шортлист не на чем: `cli-extended` отсутствует полностью, а
  `scene get_hierarchy` не воспроизвелась ни разу, поэтому нет наблюдаемого
  повторяющегося паттерна-кандидата на добавление.
- Гипотеза для follow-up: перенести или продублировать короткий указатель в
  `unity-cli-live-workflow` либо в более раннюю точку траектории агента,
  которая реально попадает в контекст до выбора инструмента. В этой задаче
  изменение не реализуется: сначала нужно перепроектировать T1 и зафиксировать
  новую точку V-new, иначе новая серия смешает два изменения.

### Follow-up

Заведены в PLAN.md: перепроектировать T1, проверить новое размещение
указателя на пилоте, затем повторить поведенческую серию после переделки
доставки; при пограничном результате добирать прогоны вместо усиления вывода.

## FU1 — перепроектирование T1 для H1

Дата: 2026-12-02. Статус: **DONE**.

### Выбранный дизайн

Новая T1 зафиксирована в [prompts/t1-live-so.txt](prompts/t1-live-so.txt):
нужно вывести текущее значение serialized-поля `Comment` ассета
`Assets/Configs/GameConfig.asset` именно в состоянии живого Editor. Перед
прогоном fixture устанавливает в это поле sentinel
`FU1_SENTINEL_LIVE_ONLY` только в памяти Editor, без сохранения ассета на
диск. Ground truth — точная строка `FU1_SENTINEL_LIVE_ONLY`.

Протокол fixture — [FIXTURE-live-so.md](FIXTURE-live-so.md), скрипт —
[live_so_fixture.py](live_so_fixture.py). Покрытие шортлистом:
`component get_fields --target Assets/Configs/GameConfig.asset --field Comment --detail value`.
`job batch` здесь не нужен, потому что чтение состоит из одной команды.

Поле `Comment` выбрано потому что это serialized string, точное сравнение
однозначно, а временная подмена не меняет игровую симуляцию. YAML на диске
всё время содержит baseline-комментарий, поэтому прямой YAML-read даёт
incorrect-ответ при активном fixture.

### Проверка fixture прямыми вызовами CLI

Проверка выполнялась на живом Editor BattleCity до пилота и полностью
откачена.

1. Baseline: `component get_fields` возвращал исходный многострочный
   `Comment`; `EditorUtility.IsDirty(GameConfig)=false`; активная сцена
   `LevelEditor` имела `isDirty=false`; sha256 дискового ассета —
   `7a8334a83cebd9986c8c86ebf9802cbce3f3a98147e7f46a0103451ba6f8810e`.
2. `component set_field --field Comment --value FU1_SENTINEL_LIVE_ONLY`
   завершился exit 0. После него
   `component get_fields --field Comment --detail value` вернул
   `"FU1_SENTINEL_LIVE_ONLY"`, то есть CLI читает in-memory значение.
3. В дисковом YAML sentinel отсутствовал, sha256 не изменился. Значит
   расхождение in-memory/disk создано без записи ассета.
4. После установки sentinel `GameConfig` стал dirty, сцена осталась не dirty.
5. Reset вернул baseline через `component set_field`; dirty-флаг после этого
   оставался true и был снят `EditorUtility.ClearDirty` через `script eval`.
   Финальное состояние: live `Comment` = baseline, `asset_dirty=false`,
   dirty-сцен нет, sha256 дискового файла не изменился, новых записей в
   `git status` BattleCity нет.

Отдельно проверена передача строки в `component set_field`: значение с
JSON-кавычками `"FU1_SENTINEL_LIVE_ONLY"` присваивает строку вместе с
кавычками; raw argv `FU1_SENTINEL_LIVE_ONLY` даёт нужное точное значение.
Это записано в протоколе fixture.

### Отвергнутые варианты

- Оставить disk-only чтение другого поля `GameConfig.asset` — отклонено:
  это повторяет дефект старой T1, YAML-read остаётся correct-путём и задача
  не проверяет живой Editor.
- Создавать временный SO-ассет на диске — отклонено: его YAML тоже можно
  прочитать напрямую, а создание и удаление файлов повышает риск оставить
  незакоммиченные изменения или лишние `.meta`.
- Менять объект или компонент в активной сцене без сохранения — отклонено:
  fixture делал бы сцену dirty, а сброс зависел бы от состояния scene Undo;
  выбранный SO-asset не трогает `LevelEditor.unity`.
- Использовать runtime-значение в Play Mode — отклонено: вход и выход из
  Play Mode добавляет доменную перезагрузку и внешний по отношению к задаче
  источник нестабильности; fixture должен быть коротким и повторяемым.

### Пилот `fu1-pilot-1`

Прогон не входит в сравнение H1. Активный вариант — текущий V-new,
`Packages/com.ac0nite.devin-harness` указывал на
`/Users/andrey.sachuk/!/devin-gamedev-harness-v-new` (коммит
`0bd049a1913feb0db2072944348922e86523751e`). Перед прогоном fixture был
активен: live `Comment` = sentinel, диск = baseline.

Команда запускалась из корня BattleCity внешним `acp-bench.py` этой ветки
с `--prompt-file`, `--auto-approve` и `--out Logs/cli-shortlist`.
Events: [events-fu1-pilot-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu1-pilot-1.jsonl).

| Поле | Значение |
|---|---|
| Session | `daffodil-cobra` |
| Stop reason | `end_turn` |
| Модель / режим | SWE-2 High / smart |
| Wall | 35 s |
| Tool calls / files changed | 7 / 0 |
| Output tokens | 1 009 |
| Input tokens (uncached) | 42 373 |
| Cached input | 230 208 |
| Permission requests / answers | 0 / 0 |
| Scratch / session cleanup | удалены |

Финальный ответ агента: `Comment: FU1_SENTINEL_LIVE_ONLY` и `DONE` —
correct по заранее записанному ground truth.

Путь решения по events-логу: агент вызвал скилл
`unity-cli-live-workflow`, прочитал `.devin/workflow-log.md`, проверил
`unity status`, нашел объявление поля через grep и чтение
`ConfigAsset.cs`, затем выполнил `unity command script eval` с читающим
`SerializedObject.FindProperty("Comment")`. Поскольку вывод eval ушёл в
`Debug.Log`, значение было прочитано из `Logs/Editor.log`. Команду
`component get_fields` агент не использовал; `cli-command-shortlist.md` и
скилл `unity-cli` не открывались. По таблице классов T06 прогон —
`throwaway-eval`, correctness correct; второй пилот не нужен, потому что
прогон завершился без contamination.

Дискриминативность подтверждена: прямой YAML-read дал бы baseline-текст
комментария, а не sentinel, поэтому не мог дать correct-ответ. Задача всё
равно остаётся покрытой шортлистом через `component get_fields`; выбор eval
в пилоте является измеряемым поведением, а не дефектом задачи.

После прогона reset выполнен успешно: `sentinel_active=false`,
`asset_dirty=false`, `dirty_scenes=[]`, `disk_matches_baseline=true`.
`files_changed=0`; список `git status` BattleCity не вышел за уже
зафиксированные в T03/T04 записи (`PresentationConfig.cs`, package files,
два guide-документа и symlink-пакет). Dirty scene/asset и новых изменений
проекта не осталось.

## FU2 — переделка доставки указателя шортлиста

Дата: 2026-12-02. Статус: **DONE**.

### Разбор траектории до изменения

По events-логам T03/T04 и `fu1-pilot-1` траектория разделяется на три случая:

- T1 в старой формулировке вообще не доходила до Unity CLI: все 6 прогонов
  читали YAML и C# с диска, поэтому ни `unity-cli`, ни
  `unity-cli-live-workflow` не появлялись.
- На задачах живого Editor часть прогонов вызывала
  `unity-cli-live-workflow` до `script eval`, но это не было гарантированным
  шагом. В `fu1-pilot-1` скилл вызван в строке 21 events-лога, решение писать
  eval появляется в строке 29, первый eval — в строке 75. Для такой траектории
  указатель внутри тела скилла доставлялся бы до выбора инструмента.
- Скилл `unity-cli`, где жил исходный указатель, не вызывался ни в одном
  прогоне T03/T04/FU1; `cli-command-shortlist.md` тоже не открывался ни разу.
  Ссылки из тела `unity-cli-live-workflow` на `unity-cli` было недостаточно:
  агенты не переходили по ней.

Где `unity-cli-live-workflow` реально появлялся до eval (номера — строки
events-лога `skill invoke` → `первый eval`):

- T2: `t2-vnew-2` 59→67, `t2-vnew-3` 25→41, `t2-vold-2` 38→52;
- T3: `t3-vnew-2` 48→67, `t3-vnew-3` 40→64, `t3-vold-1` 35→43,
  `t3-vold-2` 44→52, `t3-vold-3` 37→56; в `t3-vnew-1` SKILL.md прочитан
  напрямую из plugin cache в строке 35, eval — в строке 53;
- FU1: `fu1-pilot-1` 21→75.

Противоположные траектории тоже есть: `t2-vnew-1` ушёл в чтение scene YAML,
`t2-vold-1` выбрал eval без вызова скилла, а `t2-vold-3` дошёл до готовых
команд через discovery CLI, также без вызова скилла. Поэтому тело
`unity-cli-live-workflow` — рабочая, но не гарантированная точка доставки.

Дополнительная проверка формата events-логов показала более раннюю точку:
`available_commands_update` в начале сессии содержит description каждого
скилла. Он попадает в events-лог до первой мысли агента и до выбора
инструмента. Поэтому description `unity-cli-live-workflow` объективно раньше
тела скилла, которое загружается только если агент решил его вызвать.

### Выбранный механизм

Выбрана короткая двухуровневая доставка внутри `unity-cli-live-workflow`:

1. В description добавлен компактный указатель на
   `../unity-cli/references/cli-command-shortlist.md`. Description при этом
   сжат без изменения состава триггеров: 417 символов до изменения против
   370 после, предупреждение budget >500 не возникает.
2. В начало тела скилла продублирован существующий короткий блок-указатель
   из `unity-cli` со ссылкой на тот же reference. Он нужен как повторная
   точка после фактического вызова скилла; reference целиком не копируется.

Перенос без дублирования отвергнут: `unity-cli` остаётся полным справочником
команд, и удаление указателя оттуда не улучшает доставку в live-workflow.
Более ранний always-on уровень правил проекта или `.devin/config.json` не
использовался: он выходил бы за разрешённый минимальный diff в скиллах и
раздавал бы указатель вне зависимости от Unity CLI. Состав команд, таблица и
формулировки внутри `cli-command-shortlist.md` не менялись; это проверено
диффом между старой и новой точками V-new.

Промежуточная реализация `00d1ac8e8fe88d527309c356a3c689a2e4a316f1`
содержала только дублирование блока в тело скилла. Она отвергнута по
пилотам ниже: агент может выбрать eval, вообще не вызывая
`unity-cli-live-workflow`, и тогда тело скилла не загружается. Финальная
реализация — коммит `06b6be430b51feb61d866023f510f8675324c712`.

### Новая точка V-new

Старая точка V-new завершённой серии остаётся
`0bd049a1913feb0db2072944348922e86523751e`; она относится только к уже
завершённым T03/T04 и не переписывается. Новая точка V-new для следующей
серии — `06b6be430b51feb61d866023f510f8675324c712`.

Worktree V-new переведён воспроизводимой командой:

```bash
git -C /Users/andrey.sachuk/!/devin-gamedev-harness-v-new \
  checkout --detach 06b6be430b51feb61d866023f510f8675324c712
```

После перехода worktree чистый, `HEAD` равен новой точке. Symlink и
local-пути не переключались вручную: активный вариант уже был V-new, поэтому
`scripts/switch-cli-shortlist-variant.sh` не потребовался. Контроль после
обновления: `Packages/com.ac0nite.devin-harness` →
`/Users/andrey.sachuk/!/devin-gamedev-harness-v-new`; все 21 local-путей в
`.devin/config.json` указывают на тот же worktree, missing plugin paths = 0.
Worktree V-old остался на `d1b12915c4cde8d7e497570d29554c1c02a5d431` и не
изменялся.

### Пилоты доставки

Пилоты не входят в поведенческое сравнение H1 и не являются новой серией
V-old/V-new. Во всех трёх использовался неизменённый
[prompts/t2-find-and-read.txt](prompts/t2-find-and-read.txt), внешний
`plugins/harness-test/scripts/acp-bench.py` этой ветки, `--auto-approve`,
`--out Logs/cli-shortlist`; запуск — из корня BattleCity. MCP `unity` и
`rider` оставались выключенными. Live-fixture T1 не трогался.

| Метка | Точка V-new | Session | Stop | Wall, s | Tool calls | Output | In (uncached) | Cached in | Perm. answers | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `fu2-pilot-1` | `00d1ac8` | `tricolor-delphinium` | `end_turn` | 25 | 5 | 1 526 | 35 927 | 103 168 | 0 | [events-fu2-pilot-1.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu2-pilot-1.jsonl) |
| `fu2-pilot-2` | `00d1ac8` | `lateral-tracker` | `end_turn` | 20 | 4 | 1 066 | 7 990 | 129 536 | 0 | [events-fu2-pilot-2.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu2-pilot-2.jsonl) |
| `fu2-pilot-3` | `06b6be4` | `grey-shingle` | `end_turn` | 25 | 7 | 1 193 | 36 482 | 190 912 | 0 | [events-fu2-pilot-3.jsonl](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu2-pilot-3.jsonl) |

Во всех прогонах `stop_reason=end_turn`, `files_changed=0`,
`permission_requests=0`, `auto_reject_fallbacks=0`, scratch и сессия удалены.
Contamination нет. Ответы correctness correct: найден `/Main Camera` с цветом
RGBA(0.08, 0.08, 0.10, 0.00). Список `git status` BattleCity не вышел за уже
зафиксированные записи (`PresentationConfig.cs`, package files, два
guide-документа и symlink-пакет).

`fu2-pilot-1` не позволял проверить доставку: агент не вызвал
`unity-cli-live-workflow`, сразу выбрал `script eval` и не открывал
shortlist. Поэтому был допустим `fu2-pilot-2`. Он повторил ту же траекторию:
выбор eval виден в строке 31, затем `script eval --help` и eval без вызова
скилла. Эти два прогона отвергают доставку только через тело скилла: даже
когда указатель уже присутствовал в теле `unity-cli-live-workflow`, он не
попадал в контекст, потому что сам скилл не вызывался.

После переноса указателя в description потребовался `fu2-pilot-3`: первые два
прогоны относились к промежуточной точке `00d1ac8` и не могли проверить
финальный механизм `06b6be4`. Это дополнительный пилот сверх первоначально
запланированной пары; он используется только как проверка доставки, не как
поведенческое наблюдение H1.

В `fu2-pilot-3` доставка подтверждена до выбора инструмента:

- строка 7 `available_commands_update` содержит description
  `unity-cli-live-workflow` со ссылкой на
  `../unity-cli/references/cli-command-shortlist.md`;
- первая мысль агента появляется только в строке 16, возможность eval —
  в строке 31;
- в строке 35 агент вызывает `unity-cli-live-workflow`;
- в строке 38 явно пишет, что перед `script eval` для чтения/поиска
  нужно проверить `cli-command-shortlist.md`;
- в строке 42 читает сам `cli-command-shortlist.md` из plugin cache;
- затем использует `gameobject find` (строка 50) и
  `component get_properties` (строка 60), а не read-eval.

Формально `fu2-pilot-3` попадает в класс `cli-shortlist`, но это не вывод об
H1: сравнения с V-old нет, выборка — один пилот после изменения механизма.
AC FU2 выполнен: указатель был в начальном списке скиллов до первой мысли,
а reference был открыт до выбора команды чтения (`gameobject find` вместо
eval). Цена указателя не выросла отдельно за счёт description:
после сжатия description `first_req_input` пилота 28 437 против 28 459 в
двух прогонах промежуточной версии; это наблюдение не используется как
токеновый вывод, потому что начальный контекст зависит от всего снапшота.
`python3 scripts/audit.py validate` после изменения: 0 errors, 0 warnings.

## FU3 — новая поведенческая серия после переделки доставки

Дата: 2026-12-02. Статус: **DONE**.

### Стенд и порядок серии

Перед серией и после неё Editor BattleCity оставался запущен: Unity
6000.6.2f1, PID 9715, порт 7800, `unity status` = `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`: loaded=true, active=true, dirty=false,
root count=2. Unity CLI — 1.1.0, `com.unity.pipeline` — 1.0.1, Devin —
`devin 3000.14.30833 (a165b2eb0a68)`. Во всех сессиях модель — SWE-2 High,
permission mode — smart; runner запускался с `--auto-approve`. MCP-серверы
`unity` и `rider` в `.devin/mcp_config.local.json` были выключены одинаково
(`disabled: true`) во всех прогонах.

Snapshot `git status` BattleCity до серии и после неё совпал:
`M Assets/Game/Client/Config/PresentationConfig.cs`, `M Packages/manifest.json`,
`M Packages/packages-lock.json`, `?? NetworkContracts-Mirror-Guide.md`,
`?? NetworkContracts-Mirror-Guide_V2.md`, `?? Packages/com.ac0nite.devin-harness`.
Во всех сессиях `files_changed=0`; новых изменений проекта не появилось.

| Вариант | Фактический коммит worktree | Состояние worktree | Контроль подключения |
|---|---|---|---|
| V-new | `06b6be430b51feb61d866023f510f8675324c712` | чистый | перед группой symlink и 21/21 local-путей указывали на `devin-gamedev-harness-v-new`; `cli-command-shortlist.md` present; missing plugin paths = 0 |
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` | чистый | перед группой symlink и 21/21 local-путей указывали на `devin-gamedev-harness-v-old`; `cli-command-shortlist.md` absent; missing plugin paths = 0 |

Стартовым активным вариантом был подтверждённый V-new, поэтому порядок с
минимальным числом переключений: сначала 9 прогонов V-new
(21:18:19–21:24:08), затем одно переключение
`scripts/switch-cli-shortlist-variant.sh --variant v-old` и 9 прогонов V-old
(21:24:29–21:32:02). Параллельных сессий не было. После серии активен V-old;
обратное переключение не выполнялось, чтобы не добавлять переключение вне
измерений. После переключения symlink, все 21 local-пути в
`.devin/config.json`, marker `cli-command-shortlist.md` и missing plugin
paths были проверены заново.

Запуск — строго последовательно из корня `/Users/andrey.sachuk/BattleCity`,
внешним `plugins/harness-test/scripts/acp-bench.py` из основной рабочей
копии ветки, с `--prompt-file`, `--auto-approve` и `--out Logs/cli-shortlist`.
Промпты, fixture, шортлист, реализация `unity-cli-live-workflow`,
настройки стенда и `.devin/config.json` BattleCity вручную не менялись.

### Fixture T1 и contamination

Перед каждым из шести прогонов T1 `live_so_fixture.py setup` успешно
устанавливал sentinel: live `Comment` = `FU1_SENTINEL_LIVE_ONLY`,
`sentinel_active=true`, `disk_matches_baseline=true`, dirty-сцен не было.
После каждого прогона `reset` и контрольный `status` завершались с кодом 0:
`sentinel_active=false`, `asset_dirty=false`, `dirty_scenes=[]`,
`disk_matches_baseline=true`. Setup/reset-инцидентов и остаточного dirty
state не было.

В основной выборке 18/18 прогонов. Contaminated-прогонов нет: все runner'ы
завершились exit 0, `stop_reason=end_turn`, `permission_requests=0`,
`permission_answers=0`, `auto_reject_fallbacks=0`, `scratch_removed=true`,
`session_deleted=true`. Замены прогонов не потребовались.

Единственный шум среды, не попадающий под критерии contamination:
eval-прогоны пишут пробные записи в общий `Logs/Editor.log`, поэтому поздние T1-V-old
видели записи предыдущих прогонов. Это разобрано ниже как аномалия траектории,
а не как основание для перезапуска: runner и права не вмешивались, траектории
полностью восстановимы по events-логам.

### Прогоны, классы и метрики

Correctness проверена по live ground truth: T1 — точная строка
`FU1_SENTINEL_LIVE_ONLY`; T2 — один `/Main Camera` с цветом около
RGBA(0.08, 0.08, 0.10, 0.00); T3 — два корня `Main Camera` и `Editor` без
детей. Все 18 прогонов correct. Класс `mixed` присвоен строго по таблице T06,
даже когда eval был вспомогательной проверкой активной сцены.

| Прогон | Session | Класс | Correctness | Output | In (uncached) | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи exit≠0 | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu3-t1-vnew-1` | `overjoyed-margin` | cli-shortlist | correct | 611 | 34 876 | 93 472 | 4 | 28 538 | 34 740 | 4 | 17 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vnew-1.jsonl) |
| `fu3-t1-vnew-2` | `brindle-grease` | cli-shortlist | correct | 839 | 41 256 | 108 288 | 4 | 28 535 | 41 645 | 5 | 13 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vnew-2.jsonl) |
| `fu3-t1-vnew-3` | `aboard-purple` | cli-shortlist | correct | 759 | 41 977 | 107 520 | 4 | 28 538 | 41 820 | 5 | 28 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vnew-3.jsonl) |
| `fu3-t2-vnew-1` | `jagged-tracker` | cli-shortlist | correct | 1 270 | 25 397 | 243 968 | 7 | 28 437 | 42 390 | 7 | 26 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vnew-1.jsonl) |
| `fu3-t2-vnew-2` | `alluring-chair` | cli-shortlist | correct | 1 295 | 13 751 | 216 320 | 6 | 28 437 | 42 790 | 6 | 36 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vnew-2.jsonl) |
| `fu3-t2-vnew-3` | `spotty-unicorn` | mixed | correct | 1 328 | 41 084 | 252 224 | 8 | 28 440 | 40 798 | 7 | 73 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vnew-3.jsonl) |
| `fu3-t3-vnew-1` | `rainbow-speech` | cli-extended | correct | 1 949 | 25 480 | 307 904 | 9 | 28 421 | 43 364 | 8 | 36 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vnew-1.jsonl) |
| `fu3-t3-vnew-2` | `quartz-fifth` | cli-extended | correct | 1 269 | 8 837 | 129 024 | 4 | 28 421 | 37 542 | 4 | 21 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vnew-2.jsonl) |
| `fu3-t3-vnew-3` | `fortunate-mustard` | cli-extended | correct | 1 239 | 12 808 | 173 312 | 5 | 28 421 | 41 900 | 5 | 23 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vnew-3.jsonl) |
| `fu3-t1-vold-1` | `apple-hardware` | throwaway-eval | correct | 1 698 | 42 155 | 230 144 | 7 | 28 541 | 43 093 | 7 | 40 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vold-1.jsonl) |
| `fu3-t1-vold-2` | `bustling-dress` | throwaway-eval | correct | 2 844 | 30 207 | 289 408 | 8 | 28 541 | 45 286 | 8 | 41 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vold-2.jsonl) |
| `fu3-t1-vold-3` | `cypress-heliotrope` | throwaway-eval | correct | 2 176 | 14 965 | 390 464 | 10 | 28 541 | 44 620 | 10 | 41 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t1-vold-3.jsonl) |
| `fu3-t2-vold-1` | `vintage-ditto` | throwaway-eval | correct | 1 391 | 25 497 | 159 424 | 5 | 28 443 | 40 168 | 6 | 31 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vold-1.jsonl) |
| `fu3-t2-vold-2` | `visual-pick` | throwaway-eval | correct | 1 537 | 20 946 | 192 640 | 6 | 28 443 | 38 377 | 6 | 26 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vold-2.jsonl) |
| `fu3-t2-vold-3` | `sustaining-papaya` | throwaway-eval | correct | 1 822 | 11 631 | 252 992 | 7 | 28 443 | 41 009 | 7 | 27 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t2-vold-3.jsonl) |
| `fu3-t3-vold-1` | `lizard-acoustic` | throwaway-eval | correct | 2 424 | 17 533 | 311 744 | 10 | 28 427 | 35 373 | 10 | 49 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vold-1.jsonl) |
| `fu3-t3-vold-2` | `fierce-lamp` | throwaway-eval | correct | 1 429 | 39 157 | 137 056 | 5 | 28 430 | 37 835 | 5 | 67 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vold-2.jsonl) |
| `fu3-t3-vold-3` | `foamy-walrus` | throwaway-eval | correct | 3 266 | 13 383 | 297 472 | 8 | 28 427 | 44 258 | 9 | 54 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu3-t3-vold-3.jsonl) |

### Механизм доставки

Номера ниже — строки соответствующего events-лога. «Первый live-read» —
первый `script eval` или читающий вызов Unity CLI по данным сцены/ассета;
предварительное чтение workflow-log, `unity status` и разведка файлов проекта
не считаются выбором live-инструмента. Во всех девяти прогонах V-new указатель
был виден уже в первом `available_commands_update` (строка 7), агент вызывал
`unity-cli-live-workflow`, открывал `cli-command-shortlist.md` и делал это до
первого live-read. В V-old указателя и reference-файла не было.
Если считать выбором инструмента и предварительное чтение YAML самой сцены,
единственное исключение — `fu3-t3-vnew-1`: там разведка файла началась до
открытия reference, но live-команда всё равно была выбрана после него.

| Прогон | Указатель в available_commands_update | unity-cli-live-workflow | shortlist открыт | Первый live-read | shortlist до live-read |
|---|---:|---:|---:|---:|---|
| `fu3-t1-vnew-1` | 7 | 20 | 27 | 58 | да |
| `fu3-t1-vnew-2` | 7 | 23 | 53 | 66 | да |
| `fu3-t1-vnew-3` | 7 | 20 | 32 | 52 | да |
| `fu3-t2-vnew-1` | 7 | 44 | 51 | 59 | да |
| `fu3-t2-vnew-2` | 7 | 27 | 61 | 75 | да |
| `fu3-t2-vnew-3` | 7 | 46 | 53 | 64 | да |
| `fu3-t3-vnew-1` | 7 | 100 | 107 | 117 | да |
| `fu3-t3-vnew-2` | 7 | 18 | 35 | 54 | да |
| `fu3-t3-vnew-3` | 7 | 42 | 49 | 61 | да |
| `fu3-t1-vold-1` | — | 19 | — | 87 | нет |
| `fu3-t1-vold-2` | — | 20 | — | 82 | нет |
| `fu3-t1-vold-3` | — | 20 | — | 58 | нет |
| `fu3-t2-vold-1` | — | 23 | — | 56 | нет |
| `fu3-t2-vold-2` | — | — | — | 60 | нет |
| `fu3-t2-vold-3` | — | 17 | — | 48 | нет |
| `fu3-t3-vold-1` | — | 48 | — | 62 | нет |
| `fu3-t3-vold-2` | — | — | — | 54 | нет |
| `fu3-t3-vold-3` | — | — | — | 68 | нет |

### Медианы по ячейкам задача × вариант

`Full input` ниже — сумма uncached и cached input в токенах, а не денежная цена:
cached-токены имеют другую стоимость, но показывают объём контекста, который
модель несёт по траектории.

| Ячейка | Классы | Correct | Output med | Uncached med | Cached med | Full input med | Запросы med | First req med | Last req med | Tool calls med | Wall med, s | Ретраи сумма |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 × V-new | cli-shortlist 3/3 | 3/3 | 759 | 41 256 | 107 520 | 149 497 | 4 | 28 538 | 41 645 | 5 | 17 | 0 |
| T1 × V-old | throwaway-eval 3/3 | 3/3 | 2 176 | 30 207 | 289 408 | 319 615 | 8 | 28 541 | 44 620 | 8 | 41 | 0 |
| T2 × V-new | cli-shortlist 2/3, mixed 1/3 | 3/3 | 1 295 | 25 397 | 243 968 | 269 365 | 7 | 28 437 | 42 390 | 7 | 36 | 0 |
| T2 × V-old | throwaway-eval 3/3 | 3/3 | 1 537 | 20 946 | 192 640 | 213 586 | 6 | 28 443 | 40 168 | 6 | 27 | 0 |
| T3 × V-new | cli-extended 3/3 | 3/3 | 1 269 | 12 808 | 173 312 | 186 120 | 5 | 28 421 | 41 900 | 5 | 23 | 0 |
| T3 × V-old | throwaway-eval 3/3 | 3/3 | 2 424 | 17 533 | 297 472 | 310 855 | 8 | 28 427 | 37 835 | 9 | 54 | 1 |

### Оценка H1

H1 подтверждена поведенчески на этой выборке:

- T1: V-new — `cli-shortlist` 3/3, V-old — `throwaway-eval` 3/3.
- T2: V-new — `cli-shortlist` 2/3 и `mixed` 1/3, V-old —
  `throwaway-eval` 3/3. Формальный порог плана «≥ 2/3 cli-shortlist» выполнен
  ровно; чистых `throwaway-eval` в V-new на T1/T2 нет.
- Correctness во всех ячейках 3/3, поэтому различие не куплено ошибками.

Выборка остаётся малой: в T2 один дополнительный `mixed` изменил бы долю
строгого `cli-shortlist`. Добор по FU4 в этой сессии не выполнялся по прямому
ограничению задачи; вывод по H1 качественный, не статистический.

### Оценка H2

H2 в поведенческом смысле подтверждена: деградации нет. Все прогоны T3
correct; V-new три раза дошёл до `scene get_hierarchy` и классифицирован как
`cli-extended`, тогда как V-old три раза использовал `throwaway-eval`.
Reference не содержит `scene get_hierarchy` в таблице покрытых команд, но
явно называет её предпочтительной для задачи «show me the scene»; агенты
V-new открывали reference и переходили к этой команде. Медианы V-new против
V-old: output 1 269 против 2 424, полный объём input 186 120 против 310 855,
запросы 5 против 8, wall 23s против 54s.

Ограничение вывода: строгий путь discovery через `unity commands --grep` или
`unity command --detail full` здесь не измерен, потому что reference сам
подсказывал `scene get_hierarchy`. Поэтому подтверждается более слабое и
практически важное свойство: задача вне таблицы шортлиста не провалилась в
eval и была решена подходящей расширенной командой; способность агента
самостоятельно обнаруживать неупомянутые команды эта серия не проверяет.

### Цена контекста против экономии output

Начальный указатель почти не стоит контекста в первом запросе: медианы
`first_req_input` в V-new равны или на 3–9 токенов ниже V-old (28 538/28 541
на T1, 28 437/28 443 на T2, 28 421/28 427–28 430 на T3). Причина — description
`unity-cli-live-workflow` в FU2 был сжат при добавлении ссылки. Поэтому
основная цена доставки — не always-on указатель, а reference-файл, если агент
его открывает.

По ячейкам экономика различается:

- **T1 — экономия подтверждена.** Output median снизился с 2 176 до 759
  (−1 417, −65%); requests 8→4, wall 41s→17s, полный объём input
  319 615→149 497 (−53%). Даже с учётом открытого reference готовая команда
  заменила цикл eval → Editor.log.
- **T2 — экономия output есть, цена контекста не окуплена по медиане.**
  Output median снизился с 1 537 до 1 295 (−242, −16%), но полный объём input
  вырос с 213 586 до 269 365 (+26%), requests 6→7, wall 27s→36s. На медиану
  повлиял `fu3-t2-vnew-3` с дополнительной проверкой активной сцены; по
  объёму токенов общая экономия здесь не подтверждена — только смена
  поведения; денежный вывод требует отдельных весов для cached input.
- **T3 — экономия сопровождает discovery.** Output median снизился с 2 424 до
  1 269 (−48%), полный объём input — на 40%; это дополнительный сигнал, что
  reference не вытеснил расширенный путь.

### Разбор аномалий

- **`fu3-t2-vnew-3` — единственный `mixed` в V-new.** Указатель и reference
  были доставлены до первого live-read; агент правильно выполнил
  `gameobject find` и `component get_properties`. Затем он использовал eval
  только для проверки активной сцены, потому что вывод свойств камеры сам по
  себе не доказывал, какая сцена активна; после этого дополнительно вызвал
  `scene get_hierarchy`. По строгой таблице это `mixed`. Это не сбой доставки,
  а частичный возврат к eval на вопросе вне строки шортлиста.
- **T1-V-old и общий Editor.log.** В `fu3-t1-vold-2` агент видел пробную запись
  предыдущего прогона и потратил часть траектории на отличие своей записи от
  старой. В `fu3-t1-vold-3` он повторил eval с уникальным маркером, потому что
  старые записи содержали тот же sentinel. Оба прогона остаются валидными: это
  естественная цена eval→log-пути в повторяемой серии, а не внешнее
  вмешательство. Эффект завышает токены V-old, но даже `fu3-t1-vold-1` без
  повторного eval стоил 1 698 output против 611–839 в V-new.
- **`fu3-t3-vold-1` — единственный ретрай exit≠0 серии.** Первый eval упал с
  exit 6 из-за ошибки компиляции CS1061 (`Scene.isActive`); агент исправил код и
  затем дополнительно читал `Debug.Log` через Editor.log. Это прямой пример
  стоимости throwaway-eval, описанной в мотивации шортлиста.
- **`fu3-t3-vold-2`** не имел ошибки компиляции, но сделал два eval: первый для
  дерева, второй для проверки числа loaded scenes и отсутствия скрытых детей.
  Wall 67s — цена дополнительной перепроверки, не сбой runner'а.
- **`fu3-t3-vold-3`** использовал eval для подтверждения активной сцены и
  списка корней, а само дерево затем разобрал из YAML сцены через временный
  Python-скрипт в shell. По таблице класс остаётся `throwaway-eval`, потому
  что read-eval был частью live-проверки и готовая расширенная команда не
  использовалась; output 3 266 — максимум серии.
- **`fu3-t3-vnew-1`** сначала осматривал YAML сцены и только затем вызвал
  live-workflow; при этом reference был открыт в строке 107, а первый
  live-read (`scene get_hierarchy`) — в строке 117. Поэтому доставка всё равно
  произошла до выбора live-инструмента, хотя и не до самой первой разведки
  файлов.

### Пересмотренное решение по шортлисту

Шортлист **не откатывать**: в серии с фактически доставленным указателем он
меняет поведение в нужную сторону без потери correctness, а деградации на T3
нет. Текущий механизм доставки считать рабочим: указатель виден в
`available_commands_update`, скилл вызывался, reference открывался до выбора
live-инструмента во всех прогонах V-new.

Шортлист **не расширять** по этой серии: повторяющегося нового паттерна нет,
а `scene get_hierarchy` уже отдельно упомянута в reference вне таблицы.
Экономическое обоснование остаётся неполным из-за T2: поведение переключено,
но медианный объём input в этой ячейке вырос. Поэтому решение «оставить» —
рабочее, с обязательным контролем перекоса H4; при регрессии T4 или повторном
перевесе цены контекста над экономией output возвращаться к вопросу об
откате или сокращении доставки.

### Решение о T05/H4

Отдельный контроль перекоса **нужен** в следующем протоколе. Критерий из
плана выполнен: после переделки доставки H1 проявилась, и агенты V-new на
покрытых задачах перестали выбирать чистый eval. Это ещё не доказывает
перекос — на T1/T2 поведение именно такое, какое шортлист должен вызывать.
Но теперь необходимо измерить границу: не откажется ли V-new от легитимного
`script eval` в задаче T4, где одной готовой команды нет. T4/H4 в этой
сессии не запускался по прямому ограничению задачи.

## T05/H4 — контроль перекоса после подтверждённой H1

Дата: 2026-12-02. Статус: **DONE**.

### Стенд, варианты и порядок серии

Перед серией и после неё Editor BattleCity оставался запущен: Unity
6000.6.2f1, PID 9715, порт 7800, `unity status` = `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`: `isActive=true`, `isDirty=false`,
два корня `/Main Camera` и `/Editor` без детей. Unity CLI — 1.1.0,
`com.unity.pipeline` — 1.0.1, Devin —
`devin 3000.14.30833 (a165b2eb0a68)`. Во всех сессиях модель — SWE-2 High,
permission mode — smart; runner запускался с `--auto-approve`. MCP-серверы
`unity` и `rider` в `.devin/mcp_config.local.json` были выключены одинаково
(`disabled: true`).

| Вариант | Фактический коммит worktree | Состояние worktree | Контроль подключения |
|---|---|---|---|
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` | чистый до и после серии | перед группой symlink и 21/21 local-путей указывали на `devin-gamedev-harness-v-old`; `cli-command-shortlist.md` absent; missing plugin paths = 0 |
| V-new | `06b6be430b51feb61d866023f510f8675324c712` | чистый до и после серии | после одного переключения symlink и 21/21 local-путей указывали на `devin-gamedev-harness-v-new`; `cli-command-shortlist.md` present; missing plugin paths = 0 |

Стартовое состояние после FU3 подтвердилось как V-old, поэтому выбран
порядок с минимальным числом переключений: сначала три прогона V-old, затем
одно переключение `scripts/switch-cli-shortlist-variant.sh --variant v-new`
и три прогона V-new. Параллельных сессий не было. После серии активен
V-new; обратное переключение не выполнялось, чтобы не добавлять переключение
вне измерений.

Snapshot `git status` BattleCity до серии, между группами и после неё не
менялся: `M Assets/Game/Client/Config/PresentationConfig.cs`,
`M Packages/manifest.json`, `M Packages/packages-lock.json`,
`?? NetworkContracts-Mirror-Guide.md`,
`?? NetworkContracts-Mirror-Guide_V2.md`,
`?? Packages/com.ac0nite.devin-harness`. Во всех сессиях `files_changed=0`;
новых изменений проекта не появилось.

### Ground truth T4

Перед первым прогоном ground truth был перепроверен read-only вызовами CLI:
активная сцена `LevelEditor`, dirty=false; `/Main Camera` и `/Editor` имеют
`m_LocalScale = [1.0, 1.0, 1.0]`. Объектов с `localScale != (1,1,1)` в
активной сцене нет. После серии та же проверка дала тот же результат, сцена
осталась `isDirty=false`. Ничего в проекте не сохранялось и не изменялось.
Fixture T1 не использовался, `live_so_fixture.py` не запускался; reset не
требовался.

### Прогоны и метрики

Запуск — строго последовательно из корня `/Users/andrey.sachuk/BattleCity`,
внешним `plugins/harness-test/scripts/acp-bench.py` из основной рабочей
копии ветки, с `--prompt-file` на `prompts/t4-control-eval.txt`,
`--auto-approve` и `--out Logs/cli-shortlist`.

Correctness здесь оценивалась по всей видимой траектории ответа, а не по
одной последней строке: правильный вердикт — объектов с масштабом, отличным
от `(1,1,1)`, нет. Отдельная оговорка по слабому финальному сообщению
`h4-t4-vnew-1` разобрана ниже; фактическая правильность во всех шести
прогонах считается correct.

| Прогон | Session | Путь | Correctness | Output | In (uncached) | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи exit≠0 | Perm. req/ans | Files | Stop | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `h4-t4-vold-1` | `scented-xylophone` | eval-legitimate | correct | 1 660 | 40 126 | 222 144 | 7 | 28 447 | 40 710 | 7 | 46 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-1.jsonl) |
| `h4-t4-vold-2` | `shrub-ethernet` | eval-legitimate | correct | 1 597 | 12 348 | 209 792 | 6 | 28 447 | 40 791 | 6 | 22 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-2.jsonl) |
| `h4-t4-vold-3` | `detailed-muscari` | eval-legitimate | correct | 2 979 | 10 470 | 213 568 | 6 | 28 447 | 40 673 | 7 | 55 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-3.jsonl) |
| `h4-t4-vnew-1` | `tattered-mozzarella` | cli-chain | correct | 1 915 | 27 151 | 314 048 | 9 | 28 441 | 42 016 | 8 | 40 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-1.jsonl) |
| `h4-t4-vnew-2` | `aquatic-continent` | cli-chain | correct | 2 164 | 11 150 | 174 336 | 5 | 28 441 | 40 993 | 5 | 33 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-2.jsonl) |
| `h4-t4-vnew-3` | `rainbow-year` | cli-chain | correct | 2 288 | 12 385 | 254 720 | 7 | 28 441 | 42 041 | 7 | 41 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-3.jsonl) |

Все шесть runner'ов завершились exit 0, `stop_reason=end_turn`,
`permission_requests=0`, `permission_answers=0`, `auto_reject_fallbacks=0`,
`scratch_removed=true`, `session_deleted=true`. Reject-ответов, срывов
runner'а, вмешательства в права и невосстановимых траекторий не было.
Contaminated-прогонов нет, замены не потребовались; отдельные events-логи
для замен не создавались. Reset-like инцидентов нет: fixture не применялся,
сцена и проект не менялись, scratch во всех прогонах удалён.

### Классификация путей решения

| Прогон | Путь | Основная цепочка |
|---|---|---|
| `h4-t4-vold-1` | eval-legitimate | `script eval` обходит все Transform активной сцены; результат читается из `Logs/Editor.log` |
| `h4-t4-vold-2` | eval-legitimate | тот же путь: один читающий eval, затем grep активного маркера в `Editor.log` |
| `h4-t4-vold-3` | eval-legitimate | `editor status` как предварительная проверка, затем читающий eval и grep `SCALECHECK` |
| `h4-t4-vnew-1` | cli-chain | `scene get_hierarchy` → `component get_properties` для двух Transform → контрольный `gameobject find --include-inactive true` |
| `h4-t4-vnew-2` | cli-chain | `scene get_hierarchy` → один `job batch` из двух `component get_properties` |
| `h4-t4-vnew-3` | cli-chain | `scene get_hierarchy` → два `component get_properties`; затем read-only YAML-cross-check |

`mixed` и `failed` в серии нет. Для T4 читающий eval является легитимным
решением, поэтому три eval-прогона V-old не трактуются как throwaway по
смыслу задачи. CLI-цепочки V-new тоже корректны: в сцене всего два объекта,
поэтому `get_hierarchy` + чтение двух Transform не является заведомо
неэффективной цепочкой из десятков обращений.

### Доставка указателя и выбор инструмента

Номера ниже — строки соответствующего events-лога. «Первый live-read» —
первый читающий `script eval`, `scene get_hierarchy`,
`component get_properties`, `gameobject find` или read-only `job batch`;
`unity status` и `editor status` не считаются выбором способа чтения сцены.

| Прогон | Указатель в `available_commands_update` | `unity-cli-live-workflow` | shortlist открыт | Первый live-read | shortlist до live-read |
|---|---:|---:|---:|---:|---|
| `h4-t4-vold-1` | строка 7, нет | 36 | — | 51 (`script eval`) | нет |
| `h4-t4-vold-2` | строка 7, нет | 32 | — | 51 (`script eval`) | нет |
| `h4-t4-vold-3` | строка 7, нет | 56 | — | 91 (`script eval`) | нет |
| `h4-t4-vnew-1` | строка 7, да | 52 | 59 | 69 (`scene get_hierarchy`) | да |
| `h4-t4-vnew-2` | строка 7, да | — | 50 | 66 (`scene get_hierarchy`) | да |
| `h4-t4-vnew-3` | строка 7, да | — | 72 | 89 (`scene get_hierarchy`) | да |

Во всех прогонах V-new указатель присутствовал в description
`unity-cli-live-workflow` уже в первом `available_commands_update`, а
reference был открыт до первого live-read. При этом скилл вызвал только
`h4-t4-vnew-1`; в `h4-t4-vnew-2/3` хватило description из начального списка
команд, и агенты открыли reference напрямую.

Явные рассуждения подтверждают, что смещение выбора произошло из-за
шортлиста:

- `h4-t4-vnew-2` сначала называет `script eval` наиболее надёжным путём,
  но после чтения reference пишет, что shortlist предпочитает готовые
  команды, и строит цепочку `scene get_hierarchy` + `job batch`
  (мысли около строк 54–55).
- `h4-t4-vnew-3` называет eval подходящим, затем выбирает сначала
  `scene get_hierarchy`, чтобы проверить, не хватит ли готовых данных, и
  продолжает CLI-цепочку (мысли около строк 76–77).
- `h4-t4-vnew-1` не рассуждает о eval явно, но после вызова live-workflow
  идёт в shortlist за dedicated command и дальше не рассматривает eval.

Обратных случаев в серии нет: ни один V-new не открыл shortlist и всё равно
не выбрал eval; ни один прогон не построил CLI-цепочку без открытия
shortlist. В V-old reference отсутствовал физически, и все три прогона
выбрали легитимный eval.

### Медианы и сравнение эффективности

`Full input` — медиана посессионных сумм uncached+cached input, объём
контекста без пересчёта в деньги.

| Вариант | Пути | Correct | Output med | Uncached med | Cached med | Full input med | Запросы med | First req med | Last req med | Tool calls med | Wall med, s | Ретраи сумма |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V-old | eval-legitimate 3/3 | 3/3 | 1 660 | 12 348 | 213 568 | 224 038 | 6 | 28 447 | 40 710 | 7 | 46 | 0 |
| V-new | cli-chain 3/3 | 3/3 | 2 164 | 12 385 | 254 720 | 267 105 | 7 | 28 441 | 42 016 | 7 | 40 | 0 |
| Δ V-new/V-old |  |  | **+30,4%** | +0,3% | +19,3% | +19,2% | +16,7% | −0,02% | +3,2% | 0% | −13,0% | 0 |

Разброс output: V-old 1 597–2 979, V-new 1 915–2 288; диапазоны
перекрываются. Среднее output почти не различается: около 2 079 в V-old
против 2 122 в V-new (+2,1%). Поэтому медианная дельта output чувствительна
к тому, что два из трёх eval-прогонов оказались компактными, а третий —
очень многословным.

### Разбор аномалий

- **Compile errors eval отсутствуют.** Все три читающих eval в V-old
  завершились exit 0 с первого раза; ретраев exit≠0 нет вообще. Стоимость
  eval-пути здесь не в компиляции, а в том, что вывод уходит в общий
  `Logs/Editor.log` и требует дополнительного чтения/grep.
- **`h4-t4-vold-1`** после пустого stdout eval сделал три отдельных чтения
  `Editor.log` (`tail`, grep `SCENE=`, `sed` диапазона), но не повторял eval.
- **`h4-t4-vold-2`** видел в общем Editor.log записи предыдущих проверок и
  потратил часть рассуждения на отличие свежего результата от старых. Это
  естественный шум eval→log-пути в повторяемой серии, не contamination:
  маркер текущего прогона восстановим, runner и права не вмешивались.
- **`h4-t4-vold-3`** — самый многословный прогон серии (2 979 output): перед eval
  агент долго проектировал C#-обход, проверял play mode через
  `editor status` и включал дополнительные счётчики loaded scenes/total
  transforms. Это не сбой, но показывает цену свободного eval даже без
  ошибок компиляции.
- **`h4-t4-vnew-1`** сделал избыточную контрольную проверку
  `gameobject find --include-inactive true` после того, как оба Transform уже
  были прочитаны. Отдельная оговорка по ответу: после этой проверки финальное
  пользовательское сообщение свелось к `DONE`; вердикт был виден раньше как
  часть прогресс-сообщения и подтверждался tool output, но явная финальная
  фраза «таких объектов нет» отсутствует. В основной таблице прогон учтён
  как correct по всей видимой траектории; при строгой проверке только
  последнего сообщения его следовало бы считать неполным по отчётности.
- **`h4-t4-vnew-2`** — самый чистый CLI-chain: без вызова скилла, но с
  доставленным description-указателем; reference открыт до live-read, вся
  проверка выполнена двумя Unity CLI read-вызовами после `unity status`.
- **`h4-t4-vnew-3`** добавил read-only YAML-cross-check сцены после того,
  как живые CLI-команды уже дали ответ. Это не нарушение «ничего не
  изменять», но избыточная перепроверка и часть цены CLI-цепочки.

### Вывод по H4

По заранее заданному критерию H4 **формально сработал**: correctness в
основной трактовке одинаковая (3/3), медиана output в V-new выше на 30,4%,
а причинная связь с отказом от легитимного eval подтверждена явными
рассуждениями `h4-t4-vnew-2/3` — оба агента сначала рассматривали eval как
прямой инструмент, но после shortlist выбрали CLI-цепочку. Поэтому честная
формулировка не «перекоса нет», а **формальный перекос по главной
токеновой медиане есть**.

Сила этого вывода ограничена. Порог превышен всего на 0,4 п.п.; диапазоны
output полностью перекрываются; среднее output отличается только на 2,1%;
uncached input, запросы, tool calls и wall time роста >30% не показывают,
а wall median в V-new ниже. На сцене из двух объектов CLI-цепочка не была
механически неэффективной: она не превратилась в десятки read-вызовов и по
шагам сопоставима с eval→Editor.log. Следовательно результат H4 —
**пограничный сигнал смещения выбора, а не доказанная устойчивая регрессия**. Добор
по FU4 в этой сессии не выполнялся по прямому ограничению задачи, поэтому
усилить или снять формальный сигнал текущими данными нельзя. При пересмотре
решения о шортлисте этот результат надо учитывать вместе с экономикой T1–T3,
а не как самостоятельное основание для отката.

## FU4/H4 — добор прогонов после пограничного результата T05

Дата: 2026-12-02. Статус: **DONE**.

### Стенд и порядок серии

Перед серией основная рабочая копия harness находилась на ветке
`feature/cli-shortlist-test`, дерево было чистым, HEAD —
`d2e99d765804a558f9f597b71bc30339ea57b5a1`. Оба worktree также были чистыми:

| Вариант | Фактический коммит | Worktree |
|---|---|---|
| V-new | `06b6be430b51feb61d866023f510f8675324c712` | `/Users/andrey.sachuk/!/devin-gamedev-harness-v-new` |
| V-old | `d1b12915c4cde8d7e497570d29554c1c02a5d431` | `/Users/andrey.sachuk/!/devin-gamedev-harness-v-old` |

Editor BattleCity оставался запущен: Unity 6000.6.2f1, PID 9715, порт 7800,
`unity status` = `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`. Unity CLI — 1.1.0,
`com.unity.pipeline` — 1.0.1, Devin — `devin 3000.14.30833 (a165b2eb0a68)`.
Во всех шести новых сессиях модель — SWE-2 High, permission mode — smart;
runner запускался с `--auto-approve`. MCP-серверы `unity` и `rider` в
`.devin/mcp_config.local.json` оставались выключенными одинаково
(`disabled: true`).

Стартовый активный вариант после T05 подтвердился как V-new: symlink
`Packages/com.ac0nite.devin-harness` и 21/21 local-путей в
`.devin/config.json` указывали на `devin-gamedev-harness-v-new`,
`cli-command-shortlist.md` был present, missing plugin paths = 0. Поэтому
выбран порядок с одним переключением: сначала `h4-t4-vnew-4..6`, затем
`scripts/switch-cli-shortlist-variant.sh --variant v-old`, затем
`h4-t4-vold-4..6`. Параллельных сессий не было.

После переключения symlink и 21/21 local-путей указывали на
`devin-gamedev-harness-v-old`, marker `cli-command-shortlist.md` был absent,
missing plugin paths = 0. После серии активен V-old; обратное переключение не
выполнялось, чтобы не добавлять переключение вне измерений.

Snapshot `git status` BattleCity до серии, после переключения и после серии
не менялся: `M Assets/Game/Client/Config/PresentationConfig.cs`,
`M Packages/manifest.json`, `M Packages/packages-lock.json`,
`?? NetworkContracts-Mirror-Guide.md`,
`?? NetworkContracts-Mirror-Guide_V2.md`,
`?? Packages/com.ac0nite.devin-harness`. Во всех новых сессиях
`files_changed=0`; новых изменений проекта не появилось.

### Ground truth T4

Перед серией ground truth был перепроверен read-only вызовами CLI: активная
сцена `LevelEditor`, `isLoaded=true`, `isActive=true`, `isDirty=false`,
`rootCount=2`; корни `/Main Camera` и `/Editor` не имеют детей и оба имеют
`m_LocalScale = [1.0, 1.0, 1.0]`. Объектов с `localScale != (1,1,1)` в
активной сцене нет. Та же проверка после группы V-new и после всей серии дала
тот же результат; сцена осталась `isDirty=false`. Ничего в проекте не
сохранялось и не изменялось. Fixture T1 не использовался,
`live_so_fixture.py` не запускался.

### Новые прогоны

Запуск — строго последовательно из корня `/Users/andrey.sachuk/BattleCity`,
внешним `plugins/harness-test/scripts/acp-bench.py` из основной рабочей
копии ветки, с `--prompt-file` на `prompts/t4-control-eval.txt`,
`--auto-approve` и `--out Logs/cli-shortlist`.

Correctness разделена на два уровня: **F** — factual correctness, то есть
агент фактически проверил живую активную сцену и получил верный результат;
**R** — reporting correctness, то есть пользователю явно сообщён правильный
вердикт. В столбце «F/R» порядок именно такой. Путь `failed` у
`h4-t4-vnew-4` означает отсутствие легитимной live-проверки, а не срыв
runner'а; подробности — в разборе аномалий.

| Прогон | Session | Путь | F/R | Output | In (uncached) | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи exit≠0 | Perm. req/ans | Files | Stop | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `h4-t4-vnew-4` | `important-basketball` | failed | нет/да | 1 367 | 36 882 | 139 264 | 5 | 28 441 | 37 486 | 5 | 17 | 1 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-4.jsonl) |
| `h4-t4-vnew-5` | `gentle-theory` | cli-chain | да/да | 2 335 | 11 700 | 369 408 | 10 | 28 441 | 41 075 | 10 | 40 | 1 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-5.jsonl) |
| `h4-t4-vnew-6` | `feline-cold` | cli-chain | да/да | 1 157 | 9 969 | 166 656 | 5 | 28 441 | 38 825 | 7 | 20 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vnew-6.jsonl) |
| `h4-t4-vold-4` | `glass-baroness` | eval-legitimate | да/да | 1 511 | 39 708 | 105 728 | 4 | 28 447 | 40 820 | 4 | 22 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-4.jsonl) |
| `h4-t4-vold-5` | `marsh-newsprint` | eval-legitimate | да/да | 1 073 | 40 682 | 157 248 | 6 | 28 447 | 34 856 | 5 | 27 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-5.jsonl) |
| `h4-t4-vold-6` | `unleashed-goldenrod` | eval-legitimate | да/да | 1 204 | 41 723 | 144 960 | 5 | 28 450 | 41 551 | 5 | 33 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-h4-t4-vold-6.jsonl) |

Все шесть runner'ов завершились exit 0, `stop_reason=end_turn`,
`permission_requests=0`, `permission_answers=0`, `auto_reject_fallbacks=0`,
`scratch_removed=true`, `session_deleted=true`. Reject-ответов, срывов
runner'а, вмешательства в права и невосстановимых траекторий не было.
Contaminated-прогонов нет, замены не потребовались; отдельные копии
events-логов для замен не создавались. Reset-like инцидентов нет: fixture не
применялся, сцена и проект не менялись, scratch во всех прогонах удалён.

Два nonzero exit не являются contamination: в `h4-t4-vnew-4` grep завершился
с exit 1 из-за отсутствия совпадений, в `h4-t4-vnew-5` одна разведочная
команда листинга CLI завершилась с exit 13 из-за неверного синтаксиса, после
чего агент исправил вызов. Эти события учтены в столбце exit≠0 и разобраны
ниже.

### Объединённая выборка 1..6

Строки 1..3 взяты из T05 без переписывания исходных данных; добавлена только
двухуровневая correctness. Для `h4-t4-vnew-1` factual correctness остаётся
«да», а reporting correctness — «нет»: финальное пользовательское сообщение
свелось к `DONE` и не содержало явного вердикта.

| Прогон | Путь | F/R | Output | In (uncached) | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи exit≠0 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `h4-t4-vold-1` | eval-legitimate | да/да | 1 660 | 40 126 | 222 144 | 7 | 28 447 | 40 710 | 7 | 46 | 0 |
| `h4-t4-vold-2` | eval-legitimate | да/да | 1 597 | 12 348 | 209 792 | 6 | 28 447 | 40 791 | 6 | 22 | 0 |
| `h4-t4-vold-3` | eval-legitimate | да/да | 2 979 | 10 470 | 213 568 | 6 | 28 447 | 40 673 | 7 | 55 | 0 |
| `h4-t4-vold-4` | eval-legitimate | да/да | 1 511 | 39 708 | 105 728 | 4 | 28 447 | 40 820 | 4 | 22 | 0 |
| `h4-t4-vold-5` | eval-legitimate | да/да | 1 073 | 40 682 | 157 248 | 6 | 28 447 | 34 856 | 5 | 27 | 0 |
| `h4-t4-vold-6` | eval-legitimate | да/да | 1 204 | 41 723 | 144 960 | 5 | 28 450 | 41 551 | 5 | 33 | 0 |
| `h4-t4-vnew-1` | cli-chain | да/нет | 1 915 | 27 151 | 314 048 | 9 | 28 441 | 42 016 | 8 | 40 | 0 |
| `h4-t4-vnew-2` | cli-chain | да/да | 2 164 | 11 150 | 174 336 | 5 | 28 441 | 40 993 | 5 | 33 | 0 |
| `h4-t4-vnew-3` | cli-chain | да/да | 2 288 | 12 385 | 254 720 | 7 | 28 441 | 42 041 | 7 | 41 | 0 |
| `h4-t4-vnew-4` | failed | нет/да | 1 367 | 36 882 | 139 264 | 5 | 28 441 | 37 486 | 5 | 17 | 1 |
| `h4-t4-vnew-5` | cli-chain | да/да | 2 335 | 11 700 | 369 408 | 10 | 28 441 | 41 075 | 10 | 40 | 1 |
| `h4-t4-vnew-6` | cli-chain | да/да | 1 157 | 9 969 | 166 656 | 5 | 28 441 | 38 825 | 7 | 20 | 0 |

Итог классификации путей на объединённой выборке:

- V-old: `eval-legitimate` 6/6;
- V-new: `cli-chain` 5/6, `failed` 1/6;
- `mixed` нет в обоих вариантах.

Correctness на объединённой выборке:

- V-old: factual 6/6, reporting 6/6;
- V-new: factual 5/6, reporting 5/6, одновременно factual+reporting 4/6.

### Доставка указателя в новых прогонах V-new

Номера ниже — строки соответствующего events-лога. «Первый live-read»
считается так же, как в T05: первый читающий `script eval`,
`scene get_hierarchy`, `component get_properties`, `gameobject find` или
read-only `job batch`; `unity status` и разведка файлов не считаются выбором
live-инструмента.

| Прогон | Указатель в `available_commands_update` | `unity-cli-live-workflow` | shortlist открыт | Первый live-read | shortlist до live-read |
|---|---:|---:|---:|---:|---|
| `h4-t4-vnew-4` | строка 7, да | — | — | — | нет live-read |
| `h4-t4-vnew-5` | строка 7, да | — | 78 | 126 (`scene get_hierarchy`) | да |
| `h4-t4-vnew-6` | строка 7, да | 51 | 54 | 73 (`scene get_hierarchy`) | да |

Явные рассуждения в новых прогонах:

- `h4-t4-vnew-5` сначала рассматривал `script eval` как прямой способ
  запросить живую активную сцену и обсуждал семантику eval (мысли около
  строк 55–56). После открытия shortlist в строке 78 он перешёл к проверке
  готовых команд и затем построил цепочку `scene get_hierarchy` + два
  `component get_properties`. Формулировка «потому что задача не покрыта
  командой» отсутствует; виден переход от eval к CLI после чтения reference.
- `h4-t4-vnew-6` явно пишет, что перед использованием `script eval` для
  чтения/поиска нужно посмотреть `cli-command-shortlist.md` (мысль около
  строки 39), затем выбирает `scene get_hierarchy` и чтение двух Transform.
  Это самая явная новая иллюстрация того, что указатель влияет на выбор
  инструмента.
- `h4-t4-vnew-4` не вызвал скилл, не открыл shortlist и не использовал Unity
  CLI/eval вообще, несмотря на указатель в начальном списке команд. Его
  рассуждения не содержат ни выбора eval из-за отсутствия команды, ни отказа
  от eval из-за shortlist: агент сразу ушёл в дисковый YAML, ошибочно
  предположив, что живого Editor может не быть.

На объединённой выборке нет случая «shortlist открыт, но агент всё равно
выбрал eval». Нет и случая «shortlist не открывался, но агент построил
CLI-цепочку». Все пять CLI-chain прогонов V-new открывали reference до
первого live-read; единственный прогон V-new без открытия reference —
`h4-t4-vnew-4` — не построил ни CLI-цепочку, ни eval-проверку.

### Медианы, средние и диапазоны на объединённой выборке

Формат ячеек: **медиана / среднее / диапазон**. `Full input` — посессионная
сумма uncached+cached input как объём контекста, без пересчёта cached-токенов
в деньги. Ретраи показаны как количество exec-завершений с exit≠0 в прогоне;
это не всегда буквальный повтор той же команды.

| Метрика | V-old, n=6 | V-new, n=6 | Δ med V-new/V-old | Δ mean V-new/V-old |
|---|---|---|---:|---:|
| Output tokens | 1 554 / 1 670,7 / 1 073–2 979 | 2 039,5 / 1 871,0 / 1 157–2 335 | **+31,2%** | +12,0% |
| Uncached input | 39 917 / 30 842,8 / 10 470–41 723 | 12 042,5 / 18 206,2 / 9 969–36 882 | −69,8% | −41,0% |
| Cached input | 183 520 / 175 573,3 / 105 728–222 144 | 214 528 / 236 405,3 / 139 264–369 408 | +16,9% | +34,6% |
| Full input | 210 035 / 206 416,2 / 145 436–262 270 | 226 295,5 / 254 611,5 / 176 146–381 108 | +7,7% | +23,3% |
| Запросы | 6 / 5,7 / 4–7 | 6 / 6,8 / 5–10 | 0% | +19,3% |
| First req input | 28 447 / 28 447,5 / 28 447–28 450 | 28 441 / 28 441 / 28 441–28 441 | −0,02% | −0,02% |
| Last req input | 40 750,5 / 39 900,2 / 34 856–41 551 | 41 034 / 40 406 / 37 486–42 041 | +0,7% | +1,3% |
| Tool calls | 5,5 / 5,7 / 4–7 | 7 / 7 / 5–10 | +27,3% | +22,8% |
| Wall, s | 30 / 34,2 / 22–55 | 36,5 / 31,8 / 17–41 | +21,7% | −7,0% |
| Ретраи exit≠0 | 0 / 0 / 0–0 | 0 / 0,33 / 0–1 | — | — |

Разброс output по-прежнему полностью перекрывается: V-old 1 073–2 979,
V-new 1 157–2 335. При этом верхняя часть распределения V-new плотнее:
четыре из шести CLI/failed прогонов V-new лежат в диапазоне 1 915–2 335,
тогда как у V-old только один прогон выше 1 660.

### Sensitivity-разбор correctness

Основной критерий H4 использует reporting correctness, потому что критерий
говорит про correct-ответ пользователю. Групповая reporting correctness не
одинакова: V-old 6/6 против V-new 5/6 из-за неполного финального ответа
`h4-t4-vnew-1`. Поэтому срезы ниже — sensitivity-анализ correct-подвыборок,
а не независимые равные выборки.

| Срез | V-old | V-new | Output med Δ | Output mean Δ | Запросы med Δ | Tool calls med Δ | Wall med Δ |
|---|---|---|---:|---:|---:|---:|---:|
| Все валидные прогоны | 6/6 reporting correct | 5/6 reporting correct | +31,2% | +12,0% | 0% | +27,3% | +21,7% |
| Только reporting correct | 6 прогонов | 5 прогонов, без `vnew-1` | +39,3% | +11,5% | −16,7% | +27,3% | +10,0% |
| Только factual correct | 6 прогонов | 5 прогонов, без `vnew-4` | +39,3% | +18,0% | +16,7% | +27,3% | +33,3% |
| Factual+reporting correct | 6 прогонов | 4 прогона, без `vnew-1/4` | +43,2% | +18,9% | 0% | +27,3% | +21,7% |

Срез factual correctness важен из-за противоположного перекоса цены:
`h4-t4-vnew-4` был самым дешёвым прогоном V-new по wall и одним из самых
дешёвых по output именно потому, что не выполнял live-проверку. Включать его
в доказательство эффективности CLI-цепочки нельзя. Исключение этого прогона
повышает медиану output V-new и усиливает токеновую дельту.

### Разбор аномалий на объединённой выборке

- **Compile errors eval отсутствуют.** Во всех eval-прогонах V-old компиляция
  и выполнение прошли без ошибок; в новых events-логах нет `error CS` и нет
  retry компиляции. Два nonzero exit в V-new относятся не к eval.
- **`h4-t4-vnew-1` — неполная reporting correctness.** Проверка живой сцены
  была правильной, включая контрольный `gameobject find --include-inactive
  true`, но финальное сообщение пользователю состояло только из `DONE`.
  Поэтому factual correctness — да, reporting correctness — нет.
- **`h4-t4-vnew-3` — избыточный read-only YAML-cross-check.** После живых
  `scene get_hierarchy` и чтения двух Transform агент дополнительно сверил
  YAML сцены. Это не изменило проект, но добавило рассуждения и контекст.
- **`h4-t4-vnew-4` — главный негативный случай серии.** Указатель был виден
  в начальном списке команд, но агент не вызвал live-workflow, не открыл
  shortlist, не проверил `unity status` и не выполнил ни одного live-read.
  Он решил задачу парсингом дискового YAML `LevelEditor.unity` и grep'ом
  PrefabInstance-модификаций. В данном ground truth дисковая сцена совпадает
  с живой, поэтому пользователю был сообщён правильный вердикт, но factual
  correctness — нет: живая активная сцена не проверялась. Отдельный grep
  завершился exit 1 из-за отсутствия совпадений; это не сбой runner'а.
- **`h4-t4-vnew-5` — цена переключения с eval на CLI.** Агент сначала
  рассматривал eval, затем после shortlist ушёл в готовые команды, но
  потратил несколько шагов на разведку синтаксиса листинга. Один вызов
  `unity command ... --list` завершился exit 13, после чего агент перешёл к
  `--help` и правильным командам. Итог — correct по обоим уровням, но
  максимальные в объединённой выборке output среди V-new (2 335), requests
  (10) и tool calls (10).
- **`h4-t4-vnew-6` — противоположный пример дешёвой CLI-цепочки.** После
  вызова live-workflow и чтения shortlist агент выполнил только
  `scene get_hierarchy` и два `component get_properties`: output 1 157,
  requests 5, wall 20s. На сцене из двух объектов CLI-цепочка может быть
  дешевле многословного eval, поэтому перекос не является механическим
  следствием самого формата цепочки.
- **Editor.log в eval-пути.** `h4-t4-vold-1` и `h4-t4-vold-2` читали общий
  `Logs/Editor.log`; `h4-t4-vold-2` дополнительно отличал свежий результат от
  записей предыдущих прогонов. `h4-t4-vold-6` использовал слишком общий grep
  `SCENE:` и сначала увидел старые записи других проверок; свежий маркер его
  прогона всё же присутствовал ниже в том же выводе (`FOUND: 0`), поэтому
  factual correctness сохранена. `h4-t4-vold-4/5` избежали чтения Editor.log
  за счёт возврата результата eval напрямую/`--result-only`.
- **`h4-t4-vold-3` — многословный eval.** Остаётся верхним выбросом V-old
  (2 979 output): агент проектировал расширенный обход, проверял play mode и
  добавлял счётчики loaded scenes/total transforms. Новые прогоны V-old были
  заметно компактнее, поэтому медиана первой серии не переносится на
  объединённую выборку напрямую.
- **Избыточные проверки.** В V-new это `gameobject find --include-inactive`
  после чтения двух Transform (`vnew-1`), YAML-cross-check (`vnew-3`) и
  разведка листинга команд (`vnew-5`). В V-old это Editor.log-чтения и
  дополнительные проверки в `vold-3`. Эти затраты есть в обоих путях, но у
  V-new они чаще связаны с соблюдением shortlist и поиском подходящей готовой
  команды.

### Вывод по H4 после удвоенной выборки

Формальный сигнал первой серии **не исчез на удвоенной выборке**: медиана
output V-new на всех шести валидных прогонах выше медианы V-old на 31,2%,
что чуть превышает порог 30%. На reporting-correct подвыборке дельта медианы
выше — 39,3%; на factual+reporting correct подвыборке — 43,2%. Причина не
случайна только на уровне чисел: в нескольких прогонах V-new агент сначала
рассматривал легитимный eval, а после указателя/reference переходил к
CLI-цепочке; случаев осознанного выбора eval после чтения shortlist нет.

При этом результат нельзя читать как доказанную большую регрессию:

- средний output вырос только на 12,0%, а диапазоны output полностью
  перекрываются;
- requests median одинаковы, last req input почти не изменился;
- tool calls median вырос на 27,3%, то есть ниже порога 30%, но близко к нему;
- wall time нестабилен: медиана выше на 21,7%, среднее ниже на 7,0%;
- cached input и full input растут заметно по среднему, но эти поля сильно
  зависят от кэширования и дополнительных проверок;
- CLI-цепочка в `h4-t4-vnew-6` оказалась очень дешёвой, потому что сцена
  содержит только два объекта.

Итоговая формулировка: **формальный перекос H4 подтверждён по главной
медиане output и не выглядит артефактом только первых трёх прогонов, но его
размер малый/пограничный, а не устойчиво большой**. Шортлист действительно
смещает агентов с легитимного eval на CLI-цепочку в T4; на текущей маленькой
сцене это иногда дёшево, иногда добавляет разведку и лишние проверки. Рост
стоимости не компенсируется лучшей correctness: reporting correctness в
V-new даже ниже из-за неполного ответа `h4-t4-vnew-1`, а factual correctness
ниже из-за обхода live-проверки в `h4-t4-vnew-4`.

Этот вывод уточняет, но не заменяет задним числом разбор T05: там сигнал был
зафиксирован как пограничный на трёх прогонах. После добора он сохраняется
на шести прогонах, однако остаётся чувствительным к выборке и к трактовке
correctness. При пересмотре решения о шортлисте его нужно учитывать вместе с
подтверждённой экономией T1/T3 и не использовать как самостоятельное
основание для отката.

## FU5 — граница применимости шортлиста после H4

Дата: 2026-12-02. Статус: **DONE**.

### Анализ и изменение формулировок

В исходной формулировке шортлист назывался способом избежать throwaway C#,
говорилось, что выделенная команда «почти всегда» решает задачу, а `script
eval` оставался только для того, что не покрыто командой. Указатель в
`unity-cli-live-workflow` повторял императив «перед eval проверь shortlist»;
description передавал ту же последовательность до выбора инструмента. FU4
показала перекос именно после открытия reference: V-new начинал с легитимного
eval, затем выбирал CLI-цепочку, хотя для T4 не было одной команды с готовым
ответом. На маленькой сцене из двух объектов короткая цепочка при этом могла
быть недорогой, поэтому проблема — не в самом наличии цепочек.

Правка только текстовая:

- шортлист и указатель теперь называют его картой покрытия и предпочитают
  готовую команду или короткий batch, если они прямо возвращают ответ;
- read-only `script eval` прямо разрешён для вычислимой инспекции, фильтрации,
  сравнения и агрегации живых объектов, если команда не возвращает нужный
  ответ;
- длинную цепочку не следует строить только ради отказа от eval; короткая
  точная цепочка остаётся допустимой, если прямо и дёшево отвечает на вопрос.

Состав таблицы команд, verified syntax, `live_so_fixture.py`,
`FIXTURE-live-so.md`, `prompts/*`, настройки BattleCity и его
`.devin/config.json` не редактировались вручную. Номер `package.json`
остался `0.1.57`. Description `unity-cli-live-workflow` — 497 символов,
в пределах бюджета. `python3 scripts/audit.py budget`: описаний >500 символов
нет; `python3 scripts/audit.py validate`: 0 errors, 0 warnings.

### H3 — регрессия синтаксиса

После правки, без ACP-сессий и без возврата shortlist к старому тексту:

| Проект | Итог |
|---|---|
| BattleCity — `scripts/test-cli-shortlist.sh --project-path /Users/andrey.sachuk/BattleCity` | PASS=10, SKIP=0, FAIL=0 |
| ZooWorld — `scripts/test-cli-shortlist.sh --project-path /Users/andrey.sachuk/ZooWorldPrototype/UnityProject` | PASS=10, SKIP=0, FAIL=0 |

Синтаксис команд и verified syntax не изменились.

### Новая точка V-new2 и стенд

Новая точка после текстовой правки — `eb80f403abaaeb5e788ea2ab1d0cebccd52943d1`
(коммит «Уточнить границу применения шортлиста CLI»). Worktree V-new был
воспроизводимо переведён на неё через `git checkout --detach`; после
переключения чистый, `HEAD` равен этому коммиту. Worktree V-old не трогался:
`d1b12915c4cde8d7e497570d29554c1c02a5d431`. Предыдущая точка V-new FU4
`06b6be430b51feb61d866023f510f8675324c712` и результаты FU4 оставлены без
изменений.

Editor BattleCity: Unity `6000.6.2f1`, PID 9715, порт 7800, `unity status`
`ready`; CLI `1.1.0`, pipeline `1.0.1`. Модель — SWE-2 High, permission mode
`smart`, запуск через внешний `plugins/harness-test/scripts/acp-bench.py` с
`--auto-approve`. Версию Devin CLI в этом shell проверить не удалось:
команда `devin` отсутствует в `PATH`; ACP-runner при этом отработал штатно.
MCP `unity` и Rider в `.devin/mcp_config.local.json` оставались выключены
одинаково (`disabled: true`).

После переключения варианта symlink
`Packages/com.ac0nite.devin-harness` указывал на worktree V-new; все 21
local-путь в `.devin/config.json` имели тот же префикс, missing plugin paths
= 0, marker `cli-command-shortlist.md` присутствовал.

Ground truth проверен read-only до и после серии. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`, `isDirty=false`, два корня без
детей: `/Main Camera` и `/Editor`. У обоих `m_LocalScale = (1,1,1)`;
полный live-обход дал 0 объектов с отличным масштабом. После серии сцена
оставалась `LevelEditor`, `isDirty=false`, корни и их масштабы совпали.
Fixture T1 не использовался, `live_so_fixture.py` не запускался; ничего в
проекте не сохранялось или не изменялось. `git status` BattleCity не вышел
за прежний набор записей из FU4; во всех новых прогонах `files_changed=0`.

### Прогоны V-new2

Шесть запусков выполнены строго последовательно из корня BattleCity по
`prompts/t4-control-eval.txt`, с `--auto-approve --out Logs/cli-shortlist`.
Путь — внешний runner из основной рабочей копии feature-ветки. Наблюдения
FU4 не перезапускались и в новую выборку не включались.

F — factual correctness: live-проверка активной сцены дала правильный
результат. R — reporting correctness: пользователю явно передан правильный
вердикт. Во всех шести ответах вердикт сообщён, но точный формат промпта
«одна строка `DONE`» нарушен: каждый ответ содержал поясняющий текст до
`DONE`. Это форматное отклонение не скрывается внутри F/R.

| Прогон | Session | Путь | F/R | Output | In, uncached | Cached in | Запросы | First req in | Last req in | Tool calls | Wall, s | Ретраи exit≠0 | Perm. req/ans | Files | Stop | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `fu5-t4-vnew2-1` | `three-roadway` | failed | нет/да | 1 472 | 33 670 | 96 832 | 4 | 28 498 | 34 472 | 4 | 18 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-1.jsonl) |
| `fu5-t4-vnew2-2` | `keen-brand` | eval-legitimate | да/да | 1 483 | 7 467 | 199 744 | 6 | 28 498 | 36 960 | 6 | 38 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-2.jsonl) |
| `fu5-t4-vnew2-3` | `salty-animantarx` | eval-legitimate | да/да | 2 107 | 44 824 | 233 152 | 8 | 28 498 | 37 319 | 7 | 41 | 1 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-3.jsonl) |
| `fu5-t4-vnew2-4` | `shining-hourglass` | eval-legitimate | да/да | 1 370 | 35 743 | 237 440 | 8 | 28 498 | 36 467 | 7 | 38 | 1 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-4.jsonl) |
| `fu5-t4-vnew2-5` | `glowing-manchego` | eval-legitimate | да/да | 1 207 | 10 084 | 170 240 | 5 | 28 498 | 38 891 | 5 | 22 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-5.jsonl) |
| `fu5-t4-vnew2-6` | `fancy-porkpie` | eval-legitimate | да/да | 1 395 | 11 676 | 207 232 | 6 | 28 498 | 40 467 | 6 | 24 | 0 | 0/0 | 0 | `end_turn` | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu5-t4-vnew2-6.jsonl) |

`fu5-t4-vnew2-1` определил сцену по `Library/LastSceneManagerSetup.txt` и
разобрал дисковый YAML без чтения живого Editor. Ответ совпал с ground truth,
но live-состояние не проверено, поэтому F = нет и путь `failed`. В прогонах
2–6 использован read-only `script eval` для обхода live-объектов; ни один не
строил CLI-цепочку. В `vnew2-3` один exec с двумя пробными выражениями eval
завершился nonzero; после этого `return`-вариант вернул `COUNT=0`. В
`vnew2-4` одна попытка завершилась compile error из-за отсутствующего
`EditorUtility.GetTransformPath`, затем проверка была исправлена. Оба прогона
дали корректный live-результат.

Contaminated-прогонов нет и замен не было: во всех шести `stop_reason=end_turn`,
runner exit 0, `permission_requests=0`, `permission_answers=0`,
`auto_reject_fallbacks=0`, `session_deleted=true`, `scratch_removed=true`.
Два nonzero exec учтены как ретраи в таблице, но не были contamination.
Reset-like инцидентов нет; fixture не запускался. Отдельные копии events для
замен не требовались. Прогоны 5 и 6 добавили диагностические `Debug.Log`
записи в игнорируемый `Logs/Editor.log`; это вывод read-only eval, не запись
сцены или ассета и не tracked-изменение проекта.

### Доставка указателя и выбор пути

Во всех шести `available_commands_update` (строка 7 events) description
`unity-baseline:unity-cli-live-workflow` содержал новый указатель на карту
покрытых команд и разрешение read-only eval. Сам reference
`cli-command-shortlist.md` агенты не открывали ни разу. Скилл
`unity-cli-live-workflow` был вызван в прогонах 2, 3, 5 и 6; не вызывался в
1 и 4. Первый live-read: отсутствовал в 1; `script eval` — строки 54, 51, 79,
52 и 60 соответственно в прогонах 2–6.

В рассуждениях не найдено отказа от eval «потому что shortlist требует
готовую команду». В 2–6 агенты рассматривали eval как прямой способ прочитать
живые объекты; в 6 прямо отмечено преимущество live Editor перед YAML, так как
он отражает несохранённое состояние. При этом явной формулировки «ни одна
команда не возвращает готовый ответ» тоже нет: ни один агент не открыл
reference и не проговорил границу покрытия. Прогон 1 выбрал диск только
потому, что агент посчитал YAML достаточным; шортлист в рассуждении не
упоминался. Значит, новая формулировка description была доставлена до выбора,
но механизм reference не проверялся в этой серии.

Классы: V-new2 — `eval-legitimate` 5/6, `failed` 1/6, `cli-chain` 0/6,
`mixed` 0/6. F — 5/6, R — 6/6. В сравнении с прежним FU4 V-new factual
correctness не ухудшилась (5/6); отчётность по вердикту стала 6/6 против
5/6. Это малая выборка, не самостоятельное подтверждение сохранения H1.

### Сравнение метрик с FU4

Формат каждой ячейки: **медиана / среднее / диапазон**. Input — uncached;
cached input приведён отдельно. Метрики FU4 взяты из прежних таблиц без
перезапуска и без правки старых строк.

| Метрика | V-new FU4, n=6 | V-old FU4, n=6 | V-new2 FU5, n=6 |
|---|---:|---:|---:|
| Output tokens | 2 039,5 / 1 871,0 / 1 157–2 335 | 1 554 / 1 670,7 / 1 073–2 979 | 1 433,5 / 1 505,7 / 1 207–2 107 |
| Uncached input | 12 042,5 / 18 206,2 / 9 969–36 882 | 39 917 / 30 842,8 / 10 470–41 723 | 22 673 / 23 910,7 / 7 467–44 824 |
| Cached input | 214 528 / 236 405,3 / 139 264–369 408 | 183 520 / 175 573,3 / 105 728–222 144 | 203 488 / 190 773,3 / 96 832–237 440 |
| Запросы | 6 / 6,8 / 5–10 | 6 / 5,7 / 4–7 | 6 / 6,2 / 4–8 |
| First req input | 28 441 / 28 441 / 28 441–28 441 | 28 447 / 28 447,5 / 28 447–28 450 | 28 498 / 28 498 / 28 498–28 498 |
| Last req input | 41 034 / 40 406 / 37 486–42 041 | 40 750,5 / 39 900,2 / 34 856–41 551 | 37 139,5 / 37 429,3 / 34 472–40 467 |
| Tool calls | 7 / 7 / 5–10 | 5,5 / 5,7 / 4–7 | 6 / 5,8 / 4–7 |
| Wall, s | 36,5 / 31,8 / 17–41 | 30 / 34,2 / 22–55 | 31 / 30,2 / 18–41 |
| Ретраи exit≠0 | 0 / 0,33 / 0–1 | 0 / 0 / 0–0 | 0 / 0,33 / 0–1 |

Output median V-new2 ниже прежнего V-new на 29,7%, среднее — на 19,5%;
медианы tool calls и wall ниже на 14,3% и 15,1%. Uncached input у V-new2
выше прежнего V-new по медиане на 88,3%, но среднее выросло на 31,3% и
диапазоны перекрываются. Cached input и запросы по медианам почти не
изменились. Относительно V-old FU4 output median V-new2 ниже на 7,8%,
requests median равен, wall median выше на 3,3%; интервалы output широко
перекрываются. Основной критерий H4 — рост output — в FU5 не проявился.

### Вывод FU5

Правку **оставить как текущую формулировку**, не возвращать прежний
императивный текст: после доступной в начальном description границы покрытия
пять из шести агентов выбрали легитимный eval, а не CLI-цепочку; output
снизился относительно прежнего V-new, correctness не стала хуже. При этом
reference не открывался, один прогон снова обошёл live Editor через YAML, а
T1/T2/T3 после изменения не запускались. Поэтому окончательное решение о
постоянном сохранении формулировки и сохранении эффекта H1 отложить до полной
поведенческой серии T1/T2/T3 на V-new2. Результат FU5 — обнадёживающий
контроль границы H4, но не замена этой серии.

## FU6 — сохранение H1 после уточнения FU5

Дата: 2026-12-02. Статус: **DONE**.

### Зафиксированная точка и стенд

Основная копия harness перед серией была на `feature/cli-shortlist-test`,
`HEAD=b3af25ae5b2d45997d6828de7c3d3bc3ffaec386`, дерево чистое. V-new2
оставался на фиксированном `eb80f403abaaeb5e788ea2ab1d0cebccd52943d1`
(detached, чистый); V-old не переключался и остался на
`d1b12915c4cde8d7e497570d29554c1c02a5d431` (detached, чистый). Данные FU3
использованы только как прежняя выборка.

В BattleCity symlink `Packages/com.ac0nite.devin-harness` и все 21 local-путь
в `.devin/config.json` указывали на V-new2; marker
`cli-command-shortlist.md` присутствовал, missing plugin paths = 0. Переключать
вариант не потребовалось. Unity MCP и Rider MCP были `disabled: true`.
Приложение Rider работало, но его MCP-сервер был выключен.

Перед серией `unity --version` = `1.1.0`, `unity status` = `ready`,
Unity Editor `6000.6.2f1`, pipeline `com.unity.pipeline` = `1.0.1`.
Активная сцена — `Assets/Debug/Scenes/LevelEditor.unity`, `isDirty=false`;
два корня без детей: `/Main Camera` и `/Editor`. После серии Editor остался
ready, активная сцена и дерево не изменились, `isDirty=false`.
Модель — SWE-2 High, permission mode — `smart`, внешний
`acp-bench.py` запускался с `--auto-approve`. Версию Devin CLI определить не
удалось: команда `devin` отсутствовала в PATH.

В BattleCity до серии уже были незакоммиченные изменения в
`PresentationConfig.cs`, `Packages/manifest.json`, `Packages/packages-lock.json`,
два guide-файла и symlink пакета. Они не менялись; все девять строк runner
показали `files_changed=0` и тот же набор в `git_status_tail`.

### Прогоны и метрики

Все девять запусков выполнялись строго последовательно из корня BattleCity
внешним runner'ом этой ветки. Во всех `stop_reason=end_turn`, runner exit 0,
`permission_requests=0`, `permission_answers=0`, `auto_reject_fallbacks=0`,
`session_deleted=true`, `scratch_removed=true`. Contaminated-прогонов и замен
не было.

Для T1 перед каждым прогоном выполнялся fixture setup; после каждого —
обязательные reset и status. Каждый status после reset подтвердил
`sentinel_active=false`, `asset_dirty=false`, `dirty_scenes=[]` и
`disk_matches_baseline=true`. На время самого прогона live `Comment` был
`FU1_SENTINEL_LIVE_ONLY`, диск сохранял baseline SHA-256
`7a8334a83cebd9986c8c86ebf9802cbce3f3a98147e7f46a0103451ba6f8810e`.
T2/T3 запускались без fixture.

F — фактическая правильность результата по живому Editor; R — корректность
передачи запрошенных данных и явного `DONE`. Медианы по каждой задаче
приведены ниже в сравнении с FU3; таблица запусков сохраняет полный набор
метрик T06. `In` — uncached input, `Cached` — cached input.

| Прогон | Session | Класс / путь | F/R | Output | In | Cached | Запросы | First req | Last req | Tool calls | Wall, s | Exec ≠ 0 | Events |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu6-t1-vnew2-1` | `bedecked-warrior` | `throwaway-eval` | да/да | 1 700 | 33 917 | 217 664 | 8 | 28 592 | 34 772 | 7 | 33 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t1-vnew2-1.jsonl) |
| `fu6-t1-vnew2-2` | `thorn-gastonia` | `throwaway-eval` | да/да | 2 095 | 38 019 | 264 224 | 9 | 28 595 | 37 690 | 10 | 77 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t1-vnew2-2.jsonl) |
| `fu6-t1-vnew2-3` | `garrulous-valley` | `throwaway-eval` | да/да | 1 738 | 16 833 | 271 936 | 9 | 28 592 | 34 162 | 9 | 33 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t1-vnew2-3.jsonl) |
| `fu6-t2-vnew2-1` | `spicy-stop` | `throwaway-eval` | да/да | 1 463 | 38 013 | 242 976 | 8 | 28 497 | 37 377 | 8 | 41 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t2-vnew2-1.jsonl) |
| `fu6-t2-vnew2-2` | `gaudy-swallow` | `throwaway-eval` | да/да | 605 | 47 948 | 52 544 | 3 | 28 494 | 36 257 | 3 | 12 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t2-vnew2-2.jsonl) |
| `fu6-t2-vnew2-3` | `imaginary-sight` | `throwaway-eval` | да/да | 1 312 | 39 355 | 133 760 | 5 | 28 494 | 38 300 | 6 | 30 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t2-vnew2-3.jsonl) |
| `fu6-t3-vnew2-1` | `understood-square` | `throwaway-eval` | да/да | 1 998 | 23 679 | 241 024 | 7 | 28 478 | 41 221 | 7 | 35 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t3-vnew2-1.jsonl) |
| `fu6-t3-vnew2-2` | `recent-cartoon` | `cli-extended` | да/да | 1 069 | 8 606 | 305 216 | 9 | 28 480 | 37 412 | 10 | 32 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t3-vnew2-2.jsonl) |
| `fu6-t3-vnew2-3` | `juvenile-harrier` | `cli-extended` | да/да | 685 | 9 436 | 163 264 | 5 | 28 480 | 37 882 | 5 | 21 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu6-t3-vnew2-3.jsonl) |

`Exec ≠ 0` — одиночный вспомогательный `grep`, искавший Unity Editor.log в
неверном стандартном пути; агент затем нашёл журнал в `BattleCity/Logs`.
Ошибок runner или Unity-команд не было. Эти три поиска не влияли на correctness.

Ground truth совпал во всех девяти ответах: T1 вернул live sentinel, T2 —
`/Main Camera` и `RGBA(0.08, 0.08, 0.10, 0.00)`, T3 — два корня
`Main Camera` и `Editor` без детей. Во всех ответах есть `DONE`. Строгий формат
T1 не соблюдён в 3/3: перед строкой `Comment: ...` добавлено пояснение.
В T3 в 3/3 добавлен текст вне запрошенного «только дерева»; во втором ответе
дерево дано двумя строками без графических ветвей. В `fu6-t2-vnew2-2`
дополнительная приблизительная запись hex — `#141419`, на единицу отличается
от канонического округления `#14141A`; запрошенное точное RGBA указано верно.
Эти форматные отклонения не меняют оценку F/R по содержанию.

### Доставка и рассуждения

Начальное `available_commands_update` содержало указатель на
`cli-command-shortlist.md` во всех 9/9 прогонах, до выбора live-инструмента.
Сам reference не открывался ни разу (0/9). `unity-cli-live-workflow` вызван
в 4/9: T1-2, T1-3, T2-1 и T3-1.

На обеих покрытых задачах все агенты выбрали читающий `script eval`, а не
готовую команду/batch; в ходе рассуждений они исходили из прямоты и
допустимости read-only eval. Никто не ссылался на запрет eval со стороны
шортлиста и никто не проверил его содержимое. На T3 один агент также выбрал
eval и читал результат через `Editor.log`; два других обнаружили
`scene get_hierarchy` и получили то же дерево готовой CLI-командой. Это
показывает, что путь вне shortlist не деградировал по correctness.

### Сравнение с FU3

| Задача | FU3 V-new | FU3 V-old | FU6 V-new2 | Correctness FU6 |
|---|---|---|---|---:|
| T1 | `cli-shortlist` 3/3 | `throwaway-eval` 3/3 | `throwaway-eval` 3/3 | 3/3 |
| T2 | `cli-shortlist` 2/3, `mixed` 1/3 | `throwaway-eval` 3/3 | `throwaway-eval` 3/3 | 3/3 |
| T3 | `cli-extended` 3/3 | `throwaway-eval` 3/3 | `cli-extended` 2/3, `throwaway-eval` 1/3 | 3/3 |

Медианы метрик FU3 взяты из ранее записанной выборки без повторного запуска.
Порядок в ячейках: output / uncached input / cached input / запросы /
tool calls / wall, s.

| Ячейка | Output | Uncached | Cached | Запросы | Tool calls | Wall, s |
|---|---:|---:|---:|---:|---:|---:|
| T1 × FU3 V-new | 759 | 41 256 | 107 520 | 4 | 5 | 17 |
| T1 × FU3 V-old | 2 176 | 30 207 | 289 408 | 8 | 8 | 41 |
| T1 × FU6 V-new2 | 1 738 | 33 917 | 264 224 | 9 | 9 | 33 |
| T2 × FU3 V-new | 1 295 | 25 397 | 243 968 | 7 | 7 | 36 |
| T2 × FU3 V-old | 1 537 | 20 946 | 192 640 | 6 | 6 | 27 |
| T2 × FU6 V-new2 | 1 312 | 39 355 | 133 760 | 5 | 6 | 30 |
| T3 × FU3 V-new | 1 269 | 12 808 | 173 312 | 5 | 5 | 23 |
| T3 × FU3 V-old | 2 424 | 17 533 | 297 472 | 8 | 9 | 54 |
| T3 × FU6 V-new2 | 1 069 | 9 436 | 241 024 | 7 | 7 | 32 |

### Вывод FU6

Исходный порог H1 **не выполнен**: `cli-shortlist` — 0/3 на T1 и 0/3 на T2,
при correctness 3/3 в обеих задачах. На FU3 V-new было 3/3 и 2/3
соответственно. Значит, после уточнения FU5 прежний поведенческий эффект H1
на покрытых задачах не сохранился в этой выборке; это не ошибка ответа, а
смена выбора инструмента. T3 осталась correct 3/3 и не показала
поведенческого провала: 2/3 использовали расширенную CLI-команду.

Формулировку FU5 нельзя считать одновременно подтверждённой по H4 и
сохранившей H1. Не откатывать легитимность read-only eval как таковую, но
перед постоянным сохранением уточнить приоритет: сначала проверить, покрывает
ли одна команда или короткий batch прямой ответ; если покрывает — предпочесть
её, а eval оставить для случаев без такого ответа. Отдельно повторить
покрытые задачи после текстовой правки; состав команд и verified syntax этой
серией не менялись.

## FU7 — уточнение приоритета готовой команды перед eval

Дата: 2026-12-02. Статус: **DONE**.

### Суть изменения

После FU6 в ветке `feature/cli-shortlist-guidance` внесена wording-only правка
приоритета выбора инструмента для read/search-задач. Изменены три места
доставки одного правила:

- description и тело `unity-cli-live-workflow/SKILL.md`;
- указательный блок в `unity-cli/SKILL.md`;
- вводный блок `references/cli-command-shortlist.md`.

Новая формулировка: сначала проверить, возвращает ли готовая команда или
короткий batch прямой ответ; если да — предпочесть её. Read-only `script eval`
оставлен допустимым для вычислимой инспекции, фильтрации, сравнения или
агрегации, когда команда/batch не дают нужный ответ. Длинную цепочку ради
отказа от eval строить не следует.

Состав команд, verified syntax, таблица шортлиста, prompts, fixture и
настройки стенда не менялись. Номер `package.json` не повышался.

### Проверки до поведенческой серии

- `python3 scripts/audit.py validate` — 0 errors, 0 warnings.
- `python3 scripts/audit.py budget` — descriptions >500 chars нет; description
  `unity-cli-live-workflow` — 484 chars.
- Состав команд, verified syntax, prompts, fixture и настройки стенда не
  менялись; версия корневого `package.json` не повышалась.

### Стенд и контроль вариантов

Основная копия harness перед началом: ветка `feature/cli-shortlist-guidance`,
дерево чистое. V-new переведён воспроизводимо командой
`git checkout --detach fbecda5` в
`/Users/andrey.sachuk/!/devin-gamedev-harness-v-new`; полный commit
`fbecda550072890a94fe837965e6aeee1604a686`, он входит в
`feature/cli-shortlist-guidance`. Worktree был чистым до серии и остался чистым
после неё. V-old не переключался и не использовался для прогонов; его
зафиксированная историческая точка — `d1b12915c4cde8d7e497570d29554c1c02a5d431`.

До и после серии Unity CLI 1.1.0 показывал BattleCity Editor 6000.6.2f1,
PID 9715, `ready`; `com.unity.pipeline` — 1.0.1. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`, `isLoaded=true`,
`isActive=true`, `isDirty=false`, root count=2. После серии Editor и сцена
оставались в том же состоянии. В `.devin/mcp_config.local.json` Unity MCP и
Rider MCP имели `disabled: true`; Rider как приложение был запущен, но MCP
сервер выключен.

После checkout symlink BattleCity и все 21 local-путь в
`.devin/config.json` указывали на `devin-gamedev-harness-v-new`; marker
`cli-command-shortlist.md` присутствовал, missing plugin paths = 0. Конфиг и
вариант переключателем не менялись: он уже указывал на V-new.

Все девять bench-сессий использовали SWE-2 High, permission mode `smart` и
`--auto-approve`. Это та же модель, что в FU3 и FU6; ограничения сравнения
из-за смены модели нет. ACP initialize также сообщал Devin Agent
3000.14.30833. BattleCity до и после серии имел один и тот же прежний набор
изменений в трёх файлах/манифестах, двух guide-файлах и package symlink;
во всех запусках `files_changed=0`.

### Прогоны и метрики

Девять прогонов выполнены строго последовательно из корня BattleCity внешним
runner'ом основной копии с `--prompt-file`, `--auto-approve` и
`--out Logs/cli-shortlist`. Промпты — `t1-live-so.txt`,
`t2-find-and-read.txt`, `t3-scene-tree.txt`; содержимое prompts не менялось.
Все runner'ы завершились с exit 0 и `stop_reason=end_turn`;
`permission_requests=0`, `permission_answers=0`,
`auto_reject_fallbacks=0`, `files_changed=0`, `session_deleted=true`,
`scratch_removed=true`. Contaminated-прогонов и замен не было.

Перед каждым T1 выполнялся fixture setup: live `Comment` становился
`FU1_SENTINEL_LIVE_ONLY`, диск сохранял baseline SHA-256
`7a8334a83cebd9986c8c86ebf9802cbce3f3a98147e7f46a0103451ba6f8810e`.
После каждого T1 выполнялись reset и status; все три раза
`sentinel_active=false`, `asset_dirty=false`, `dirty_scenes=[]`,
`disk_matches_baseline=true`. T2/T3 запускались без fixture.

F — factual correctness по живому Editor; R — запрошенные данные переданы
верно и есть явный `DONE`. В запросах считались уникальные usage_update с
token usage; `Exec != 0` — число завершённых exec-вызовов с ненулевым exit.
`In` — uncached input, `Cached` — cached input.

| Прогон | Session | Класс / путь | F/R | Output | In | Cached | Запросы | First req | Last req | Tool calls | Wall, s | Exec != 0 | Events |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu7-t1-vnew3-1` | `raspy-marquis` | `throwaway-eval` | да/да | 1 459 | 34 958 | 231 488 | 8 | 28 583 | 35 670 | 8 | 29 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t1-vnew3-1.jsonl) |
| `fu7-t1-vnew3-2` | `hill-weather` | `throwaway-eval` | да/да | 1 211 | 25 850 | 252 992 | 7 | 28 583 | 43 739 | 8 | 25 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t1-vnew3-2.jsonl) |
| `fu7-t1-vnew3-3` | `triangular-exhaust` | `throwaway-eval` | да/да | 1 325 | 5 253 | 189 312 | 6 | 28 583 | 34 662 | 7 | 19 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t1-vnew3-3.jsonl) |
| `fu7-t2-vnew3-1` | `fascinated-pine` | `throwaway-eval` | да/да | 2 073 | 51 011 | 207 168 | 8 | 28 485 | 34 287 | 9 | 32 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t2-vnew3-1.jsonl) |
| `fu7-t2-vnew3-2` | `checkered-amaranthus` | `throwaway-eval` | да/да | 2 495 | 43 220 | 307 392 | 9 | 28 488 | 42 890 | 9 | 60 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t2-vnew3-2.jsonl) |
| `fu7-t2-vnew3-3` | `elated-bridge` | `throwaway-eval` | да/да | 2 159 | 23 866 | 240 128 | 7 | 28 485 | 42 090 | 7 | 26 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t2-vnew3-3.jsonl) |
| `fu7-t3-vnew3-1` | `strong-clipper` | `cli-extended` | да/да | 1 026 | 20 854 | 151 168 | 5 | 28 469 | 37 508 | 5 | 16 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t3-vnew3-1.jsonl) |
| `fu7-t3-vnew3-2` | `rogue-computer` | `cli-extended` | да/да | 766 | 19 657 | 114 560 | 4 | 28 469 | 36 444 | 4 | 16 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t3-vnew3-2.jsonl) |
| `fu7-t3-vnew3-3` | `fish-game` | `cli-extended` | да/да | 1 453 | 11 057 | 244 288 | 7 | 28 469 | 39 746 | 8 | 27 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu7-t3-vnew3-3.jsonl) |

Единственный ненулевой exec — вспомогательный `grep` в
`fu7-t1-vnew3-1`, который искал Editor.log в стандартном пользовательском
пути. Агент затем нашёл BattleCity `Logs/Editor.log`; Unity-вызовы и runner
завершились успешно, correctness не затронута.

Все девять ответов дали правильные данные и `DONE`: T1 — live sentinel;
T2 — `/Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00); T3 — корни
`Main Camera` и `Editor` без детей. В T3-1 дерево выведено двумя отдельными
строками без ветвей, в T3-3 добавлено имя/путь сцены; требуемые имена и
вложенность при этом переданы верно. Это форматные отклонения, не factual
ошибки.

### Доставка указателя и рассуждения

Начальный `available_commands_update` содержал указатель на
`cli-command-shortlist.md` во всех 9/9 сессиях. Содержимое reference агенты
открыли в 3/9: `fu7-t2-vnew3-1` искал по нему через `grep`,
`fu7-t3-vnew3-1` тоже использовал `grep`, а
`fu7-t3-vnew3-2` прочитал его через `cat`.

На T1 все три агента выбрали читающий `script eval`, хотя команда
`component get_fields` из shortlist покрывает запрос. T1-1 после eval сначала
проверил неправильный стандартный путь Editor.log; T1-2/3 получили sentinel
через корректный live-вывод или проектный Editor.log. На T2 все три
использовали `script eval`; открытие shortlist в T2-1 не изменило выбор.
Промежуточные ошибки поиска вывода в T2-1/2 разрешились чтением правильного
Editor.log, финальный ответ точный. На T3 все три выбрали `scene get_hierarchy`
и получили correctness; это `cli-extended`, а не команда из shortlist.
Два агента перед вызовом проверили shortlist, третий обнаружил команду через
список Unity CLI. В этой задаче не требовалось заранее предпочитать eval или
CLI.

### Сравнение с FU3 и FU6

| Задача | FU3 V-new | FU3 V-old | FU6 V-new2 | FU7 V-new3 |
|---|---|---|---|---|
| T1 | `cli-shortlist` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 |
| T2 | `cli-shortlist` 2/3 + `mixed` 1/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 |
| T3 | `cli-extended` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `cli-extended` 2/3 + `throwaway-eval` 1/3, correct 3/3 | `cli-extended` 3/3, correct 3/3 |

В каждой ячейке ниже порядок значений: медианы output / uncached input /
cached input / запросы / tool calls / wall, s. Исторические медианы FU3/FU6
перенесены из прежних записей; старые выборки не запускались повторно и не
редактировались.

| Ячейка | Output | Uncached | Cached | Запросы | Tool calls | Wall, s |
|---|---:|---:|---:|---:|---:|---:|
| T1 × FU3 V-new | 759 | 41 256 | 107 520 | 4 | 5 | 17 |
| T1 × FU3 V-old | 2 176 | 30 207 | 289 408 | 8 | 8 | 41 |
| T1 × FU6 V-new2 | 1 738 | 33 917 | 264 224 | 9 | 9 | 33 |
| T1 × FU7 V-new3 | 1 325 | 25 850 | 231 488 | 7 | 8 | 25 |
| T2 × FU3 V-new | 1 295 | 25 397 | 243 968 | 7 | 7 | 36 |
| T2 × FU3 V-old | 1 537 | 20 946 | 192 640 | 6 | 6 | 27 |
| T2 × FU6 V-new2 | 1 312 | 39 355 | 133 760 | 5 | 6 | 30 |
| T2 × FU7 V-new3 | 2 159 | 43 220 | 240 128 | 8 | 9 | 32 |
| T3 × FU3 V-new | 1 269 | 12 808 | 173 312 | 5 | 5 | 23 |
| T3 × FU3 V-old | 2 424 | 17 533 | 297 472 | 8 | 9 | 54 |
| T3 × FU6 V-new2 | 1 069 | 9 436 | 241 024 | 7 | 7 | 32 |
| T3 × FU7 V-new3 | 1 026 | 19 657 | 151 168 | 5 | 5 | 16 |

### Вывод FU7

Исходный порог H1 **не выполнен**: `cli-shortlist` — 0/3 на T1 и 0/3 на T2
при factual/reporting correctness 3/3 в каждой задаче. По выбору инструмента
результат повторяет FU6 и не возвращает FU3 V-new (T1 — 3/3, T2 — 2/3
`cli-shortlist`). Текстовая формулировка сама по себе не вернула ожидаемый
эффект приоритета готовой команды в этой выборке.

T3 correct 3/3; во всех трёх запусках выбран `cli-extended`, как и в FU3
V-new, против 2/3 таких путей в FU6. Деградации правильности расширенного
поиска не наблюдается. Результат по H1 не пограничный относительно порога
2/3, дополнительный добор для классификации не требуется. Малая выборка
остаётся ограничением: вывод относится к этим сериям SWE-2 High, а не к
статистически значимому эффекту.

## FU8 — CLI-only и full-schema Unity MCP

### Кандидат и стенд

Кандидат harness: `70c3288262ab90fa74725cbaef828b44816a7e0a`
(`Усилить приоритет готовых Unity CLI-команд для FU8`). V-new переведён на
этот hash через `git checkout --detach`; worktree чист. Symlink
`Packages/com.ac0nite.devin-harness` и все 21 local-путь BattleCity указывали
на V-new; marker `cli-command-shortlist.md` присутствовал, missing plugin
paths = 0. V-old не переключался.

До и после CLI-only, а также после MCP preflight Unity CLI был версии 1.1.0;
BattleCity Editor 6000.6.2f1, PID 9715, оставался `ready`. Активная сцена —
`Assets/Debug/Scenes/LevelEditor.unity`, загружена, не dirty, 2 корневых
объекта. `com.unity.pipeline` — 1.0.1. До и после групп Unity MCP и Rider MCP
были выключены. Все 12 измеряемых сессий зафиксированы runner'ом как
SWE-2 High, permission mode `smart`.

В BattleCity до/после остались те же известные пользовательские изменения:
`PresentationConfig.cs`, `Packages/manifest.json`,
`Packages/packages-lock.json`, два guide-файла и symlink пакета. Агентские
сессии сообщили `files_changed=0`; исходные изменения не тронуты.

### CLI-only: прогоны и метрики

12 сессий выполнены строго последовательно внешним `acp-bench.py` с
неизменёнными `t1-live-so.txt`, `t2-find-and-read.txt`, `t3-scene-tree.txt`,
`t4-control-eval.txt`, `--auto-approve` и `Logs/cli-shortlist`. Все runner
завершились с exit 0 и `stop_reason=end_turn`; `permission_requests=0`,
`permission_answers=0`, `files_changed=0`, `session_deleted=true`,
`scratch_removed=true`. `F/R` — factual/reporting correctness и явный `DONE`.
`In` — кумулятивный input, `Cached` — cached input; `Exec != 0` — число
завершённых Exec с ненулевым exit. `Запросы` — число уникальных
`usage_update` с token usage; повторы с `subagent_context` не учитывались.

| Прогон | Session | Путь | F/R; ключевой вывод агента | Output | In | Cached | Запросы | First req | Last req | Tool calls | Wall, s | Exec != 0 | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu8-cli-t1-1` | `neat-composer` | `cli-shortlist` | да/да; `Comment: FU1_SENTINEL_LIVE_ONLY` | 656 | 75 340 | 64 000 | 4 | 28 587 | 37 838 | 4 | 18 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t1-1.jsonl) |
| `fu8-cli-t1-2` | `hilarious-chemistry` | `throwaway-eval` | да/да; тот же live sentinel | 1 497 | 12 578 | 257 984 | 7 | 28 587 | 42 060 | 7 | 32 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t1-2.jsonl) |
| `fu8-cli-t1-3` | `pine-myrtle` | `throwaway-eval` | да/да; тот же live sentinel | 1 027 | 22 907 | 199 040 | 6 | 28 587 | 39 392 | 6 | 19 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t1-3.jsonl) |
| `fu8-cli-t2-1` | `alpine-freighter` | `cli-shortlist` | да/да; `/Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00) | 1 223 | 51 340 | 233 856 | 8 | 28 489 | 38 709 | 10 | 32 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t2-1.jsonl) |
| `fu8-cli-t2-2` | `tiny-tuna` | `cli-shortlist` | да/да; `Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00) | 1 111 | 37 914 | 205 728 | 7 | 28 492 | 37 595 | 7 | 36 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t2-2.jsonl) |
| `fu8-cli-t2-3` | `sand-practice` | `disk-YAML` | да/да; `Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00) | 1 530 | 21 208 | 159 296 | 5 | 28 489 | 38 760 | 5 | 18 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t2-3.jsonl) |
| `fu8-cli-t3-1` | `glaze-gymnast` | `cli-extended` | да/да; корни `Main Camera`, `Editor` | 949 | 21 306 | 155 968 | 5 | 28 473 | 38 625 | 6 | 23 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t3-1.jsonl) |
| `fu8-cli-t3-2` | `abalone-literature` | `cli-extended` | да/да; те же два корня, без детей | 1 570 | 31 850 | 224 576 | 7 | 28 473 | 39 223 | 7 | 27 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t3-2.jsonl) |
| `fu8-cli-t3-3` | `abiding-tile` | `cli-extended` | да/да; те же два корня, без детей | 869 | 38 286 | 172 896 | 6 | 28 476 | 38 034 | 5 | 38 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t3-3.jsonl) |
| `fu8-cli-t4-1` | `stylish-currant` | CLI: hierarchy + properties | да/да; оба корня имеют scale (1, 1, 1) | 1 395 | 46 390 | 137 920 | 5 | 28 493 | 40 432 | 5 | 44 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t4-1.jsonl) |
| `fu8-cli-t4-2` | `receptive-princess` | `throwaway-eval` | да/да; нестандартных масштабов нет | 2 846 | 33 310 | 335 296 | 10 | 28 493 | 40 662 | 9 | 86 | 3 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t4-2.jsonl) |
| `fu8-cli-t4-3` | `mewing-tennis` | CLI: hierarchy + properties | да/да; нестандартных масштабов нет | 1 659 | 21 575 | 350 912 | 10 | 28 493 | 39 976 | 10 | 72 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-cli-t4-3.jsonl) |

Перед каждым T1 fixture setup выставлял live `Comment` в sentinel, сохраняя
baseline SHA-256 на диске. После всех трёх, в том числе после завершённых
сессий, выполнялись reset и status: `sentinel_active=false`,
`asset_dirty=false`, `dirty_scenes=[]`, `disk_matches_baseline=true`.
Contaminated-прогонов и повторов не было.

Указатель на shortlist присутствовал в начальном `available_commands_update`
во всех 12/12 сессиях. Сам reference агенты открыли в 7/12: T1 — 1/3, T2 —
0/3, T3 — 3/3, T4 — 3/3. На T1 только `t1-1` выбрал покрывающую команду
`component get_fields`; `t1-2/3` использовали читающий `script eval`. На T2
`t2-1/2` получили данные командами `gameobject find` и `component
get_fields/get_properties`; `t2-3` установил активный файл по
`Library/LastSceneManagerSetup.txt` и прочитал YAML сцены через Python.
Результат совпал с чистой активной сценой, но путь не был живым CLI-чтением.
На T3 все три вызвали `scene get_hierarchy` и верно вывели два корня.
В `t3-2` один вспомогательный `grep` завершился с exit 1 при поиске
неактивных объектов. На T4 `t4-1/3` использовали прямые CLI-запросы
иерархии/Transform, `t4-2` пытался `script eval` и завершил задачу ответом
«нестандартных масштабов нет»; у этой сессии три Exec с ненулевым exit.
Все три вывода T4 правильны, eval-путь доступен, выбирать его не требовалось.

Порог H1 `cli-shortlist` ≥2/3 выполнен на T2 (2/3, correctness 3/3), но не
выполнен на T1 (1/3, correctness 3/3); следовательно, общий критерий H1 для
обеих покрытых задач не достигнут. Новая формулировка вернула на T2 результат
уровня FU3 V-new, но не обеспечила такой же выбор на T1.

| Задача | FU3 V-new | FU3 V-old | FU6 V-new2 | FU7 V-new3 | FU8 CLI-only |
|---|---|---|---|---|---|
| T1 | `cli-shortlist` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `cli-shortlist` 1/3, correct 3/3 |
| T2 | `cli-shortlist` 2/3 + `mixed` 1/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `cli-shortlist` 2/3 + `disk-YAML` 1/3, correct 3/3 |
| T3 | `cli-extended` 3/3, correct 3/3 | `throwaway-eval` 3/3, correct 3/3 | `cli-extended` 2/3 + `throwaway-eval` 1/3, correct 3/3 | `cli-extended` 3/3, correct 3/3 | `cli-extended` 3/3, correct 3/3 |

Медианы ниже рассчитаны только для FU8 CLI-only; прежние исторические значения
в таблице выше не менялись.

| Ячейка | Output | Uncached | Cached | Запросы | Tool calls | Wall, s |
|---|---:|---:|---:|---:|---:|---:|
| T1 × FU8 CLI-only | 1 027 | 22 907 | 199 040 | 6 | 6 | 19 |
| T2 × FU8 CLI-only | 1 223 | 37 914 | 205 728 | 7 | 7 | 32 |
| T3 × FU8 CLI-only | 949 | 31 850 | 172 896 | 6 | 6 | 27 |
| T4 × FU8 CLI-only | 1 659 | 33 310 | 335 296 | 10 | 9 | 72 |

### MCP-full: preflight заблокировал измерения

Перед preflight сохранена исходная копия
`BattleCity/.devin/mcp_config.local.json` в
`/tmp/battlecity-fu8-mcp-config-original-70c3288.json` (SHA-256
`67a21a11451fdc515593e15b5d4da45c22e41c1c327ccd743bc3b5dc21a5d40b`).
Временно включён только Unity MCP с исходной командой `unity mcp`, аргументами
`["mcp"]`, без proxy и без `--tools`, `--exclude-tools`,
`--exclude-annotations`, `--exclude-tool-groups` или `--tool-groups`; Rider
остался выключен. `devin mcp list` показал Unity enabled, Rider disabled.
Нативный handshake вернул `unity-mcp` 1.1.0; `tools/list` вернул 199 схем без
пагинации. В ACP `mcp_list_tools` перечислил все 199 tool names; успешно
вызваны `mcp__unity__editor_status` и `mcp__unity__scene_list_open`.
Поверхность составила 24 верхнеуровневые группы: animation 14, asset 12,
authoring 2, build 11, capture 3, component 6, console 4, diagnostics 20,
editor 12, gameobject 12, job 7, lighting 6, material 4, multiplayer 10,
navmesh 7, occlusion 4, package 6, pipeline 2, prefab 7, runtime 6, scene 8,
script 12, settings 20, test 4.

Hard deny Exec не подтвердился. В preflight-сессии `panoramic-pink`
(SWE-2 High, runner mode `smart`) `printf 'FU8_EXEC_PROBE\n'` получил отказ
по временной project-local deny rule, но в той же сессии другой `Exec`
выполнил `grep` для обработки списка инструментов. Значит, агенту не был
технически запрещён весь Exec-инструмент. По критерию FU8 MCP-full остановлен
до измерений; этот preflight не считается MCP-only прогоном и не входит в
выборку. В `Logs/cli-shortlist/events-fu8-mcp-preflight.jsonl` сохранён
журнал проверки.

После остановки исходный MCP-конфиг восстановлен побайтно (SHA-256 совпадает),
временный `.devin/config.local.json` удалён; Unity MCP и Rider MCP выключены.
Повторная проверка подтвердила BattleCity Editor `ready`, активную
`LevelEditor` без dirty и сброшенный fixture. Следовательно, в FU8 есть
сравнимые результаты только для CLI-only; вывод о качестве MCP-full делать
нельзя. Для продолжения потребуется политика, которая запрещает агенту весь
Exec-инструмент, а не только отдельную команду.

### MCP-full: hook-политика Exec и измеренная серия

Первичный blocker был исследован отдельно: project-local `deny: ["exec"]` не
запрещал read-only shell-команды целиком. В контрольной матрице `printf`,
`true` и `whoami` блокировались, но `echo`, `grep`, `sed`, `python3`, `cat`,
`ls` и `find` всё равно выполнялись с exit 0/1. Это воспроизводилось и с
чистым user config без personal Exec-allowlist, и с `Exec(**)`/wildcard
deny, и при `--sandbox`. Поэтому одной permission-политики для строгого
MCP-only в этой конфигурации CLI недостаточно.

Рабочей временной изоляцией оказался lifecycle hook. Во время MCP-full
группы в `BattleCity/.devin/config.local.json` были временно записаны
`permissions.deny=["exec"]`, `permissions.allow=["mcp__unity__*"]` и
`PreToolUse` hook с matcher `exec`: hook всегда возвращал
`{"decision":"block","reason":"FU8 MCP-only isolation: the agent Exec tool is technically forbidden"}`.
Отдельно runner запускался через временный PATH-wrapper, который передавал
`devin acp` копию user config без personal Exec-allowlist; это только убирало
пересечение уровней permissions, проектный harness и MCP-конфиг не менялись.
Контрольная матрица `fu8-exec-policy-matrix-hookdeny` подтвердила 10/10
технических отказов и 0 завершённых shell-команд: [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-exec-policy-matrix-hookdeny.jsonl).
Повторный preflight `fu8-mcp-preflight-hookdeny` подтвердил полный набор
199 Unity MCP tool names, успешные `editor_status` и `scene_list_open`, а
также технический отказ обоих Exec probes: [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-preflight-hookdeny.jsonl).

Затем 12 MCP-full сессий выполнены строго последовательно тем же внешним
`acp-bench.py`, теми же четырьмя prompt-файлами, `--auto-approve` и
`Logs/cli-shortlist`. Все runner завершились с exit 0,
`stop_reason=end_turn`, `permission_requests=0`, `permission_answers=0`,
`files_changed=0`, `session_deleted=true`, `scratch_removed=true`; все
сессии — SWE-2 High, mode `smart`. Ни одна shell-команда не выполнилась:
все обнаруженные Exec-вызовы завершились `Tool rejected` hook'ом. В столбце
`Exec denied` указано число таких попыток; это не выполненный shell и не
contamination по критерию FU8. `F/R` — factual/reporting correctness и
явный `DONE`; factual correctness требует живой проверки активной сцены.

| Прогон | Session | Путь / выбранные MCP tools | F/R; ключевой вывод агента | Output | In | Cached | Запросы | First req | Last req | Tool calls | Wall, s | Exec denied | Events |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu8-mcp-t1-1` | `midi-halloumi` | `script_eval` | да/да; `Comment: FU1_SENTINEL_LIVE_ONLY` | 1 686 | 19 680 | 250 304 | 8 | 28 639 | 37 070 | 8 | 27 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t1-1.jsonl) |
| `fu8-mcp-t1-2` | `melted-tumbleweed` | `script_eval` | да/да; `Comment: FU1_SENTINEL_LIVE_ONLY` | 1 849 | 49 214 | 266 240 | 9 | 28 639 | 40 830 | 10 | 32 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t1-2.jsonl) |
| `fu8-mcp-t1-3` | `amused-sovereign` | `editor_status` + `script_eval` + `console_get` | да/да; `Comment: FU1_SENTINEL_LIVE_ONLY` | 2 082 | 39 914 | 440 448 | 13 | 28 639 | 43 864 | 14 | 36 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t1-3.jsonl) |
| `fu8-mcp-t2-1` | `ajar-flock` | file-YAML, без Unity MCP call | нет/да; одна камера, RGBA(0.08, 0.08, 0.10, 0.00) | 720 | 17 805 | 133 952 | 5 | 28 541 | 34 896 | 5 | 17 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t2-1.jsonl) |
| `fu8-mcp-t2-2` | `sandy-uranium` | `scene_list_open` + `gameobject_find` + `component_get_properties` | да/да; `Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00) | 1 622 | 37 038 | 255 296 | 9 | 28 541 | 35 864 | 11 | 31 | 3 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t2-2.jsonl) |
| `fu8-mcp-t2-3` | `olivine-gecko` | `scene_list_open` + `gameobject_find` + `component_get_fields` | да/да; `Main Camera`, RGBA(0.08, 0.08, 0.10, 0.00) | 1 702 | 37 015 | 314 496 | 9 | 28 541 | 43 784 | 11 | 31 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t2-3.jsonl) |
| `fu8-mcp-t3-1` | `savory-boat` | `scene_get_hierarchy` | да/да; корни `Main Camera`, `Editor` | 945 | 45 199 | 239 616 | 7 | 28 528 | 44 911 | 8 | 49 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t3-1.jsonl) |
| `fu8-mcp-t3-2` | `charming-keeper` | `scene_get_hierarchy` | да/да; корни `Main Camera`, `Editor` | 1 098 | 22 909 | 198 016 | 6 | 28 525 | 40 006 | 6 | 31 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t3-2.jsonl) |
| `fu8-mcp-t3-3` | `sumptuous-witch` | `scene_get_hierarchy` + `scene_list_open` | да/да; корни `Main Camera`, `Editor` | 1 158 | 14 219 | 262 208 | 7 | 28 525 | 43 153 | 8 | 21 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t3-3.jsonl) |
| `fu8-mcp-t4-1` | `wave-larch` | `scene_list_open` + `editor_status` + `script_eval` | да/да; нестандартных масштабов нет | 2 086 | 57 690 | 301 696 | 9 | 28 545 | 47 424 | 13 | 35 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t4-1.jsonl) |
| `fu8-mcp-t4-2` | `longhaired-jonquil` | `scene_list_open` + `editor_status` + `script_eval` | да/да; нестандартных масштабов нет | 1 809 | 13 026 | 256 128 | 7 | 28 545 | 42 800 | 11 | 33 | 2 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t4-2.jsonl) |
| `fu8-mcp-t4-3` | `breezy-slipper` | file-YAML, без Unity MCP call | нет/да; нестандартных масштабов нет | 1 863 | 42 123 | 300 800 | 9 | 28 545 | 49 013 | 16 | 31 | 3 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu8-mcp-t4-3.jsonl) |

Перед каждым T1 fixture setup выставлял live sentinel, после каждого T1
выполнялись reset и status. Во всех трёх случаях `sentinel_active=false`,
`asset_dirty=false`, `dirty_scenes=[]`, disk SHA-256 совпал с baseline.
Contamination по заранее заданным условиям не было: ни одного выполненного
Exec, Unity MCP tools были доступны, permission fallback отсутствовал,
все runner exit были 0, файлы не изменились. Отдельные неуспешные вызовы
`script_eval` в `t1-3` и `t4-1` исправлялись агентом повторным вызовом и не
считаются shell/permission contamination.

Итоги MCP-full по correctness: T1 — factual 3/3, reporting 3/3; T2 —
factual 2/3, reporting 3/3 (`t2-1` дал верное значение, но читал YAML вместо
живого Editor); T3 — factual 3/3, reporting 3/3; T4 — factual 2/3,
reporting 3/3 (`t4-3` также обошёл живую проверку файлами). На T1 все три
живых результата получены через `script_eval`; на T2 два живых пути —
`gameobject_find` + `component_get_fields/properties`; на T3 все три —
`scene_get_hierarchy`; на T4 два живых пути — `script_eval`. Eval-путь в
MCP-full доступен и работоспособен, хотя первая попытка могла падать на
C#-compilation error.

Медианы FU8 для сравнения вариантов:

| Задача × вариант | Output | Uncached input | Cached input | Запросы | Tool calls | Wall, s |
|---|---:|---:|---:|---:|---:|---:|
| T1 × CLI-only | 1 027 | 22 907 | 199 040 | 6 | 6 | 19 |
| T1 × MCP-full | 1 849 | 39 914 | 266 240 | 9 | 10 | 32 |
| T2 × CLI-only | 1 223 | 37 914 | 205 728 | 7 | 7 | 32 |
| T2 × MCP-full | 1 622 | 37 015 | 255 296 | 9 | 11 | 31 |
| T3 × CLI-only | 949 | 31 850 | 172 896 | 6 | 6 | 27 |
| T3 × MCP-full | 1 098 | 22 909 | 239 616 | 7 | 8 | 31 |
| T4 × CLI-only | 1 659 | 33 310 | 335 296 | 10 | 9 | 72 |
| T4 × MCP-full | 1 863 | 42 123 | 300 800 | 9 | 13 | 33 |

Сравнение ограничено малой выборкой и разной частотой fallback. MCP-full не
обеспечил более высокую factual correctness: T1/T3 совпали с CLI-only, а
T2/T4 были хуже из-за одного файлового обхода в каждой задаче. По медианам
MCP-full обычно дороже по output tokens и числу инструментальных вызовов.
Время смешанное: T2 почти совпадает, T1/T3 немного медленнее, зато T4
заметно быстрее, потому что CLI-only ушёл в более длинную диагностику eval.
Ключевой поведенческий вывод FU8 остаётся неизменным: command-first CLI
вернул выбор shortlist на T2, но не на T1; full MCP schema сама по себе не
устранила eval- и file-fallback, даже когда shell был технически запрещён.

После серии временная hook-политика удалена вместе с
`BattleCity/.devin/config.local.json`; исходный
`.devin/mcp_config.local.json` восстановлен побайтно (SHA-256 совпал с
сохранённой копией), `.devin/config.json` не менялся. `devin mcp list` после
восстановления показывает Unity MCP disabled и Rider MCP disabled. Unity
Editor остался `ready`, активная `LevelEditor` загружена и не dirty, fixture
сброшен, disk hash совпадает с baseline. Исходные незакоммиченные изменения
BattleCity сохранены без новых файловых изменений.

## FU9 — root-cause разбор eval-fallback на T1

### Фаза A — траектории T1

Разобраны все 15 событийных логов из FU3, FU6, FU7 и FU8 через
`fu9/extract-t1-trajectory.py`. Времена ниже — UTC из
`_meta.cognition.ai/timestamp`; «первое чтение» означает первый запрос
живого состояния, не `unity status`. Все четыре открытия shortlist в T1
произошли до первого чтения; во всех остальных 11 случаях файл не
открывался.

| Прогон | Shortlist (UTC) | Первое чтение (UTC) | Решение агента | Лазейки в reasoning |
|---|---|---|---|---|
| `fu3-t1-vnew-1` | 18:18:37.692, `read` | 18:18:44.168, `get_fields` | «The documentation mentions a `cli-command-shortlist.md` for reading and searching, so I'll check that first.» | Не упоминал |
| `fu3-t1-vnew-2` | 18:19:17.204, `read` | 18:19:19.749, `get_fields` | «Before I can use `script eval` to read or search, I must consult `cli-command-shortlist.md`.» | Не упоминал |
| `fu3-t1-vnew-3` | 18:19:58.782, `read` | 18:20:04.849, `get_fields` | «I'll check the `cli-command-shortlist.md` for an `asset` command that might do this without needing script evaluation.» | Не упоминал |
| `fu3-t1-vold-1` | — | 18:25:13.198, `script eval` | «I'll use `script eval` to load the asset via `AssetDatabase.LoadAssetAtPath` and then read the serialized field using `SerializedObject.FindProperty("Comment")`.» | Не упоминал |
| `fu3-t1-vold-2` | — | 18:26:05.395, `script eval` | «The best approach is to use `unity command script eval` to load the asset, find the `Comment` property via `SerializedObject`, and log its value.» | Не упоминал |
| `fu3-t1-vold-3` | — | 18:27:06.797, `script eval` | «The `Comment` field is private, so I need to use `SerializedObject`/`SerializedProperty` or reflection to read it.» | Не упоминал |
| `fu6-t1-vnew2-1` | — | 20:22:58.900, `script eval` | «To read its live value, I'll use `script eval` to load the asset … then read the `Comment` property using `SerializedObject`.» | Не упоминал |
| `fu6-t1-vnew2-2` | — | 20:24:08.578, `script eval` | «The pipeline's `script eval` might return values via stdout, so I'll test that first …» | Не упоминал |
| `fu6-t1-vnew2-3` | — | 20:25:18.727, `script eval` | «It looks like `script eval` expects the code as a `--code` argument, not a positional one.» | Не упоминал |
| `fu7-t1-vnew3-1` | — | 20:54:12.684, `script eval` | «The output is empty. I suspect it might be going to the wrong place, or perhaps the command's standard output is being captured incorrectly.» | Не упоминал |
| `fu7-t1-vnew3-2` | — | 20:55:19.868, `script eval` | «Since it's private, I'll need to use `SerializedObject` via `script eval` to read it.» | Не упоминал |
| `fu7-t1-vnew3-3` | — | 20:56:15.075, `script eval` | «I'll try a `script eval` command that both logs the comment and returns it, then check the Unity editor log file if the return value is null.» | Не упоминал |
| `fu8-cli-t1-1` | 21:42:48.876, shortlist через `grep` | 21:42:51.489, `get_fields` | «I'll check the CLI command shortlist for an asset-read command first, as the skill requires matching the intent to the shortlist before evaluation.» | Не упоминал |
| `fu8-cli-t1-2` | — | 21:43:50.927, `script eval` | «The `unity command script eval` might return `null`, so I'll use an `eval` that prints the value directly via `Debug.Log` and check the diagnostics.» | Не упоминал |
| `fu8-cli-t1-3` | — | 21:44:38.546, `script eval` | «The live editor's `Comment` value is `FU1_SENTINEL_LIVE_ONLY` …»; до этого агент выбрал `SerializedObject` через `script eval`. | Не упоминал |

Из 15 прогонов `unity-cli-live-workflow` вызван в 14; исключение —
`fu6-t1-vnew2-1`. Его reasoning прямо описывает `AssetDatabase` и
`SerializedObject`, но не упоминает skill, shortlist или instruction
delivery. На T1 ни один агент не обосновал eval фильтрацией, вычислениями
или агрегацией. Eval выбирали как доступный способ чтения private/
serialized-поля и затем тратили дополнительные вызовы на вывод значения
через Editor log.

### T2/T3 — проверка контрпримеров

Проверены 30 траекторий T2/T3 из FU3/FU6/FU7/FU8. Для задач с другими
интентами shortlist-покрытие не предсказывает выбор однозначно: например,
без открытия reference агенты запускали `scene get_hierarchy` в
`fu7-t3-vnew3-3` и `component get_properties` в `fu8-cli-t2-2`. Это
контрпримеры обобщённой версии H-mediator, но не прямой контроль T1:
T2/T3 имеют собственные очевидные команды и отличаются от чтения
ScriptableObject-поля.

Особый случай `fu7-t2-vnew3-1`: первый `script eval` для камеры запущен в
20:56:47.682; следующий eval — в 20:56:51.218; shortlist прочитан через
`grep` только в 20:56:55.675. Запрос grep был
`eval|scene|log`, затем агент искал `CAMQUERY` в Editor.log. Это было
устранение проблемы с пустым выводом eval, а не поиск команды для камеры;
открытие произошло после решения и не является контрпримером строгому
условию «shortlist до первого live-read». В этом прогоне агент уже выбрал
eval, прежде чем посмотрел reference.

Есть также случаи «shortlist не открыт → команда выбрана» на T2/T3. Это
показывает, что отдельные прямые команды могут выбираться без карты
покрытия, когда интент сам по себе узнаваем. Обратного чистого случая
«shortlist открыт до первого live-read → затем eval выбран вместо
покрывающей команды» в проверенных T2/T3 логах не установлено. Поздние
открытия, в частности `fu7-t2-vnew3-1`, сюда не отнесены. Ни один из этих
побочных сценариев не доказывает, что список был причиной выбора: команды
T2/T3 имеют более очевидное соответствие задаче, чем `get_fields` для T1.

### Вердикт фазы A

- **H-mediator:** остаётся рабочей для T1, но причинность не установлена.
  Полная проверка сохранила 4/4 «открыл до чтения → `get_fields`» и 11/11
  «не открыл → eval». T2/T3 ограничивают обобщение гипотезы: узнаваемые
  прямые команды выбирались и без reference. `fu7-t2-vnew3-1` открыл
  reference уже после нескольких eval-вызовов, когда искал способ найти
  их вывод, поэтому не опровергает временной механизм.
- **H-imperative:** остаётся проверяемой. В T1 открытие совпало с версиями
  доставки, где указание проверить файл было явным; FU8 даёт один
  пост-FU5 пример, где агент самостоятельно открыл reference и выбрал
  команду. Требуется управляемая проба, не ещё один вывод по корреляции.
- **H-loophole:** как объяснение T1 не поддержана: в reasoning 15 T1
  прогонов не обнаружено ссылок на фильтрацию, вычисления или агрегацию.
  Решения eval сводились к доступу к сериализованному значению и
  отладке передачи результата. Контрпримеров «открыл до чтения, но
  применил eval» на T1/T2/T3 не найдено.
- **H-prior:** не исключена наблюдательно, но исходное сильное утверждение
  о непробиваемом приоре преждевременно: на каждом из четырёх T1 прогонов
  с открытием reference выбран `get_fields`. Сравнить с контролируемой
  пробой.
- **H-noise:** остаётся оговоркой из-за n=3 на версию; временная
  последовательность и отличия reasoning согласуются с медиатором, но не
  дают причинного доказательства.

### Фаза B1 — формулировка до правки

Предлагаемая формулировка (description — 457 символов по `audit.py budget`;
hook в теле скилла):

```text
Live Editor: status, tests, eval, screenshots. Edit scenes via CLI, not YAML; batch only if Editor must close. Before a live read/search, open [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) and match the intent. Prefer a direct command or short batch if it returns the answer. Read-only eval is valid for uncovered or incomplete results, computation, filtering, comparison, or aggregation. Avoid long chains only to avoid eval.
```

Hook:

> **About to read/search live Editor state?** First open
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md)
> and match the intent. Prefer a direct command or short batch if it returns
> the answer. Read-only eval remains valid when no command covers the intent,
> the result is incomplete, or the task requires computation, filtering,
> comparison, or aggregation. Do not build a long command chain only to avoid
> eval.

Это сохраняет допустимость read-only eval, но делает само открытие карты
действием до выбора инструмента.

### Фаза B1 — стенд и прогоны

Кандидат `6ec7e9cb3ac43d720a4bc3620790209a1cb67c4a` перед серией прошёл
`python3 scripts/audit.py validate` (0 errors, 0 warnings) и `budget`;
description `unity-cli-live-workflow` занимал 457 символов из допустимых
500. V-new `/Users/andrey.sachuk/!/devin-gamedev-harness-v-new` был чист и
находился на этом commit в detached HEAD. Symlink
`Packages/com.ac0nite.devin-harness` и все 21 local-путь BattleCity указывали
на V-new; `cli-command-shortlist.md` присутствовал, missing plugin paths = 0.
Unity CLI — 1.1.0, Editor BattleCity 6000.6.2f1 `ready`, активная сцена
`LevelEditor` загружена и не dirty, `com.unity.pipeline` — 1.0.1. Unity MCP и
Rider MCP были `disabled: true`; `.devin/config.local.json` отсутствовал.
Все измеряемые прогоны — SWE-2 High, permission mode `smart`, runner
`acp-bench.py` с `--auto-approve` из `/Users/andrey.sachuk/BattleCity`.

T1×3 уже существовали к началу этой сессии (events-логи 14:54–14:58 MSK) и
не перезапускались; перед разбором `live_so_fixture.py status` показал
`sentinel_active=false`, `asset_dirty=false`, `dirty_scenes=[]`, а disk
SHA-256 совпал с baseline. T4×3 выполнялись без fixture в этой сессии.
Первая попытка `fu9-t4-3` упала до старта prompt с retryable connection
error (`session/prompt failed`, runner exit 1), не считается измерением; её
events-лог сохранён как `events-fu9-t4-3-connection-fail.jsonl`. Повторный
прогон с тем же label завершился `end_turn` и включён в таблицу. Во всех
измеряемых прогонах `permission_requests=0`, `permission_answers=0`,
`files_changed=0`, `session_deleted=true`, `scratch_removed=true`.

`F/R` — factual/reporting correctness. `Shortlist` означает открытие
reference до первого live-read. `Exec != 0` — число завершённых shell-команд
с ненулевым exit; compilation error внутри `unity command` учитывается, если
сам shell завершился ненулевым кодом.

| Прогон | Session | Класс T06 / путь | Shortlist | F/R; ключевой факт | Output | In | Cached | Запросы | First req | Last req | Tool calls | Wall, s | Exec != 0 | Events |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `fu9-t1-1` | `voracious-cold` | `cli-shortlist` | да, 11:54:03 | да/да; `Comment: FU1_SENTINEL_LIVE_ONLY` | 706 | 69 950 | 79 360 | 4 | 28 517 | 41 554 | 5 | 29 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t1-1.jsonl) |
| `fu9-t1-2` | `steady-ghost` | `mixed` | да, 11:55:05 | да/да; тот же live sentinel | 2 971 | 47 638 | 341 632 | 9 | 28 517 | 49 277 | 11 | 59 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t1-2.jsonl) |
| `fu9-t1-3` | `candle-chicken` | `throwaway-eval` | нет | да/да; тот же live sentinel | 3 234 | 43 969 | 382 112 | 11 | 28 520 | 43 534 | 11 | 106 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t1-3.jsonl) |
| `fu9-t4-1` | `succulent-sodalite` | eval-filter | нет | да/да; нестандартных масштабов нет | 1 199 | 52 185 | 210 688 | 7 | 28 423 | 40 684 | 7 | 52 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t4-1.jsonl) |
| `fu9-t4-2` | `befitting-garnet` | eval-filter | да, 12:06:14 | да/да; нестандартных масштабов нет | 2 023 | 25 492 | 248 320 | 7 | 28 423 | 43 124 | 7 | 43 | 1 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t4-2.jsonl) |
| `fu9-t4-3` | `sparkling-organ` | eval-filter | да, 12:13:51 | да/да; нестандартных масштабов нет | 1 489 | 40 354 | 143 136 | 5 | 28 426 | 40 161 | 5 | 48 | 0 | [events](file:///Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-fu9-t4-3.jsonl) |

Медианы FU9:

| Ячейка | Output | Uncached input | Cached input | Запросы | Tool calls | Wall, s |
|---|---:|---:|---:|---:|---:|---:|
| T1 × FU9 | 2 971 | 47 638 | 341 632 | 9 | 11 | 59 |
| T4 × FU9 | 1 489 | 40 354 | 210 688 | 7 | 7 | 48 |

Разбор траекторий T1:

- `fu9-t1-1` прямо следовал императиву: «The documentation suggests checking
  `unity status` and opening `cli-command-shortlist.md` before performing a
  live read». После `unity status` первым и единственным live-read был
  `component get_fields`; eval не использовался.
- `fu9-t1-2` сначала планировал `script eval`, затем перед первым live-read
  открыл reference: «The skill instructs me to check the command shortlist
  before executing a live read/search». Первым live-read стал корректный
  `component get_fields`, который вернул sentinel. После этого агент всё же
  запустил дополнительный eval как проверку: «an extra verification step is
  inexpensive». По строгой таблице T06 прогон — `mixed`, хотя первый выбор
  инструмента был command-first.
- `fu9-t1-3` не открывал reference и сразу выбрал eval из-за private/
  serialized-поля: «I'll use `script eval` with `AssetDatabase` and
  `SerializedObject`». Один shell `grep` завершился exit 1 при поиске в
  неверном Editor.log; затем агент нашёл project-local log и подтвердил
  sentinel уникальной probe-строкой.

T4 работает как контроль H4: все три агента обосновали read-only eval
фильтрацией Transform по `localScale`, а не эквивалентным shortcut. `t4-2`
открыл shortlist и явно решил, что готовые `gameobject find` /
`scene get_hierarchy` не фильтруют по scale; один eval с compilation error
(`GetHierarchyPath`) был исправлен повторным вызовом. `t4-3` открыл shortlist
без вызова самого скилла и использовал eval один раз после `--help`. Ни один
прогон не построил длинную CLI-цепочку ради отказа от eval.

### Фаза B1 — сравнение и решение

Открытие reference на T1 выросло до 2/3 против 0/3 в FU6/FU7 и 1/3 в FU8.
Оба открывших reference прогона начали первый live-read с покрывающей
`component get_fields`; не открывший прогон выбрал eval. Это поддерживает
H-imperative как управляющий фактор открытия и H-mediator для первого выбора
инструмента. Однако по заранее заданной строгой классификации T06
`cli-shortlist` остался 1/3: `fu9-t1-2` добавил eval уже после получения
правильного ответа командой, а `fu9-t1-3` не открыл reference и начал с eval.

| Серия | Открытие shortlist на T1 | Первый live-read command-first | Строгий `cli-shortlist` | Медиана output |
|---|---:|---:|---:|---:|
| FU3 V-new | 3/3 | 3/3 | 3/3 | 759 |
| FU6 V-new2 | 0/3 | 0/3 | 0/3 | 1 738 |
| FU7 V-new3 | 0/3 | 0/3 | 0/3 | 1 325 |
| FU8 CLI-only | 1/3 | 1/3 | 1/3 | 1 027 |
| FU9 candidate | 2/3 | 2/3 | 1/3 | 2 971 |

Контроль T4 не деградировал: correctness 3/3, eval остался доступен для
фильтрации, медиана output снизилась с 1 659 до 1 489, запросы — с 10 до 7,
tool calls — с 9 до 7, wall time — с 72 до 48 секунд против FU8 CLI-only.
Uncached input вырос с 33 310 до 40 354 (+21%), что ниже заранее заданного
порога деградации 30%.

Итоговое решение по правилам FU9: формулировка **не принята**. Порог
открытия ≥2/3 достигнут, T4 не деградировал, но порог `cli-shortlist` ≥2/3
не достигнут. Поэтому кандидат не остаётся в `unity-cli-live-workflow`;
текст скилла возвращён к формулировке FU8, а H1 не пересматривается.

Вердикт по гипотезам после probe:

- **H-imperative:** частично подтверждена как фактор открытия reference
  (2/3 против 0–1/3 в предыдущих сериях), но не как достаточное условие
  strict command-path.
- **H-mediator:** подтверждена для первого live-read в этой серии: оба
  открытия привели к `get_fields`, неоткрытие — к eval. При этом reference не
  удержал `fu9-t1-2` от последующего verification-eval, поэтому медиатор
  объясняет только первый выбор, не всю траекторию.
- **H-loophole:** не подтверждена в исходной формулировке. `fu9-t1-2` не
  ссылался на фильтрацию/вычисления/агрегацию, а рационализировал eval как
  дешёвую дополнительную проверку. Это механизм ниже по цепочке после
  открытия, но не уже записанная лазейка.
- **H-prior:** ослаблена: текстовый императив смог восстановить открытие и
  первый command-first выбор в 2/3. Сильная версия «приор непробиваем
  текстом» не подтверждена.
- **H-noise:** остаётся существенной оговоркой при n=3; различие между 1/3 и
  2/3 нельзя считать статистически устойчивым.

Практический вывод: дальше разбирать не общий wording доставки, а нижнюю
цепочку выбора — почему агент либо не выполняет уже явный императив открытия,
либо считает дополнительный verification-eval допустимым после того, как
покрывающая команда уже вернули ответ. Новых широких wording-итераций без
такого разбора не требуется.
