# Rider MCP + JetBrains rider-skills — разведка и верификация

Дата верификации: 2026-11-18. Статус: **подтверждено на живом сервере**.

## Источник

- Репозиторий: https://github.com/JetBrains/rider-skills (Apache-2.0).
- 7 скиллов, все работают через MCP-сервер запущенного Rider:
  `execute_tool` (роутер) + прямые инструменты.
- Формат — стандартный Agent Skills: `skills/<name>/SKILL.md` +
  `reference/` + `metadata.json` (version + sha256). Обвязки под
  Claude Code и Codex, портативны и под наш формат плагинов.

| Скилл | Назначение | Применим к Unity C# |
|---|---|---|
| `refactoring-code` | rename, safe-delete, extract interface/base/method, move namespace, change signature, reorganize namespaces | да |
| `navigating-code` | find_usages, find_implementations, семантический поиск по индексу IDE | да |
| `debugging-code` | брейкпоинты, стек, значения кадров, evaluate expression | да |
| `finding-tests` | поиск существующих тестов через coverage Rider (`findTests`) | да |
| `ue-code-authoring`, `ue-live-debugging`, `ue-test-authoring` | Unreal Engine C++ | нет |

## Наш текущий слой (до интеграции)

- `plugins/process-verify/hooks/csharp-format.sh` — PostToolUse
  edit/write `*.cs` → CSharpier (headless, без solution).
- `plugins/unity-baseline/templates/.editorconfig` + раздел «Стиль C#»
  в `unity-baseline/AGENTS.md`: эталон — «код после Rider Code Cleanup
  (Default + Built-in: Full Cleanup)», отступы 4, Allman, margin 120.
- Известная дельта: в шаблоне нет `max_line_length` → CSharpier режет
  строки по своему дефолту 100 против нашего margin 120.
- CSharpier применяет только layout; `csharp_*`/naming-правила
  `.editorconfig` им не исполняются — существуют как warnings для
  Rider/`dotnet format`.

## Верификация на машине (Rider 2026.3.0.1, RD-263.7307.325)

- Приложение: `/Users/andrey.sachuk/Applications/Rider.app`,
  solution: `/Users/andrey.sachuk/BattleCity/BattleCity.sln`.
- MCP включён через Settings → AI → MCP Server, порт 64482
  (фиксированный в настройках). Endpoint:
  `http://127.0.0.1:64482/stream` (+ `/sse`).
- `tools/list` вернул **97 инструментов**. Контракт rider-skills
  подтверждён полностью:

| Область | Инструменты | Статус |
|---|---|---|
| Роутер | `execute_tool` (схема `command` + `rootFolder`) | есть |
| Рефакторинг | `rename_refactoring`, `safe_delete`, `extract_interface`, `extract_base_class`, `extract_method`, `move_type_to_namespace`, `reorganize_namespaces`, `change_api_signature` | все 8 |
| Навигация | `find_usages`, `find_implementations`, `search_symbol`, `search_text`, `search_regex`, `search_file`, `get_symbol_info` | есть |
| Отладчик | `xdebug_*`: breakpoints (включая muted, data), stack/frame values, evaluate, threads, async tasks, run-to-line, set variable, attach, mixed mode, memory dump | есть |
| Диагностика | `get_file_problems`, `lint_files`, `get_project_problems` | есть |
| Сборка | `build_solution_start`, `build_solution_state` | есть |
| Тесты | `findTests`, `test_run_start`, `test_run_state` | есть |
| Пост-правка | `post_edit_quality_check`, `reformat_file` | есть |
| Прочее | `read_file`, `apply_patch`, `create_new_file`, `open_file_in_editor`, `list_directory_tree`, VCS (`git_status`, changelists), `execute_run_configuration` | есть |

- Живые вызовы:
  `get_solution_projects` → 70+ проектов BattleCity (asmdef + пакеты);
  `get_file_problems` на реальном `.cs` → чистый ответ.
- Обязательный `rootFolder` в вызовах — поведение ровно как описано
  в rider-skills («Unable to determine the target project…»).

### Расхождения с их доками

- `analyze_calls` (иерархия вызовов) отсутствует в 2026.3.0.1 — ни
  прямой, ни через роутер. При портировании `navigating-code`
  упоминание убрать.
- `execute_terminal_command` не экспонируется по умолчанию
  (не в списке) — плюс к безопасности, но учесть при портировании.

### Бонусы сверх rider-skills

- `unity_profiler_overview`, `unity_profiler_frame`,
  `unity_profiler_analyze` — профайлер Unity через MCP (из плагина
  rider-unity). Кандидат в отдельный скилл.
- `dotTrace*` — таймлайн/снапшоты производительности.
- `find_default_value_overrides`, `get_asset_properties`,
  `get_class_hierarchy`, `search_assets`, `search_tags`,
  `take_screenshot`, `viewport_camera`, `spawn_actor` — UE-ориентированы,
  в списке висят, вреда нет.

## Headless-разведка

- `ide-headless-mcp` в их доках — имя MCP-ключа во внутренних
  eval-контейнерах JetBrains, не продукт.
- Публичный механизм: IDE-бэкенд +
  `JAVA_TOOL_OPTIONS="-Didea.mcp.server.force.enable=true -Didea.mcp.server.force.port=64342"`
  (статья поддержки JetBrains).
- devrig + MCP Steroid (github.com/JetBrains/mcp-steroid):
  `devrig backend download rider` есть в каталоге; verified
  frontendless-путь задокументирован только для IDEA Ultimate 2026.2.
  Контракт Steroid другой (`steroid_execute_code` — Kotlin в JVM IDE),
  наши скиллы под него переписывать.
- Plain headless (`java.awt.headless`) не поддержан — дедлоки.

## Ограничения

- Rider запущен + solution открыт и проиндексирован + MCP включён.
  Headless/CI — не верифицировано, ветки в скиллах держать опциональными.
- Версия: полный набор с 2026.2+ (на 2026.1.1 проверено — усечённый
  набор без роутера и `xdebug_*`).
- Rider платный.
- `[SerializeField]`-rename ломает сериализованные данные сцен/ассетов
  (Unity хранит значения по имени поля) — правило «без
  FormerlySerializedAs» из unity-baseline не отменяется.
- Рефакторинг на большом солюшене 1–3 мин, возможны таймауты;
  `reformat_file` перезаписывает файл — перед следующей правкой
  файл перечитать.
- `finding-tests` требует прогона тестов под coverage в Rider.
- Несколько запущенных Rider = несколько MCP-портов — неоднозначность
  маршрутизации.

## Оценка токенов (рассуждение, не замер)

Расход: схемы ~20 прямых инструментов ≈ 3–8k в контексте; router-only
режим сжимает до одной схемы `execute_tool`. Скиллы грузятся по
триггеру (~1–3k) + reference по требованию.

Экономия: `find_usages` ~0.2–1k против grep+чтение 3–8 файлов ~3–15k;
рефакторинг ~1–2k против правок десятка файлов ~10–30k + проверочная
компиляция; главное — устранённые провальные циклы (пропущенный
call-сайт = компиляция + разбор + повторная правка).

Ожидание: на правках существующего C# — чистая экономия
(порядок −10…−40% на сессию) + wall-clock без domain reload;
на тривиальных задачах — небольшой перерасход. Нужен замер на
паре одинаковых задач с/без.

## План интеграции

1. Плагин `ide-rider` с составом скиллов по таблице ниже; при порте
   выкинуть `analyze_calls`, UE-инструменты, Claude-специфику
   (ToolSearch), description — русский по конвенции репо.
2. MCP-проводка: `http://127.0.0.1:64482/stream` — проектный или
   пользовательский конфиг; preflight-вилка «есть `execute_tool`
   в tools/list» для активации веток.
3. `unity-debugging`: при живом Rider MCP — ветка на
   `rider-debugging`; лог-фреймворк остаётся fallback.
4. `unity-test-runner`: ветка «Rider жив» — discovery через
   `rider-finding-tests`, запуск через `test_run_start/state`.
5. `csharp-format.sh`: ветка «Rider MCP жив → `reformat_file` +
   `lint_files`, иначе CSharpier».
6. Шаблон `.editorconfig`: `max_line_length = 120` (выравнивание
   CSharpier с margin из AGENTS.md).
7. Синхронизация с апстримом — `/rider-check` + `/rider-update`
   (см. ниже) + `SOURCE.md` в плагине.

## Состав скиллов (вариант B + rider-connect, 8 скиллов)

Пользовательские — в плагине `ide-rider`, мейнтейнерские —
в `.devin/skills/` (в дистрибуцию не идут).

| # | Скилл | Происхождение | Назначение | Без Rider |
|---|---|---|---|---|
| 1 | `rider-refactoring` | порт `refactoring-code` | rename, safe-delete, extract interface/base/method, move namespace, change signature, reorganize namespaces — все ссылки одним вызовом | fallback на текстовые правки с пометкой пропущенного IDE-шага |
| 2 | `rider-navigating` | порт `navigating-code` | `find_usages`, `find_implementations`, `search_symbol`, `get_symbol_info` — по индексу IDE, не grep | grep |
| 3 | `rider-debugging` | порт `debugging-code` | `xdebug_*`: attach к Unity Editor, брейкпоинты/трейспоинты, стек, значения, evaluate, async-таски | `unity-debugging` с GameDebug-логами |
| 4 | `rider-finding-tests` | порт `finding-tests` | `findTests` — поиск существующих тестов класса/метода по coverage IDE | ручной поиск по `Tests/` |
| 5 | `unity-profiler` | свой (в rider-skills нет) | `unity_profiler_overview/frame/analyze` — живой профайлинг через IDE; пара к knowledge-скиллу `unity-performance` | нет данных |
| 5a | `rider-connect` | свой | синхронизация порта MCP: probe кандидатов (`mcpServer.xml` + дефолт 64482), запись в `mcp_config.local.json`, диагностика «не запущен / MCP выключен» | — |
| 6 | `rider-check` | мейнтейнер | дрейф upstream rider-skills + дрейф toolset локального Rider → отчёт | — |
| 7 | `rider-update` | мейнтейнер | точечный репорт по отчёту `rider-check`: дифф SKILL.md → адаптация, пересъёмка `toolset.json`, бамп SHA/версии | — |

`rider-finding-tests` отдельно, а не влит в `unity-test-runner`:
маппинг 1:1 upstream↔порт нужен `/rider-check` для чистого диффа;
триггеры не пересекаются («найди тесты» vs «напиши/прогони»).

Не скиллы: `post_edit_quality_check` + `lint_files` + `reformat_file` —
ветка в `csharp-format.sh`; `build_solution_*` + `get_project_problems`
— compile-гейт в verify/test-runner; `open_file_in_editor` — строка в
правилах плагина; VCS/changelist — закрыто `commit`; dotTrace,
UE-asset-, cmake-, `spec_*`/`air_*`-инструменты — не берём.

## Синхронизация с апстримом: `/rider-check` + `/rider-update`

Принято решение держать пару мейнтейнер-скиллов в `.devin/skills/`
по образцу `mirror-check`/`mirror-update`. Отличие от mirror-пары:
`/rider-update` не регенерирует целиком — портирование адаптированное
(русские description, убранные UE-части и `analyze_calls`, наш
frontmatter), поэтому обновляет точечно по отчёту `/rider-check`.

### `/rider-check` — проверка дрейфа

Источники дрейфа два, проверяет оба:

1. **Апстрим JetBrains/rider-skills.** В `plugins/ide-rider/SOURCE.md`
   фиксируются: URL репо, SHA коммита портирования, дата.
   Проверка: `git ls-remote` → сравнение HEAD; выкачка upstream
   `skills/*/metadata.json` → сравнение `version`/`sha256` с нашими
   записями → список изменившихся скиллов.
2. **Локальный Rider.** Снапшот контракта лежит в
   `plugins/ide-rider/references/toolset.json`: список из 97
   инструментов + `serverInfo.version` (initialize отдаёт
   `2026.3.0.1`). Проверка: версия `Rider.app` из `Info.plist`; при
   живом MCP — `tools/list` → diff против снапшота (новые/пропавшие/
   переименованные инструменты).

Выход — отчёт: какие скиллы изменились в апстриме, какие инструменты
приехали/ушли в новом Rider, что требует репорта.

### `/rider-update` — применение по отчёту

Вход — вывод `/rider-check`. Действия:

- По изменённым upstream-скиллам: дифф `SKILL.md`/`reference/` →
  ручной репорт в нашу адаптацию (description на русском,
  `mcp__rider__*` вместо `execute_tool`, минус UE/analyze_calls).
- По изменённому toolset: переснять `tools/list` → обновить
  `references/toolset.json` и `serverInfo.version` в `SOURCE.md`;
  инструменты, ушедшие из сервера, вычеркнуть из скиллов.
- Бамп SHA в `SOURCE.md`, версия плагина в `.devin-plugin/plugin.json`.

### Периодичность

- rider-skills: при заметных апдейтах харнесса или раз в 1–2 месяца
  (репо молодой, темп ~33 коммита).
- toolset: после каждого обновления Rider — `tools/list` + diff,
  одна команда.

### Отключаемость (зафиксированное решение)

Три уровня: чекбокс каталога в DevinConfigWindow; `disabled`/`devin
mcp disable rider` на уровне MCP (плюс `disabledTools` для точечного
сокрытия); runtime-вилка «`execute_tool` есть?» в каждом скилле —
graceful degradation к grep/Edit по дизайну rider-skills.

`disabledTools` управляется каталогом: Apply перезаписывает поле в
`mcp_config.local.json` значением из `catalog.json`, локальные правки
массива не переживают Apply. Точечную настройку делать в каталоге
(ключа `disabledTools` в записи нет — Apply снимает поле из локального
конфига) или отключать сервер целиком.

### Открытые пункты интеграции — статус на 2026-11-18

- ~~`catalog.json` `mcpServers` умеет только `command`+`args`~~ —
  решено полем `url`+`transport` (коммит aeb2a8c). stdio-ветка
  проверена и отклонена: `intellij.mcpserver.stdio.jar` — плагин-модуль
  без манифеста и зависимостей (`java -jar` → «Invalid or corrupt
  jarfile»), субкоманды `rider mcp` нет (Toolbox-скрипт — просто
  `open -na`). Запись в каталоге: `url: http://127.0.0.1:64482/stream`,
  `transport: http`; генератор `WriteUrlMcpServer` существующий url
  в `mcp_config.local.json` не затирает — порт машинно-локальный,
  правится руками или сбросом записи.
- ~~Порт в URL~~ — автоматизировано (коммит f6ca58c): Apply пробует
  записанный url → `mcpServerPort` из `mcpServer.xml` → дефолт 64482,
  пишет первый живой endpoint; тот же путь у скилла `rider-connect`.
  Проверено: запись подхватывается `devin mcp list` (enabled,
  transport http), живой `tools/list` — 97 инструментов.
- ~~Permissions: `mcp__rider__*` в allow-секцию каталога~~ — запись
  `rider-mcp` в `permissions` (allow + denyWhenOff) сделана.
- ~~Коллизии триггеров~~ — ветки «если Rider MCP жив» добавлены:
  `unity-debugging` → `rider-debugging` (`xdebug_*`), `unity-test-runner`
  → `findTests`/`test_run_*`, `csharp-format.sh` → `reformat_file` +
  `lint_files` с фолбэком на CSharpier (проверено живьём на
  BattleCity: reformat применился, lint вернул severity-сводку),
  `general-guideline` рекомендует rider-скиллы вместо grep.
- ~~Формат `allowed-tools` под `mcp__rider__*`~~ — работает,
  аудит валидирует паттерн `mcp__<server>__<tool|*>`.
- ~~`disabledTools` для точечного сокрытия~~ — реализовано (T07):
  поле `mcpServers[].disabledTools` в `catalog.json`, проброс через
  `WriteUrlMcpServer`/`WriteUnityMcpServer` в `mcp_config.local.json`,
  проверка в `audit.py validate`. Для rider записано 10 имён:
  `execute_tool`, `create_new_file`, `apply_patch` и VCS-контур
  (`get_repositories`, `git_status`, `create_changelist`,
  `delete_changelist`, `get_changelists`, `move_changes_to_changelist`,
  `set_active_changelist`). Критерий — безопасность: снижена поверхность
  обхода Write/Exec-permissions через MCP — скрыты роутер,
  универсальная запись файлов и VCS-контур целиком. Целевые
  IDE-операции записи/запуска остаются видимыми.
  UE/CMake/dotTrace/xdebug/spec/air и дубли встроенных
  инструментов тоже остаются видимыми. Вызов скрытого отклоняется
  (`Tool '…' is disabled on server 'rider'`). Это не мера экономии
  токенов: first-request input в T07 не изменился, а состав списка
  на замер не влияет. Поле управляется каталогом: Apply перезаписывает
  `disabledTools` в `.devin/mcp_config.local.json` значением из
  `catalog.json` — локальные правки списка не сохраняются (в отличие
  от `url`, который Apply не трогает).
- Синхронизация: `/rider-check` + `/rider-update` в `.devin/skills/`
  реализованы по спецификации выше.
- End-to-end на BattleCity (Rider 2026.3.0.1, живой): `find_usages`
  → структурированные usages по MovementMath; `get_file_problems`
  → `{"errors":[]}`; `rename_refactoring` с `preview:true` →
  `{affects:{files:2, callSites:35}}`, applied=false — файлы не
  тронуты.

## Факты для воспроизведения

- Сессия MCP: POST `initialize` → заголовок `mcp-session-id`,
  затем `notifications/initialized`, далее `tools/list`, `tools/call`.
- Порт вычисляется, а не хранится: `DEFAULT_MCP_PORT=64342` +
  смещение продукта (Rider=140) → **64482 — дефолт Rider**, не
  ручная установка (верифицировано дизассемблированием
  `McpServerSettingsKt`: `getPortOffset()` по `PlatformUtils.getPlatformPrefix`).
  Ручной порт пишется в `Rider*/options/mcpServer.xml` опцией
  `mcpServerPort`; `enableMcpServer` там же. Приватный порт —
  `DEFAULT_MCP_PRIVATE_PORT` = 64442 + offset.
- Горячей перезагрузки MCP в Devin нет (`devin mcp` не имеет
  reload/reconnect): запись подхватывается со следующей сессии.
- `find_usages` без `symbolName` (или `line`+`column`) → isError
  «Specify symbolName, or line and column».
- `rename_refactoring` с `preview:true` отдаёт `affects.files`/
  `callSites`/`conflicts`/`resolvedSymbol`, `applied:false` — файлы
  не трогает (проверено: 35 call-сайтов по 2 файлам, diff пуст).
- `lint_files` возвращает JSON `items[].problems[]` с полями
  severity/description/lineText/line/column — текстом в content.
- `reformat_file` применяет схему IDE к файлу целиком (может
  нормализовать EOL/финальный перевод строки), принимает `files[]`
  относительно корня солюшена; файл вне солюшена → isError.
- Без `rootFolder` вызов возвращает isError + список открытых
  проектов — контракт повторяет rider-skills.
- Версия-потолок для старого набора: 2026.1.1 (нет роутера/xdebug);
  полный набор подтверждён с 2026.3.0.1; нижняя граница по докам —
  2026.2 (router mode), 2026.1.3 (xdebug для IntelliJ).
- `readOnlyHint` (проверено на живом 2026.3.0.1, совпадает со
  снапшотом) есть только у чтения/навигации: `search_*`,
  `find_usages`, `find_implementations`, `get_symbol_info`,
  `read_file`, `list_directory_tree`. Без аннотации: `execute_tool`,
  `findTests`, `test_run_*`, `build_*`, `get_*_problems`, `lint_files`,
  `xdebug_*`, рефакторинги, `unity_profiler_*` → в Ask/read-only
  режиме Devin заблокированы; навигация работает и там.
