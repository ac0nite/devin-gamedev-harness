# План: плагин `tools-codenav` (headless-навигация по коду через CLI индекса)

ТЗ: [SPEC.md](SPEC.md). Ветка: `feature/tools-codenav` (пересоздана от
main 2026-12-03 вместо удалённой `feature/tools-gortex`). Merge в `main` —
только по решению пользователя после T04.

Версия 3 пересмотра (2026-12-03): добавлен третий кандидат
graphify-csharp; единая точка входа — read-only wrapper `codenav_cli.py`;
правки независимого ревью (`pluginPath` в catalog, correctness-метрика,
cold-start метрики, явный `--project`, edge-cases hook, детали
установки). Открытый вопрос индексации документации и ресурсов —
приложение внизу, в merge-scope ветки не входит.

Версия 4 (2026-12-03): внешний поиск добавил кандидатов RoslynNavigator
и code-index (T02/T03 обобщены под пять бэкендов); scip-dotnet,
lsif-dotnet, Roslynk, RoslynMcp, Zoekt, ctags/ast-grep — отвергнуты,
см. SPEC «Отвергнуты».

Scope ветки — смешанный, принято пользователем 2026-12-03: ветка несёт
и плагин `process-contracts` (перенесён из удалённой ветки
`feature/tools-gortex`), и работу по tools-codenav. T04 ревьюит оба
плагина; перед merge `process-contracts` должен быть доведён до
проверенного состояния. T01–T03 это не блокирует.

## Workflow

Одна задача = одна новая сессия Devin. Задачи по порядку.

Старт сессии — промпт:

```text
Работаем по .devin/plans/tools-codenav/PLAN.md, задача Txx.
Прочитай SPEC.md, PLAN.md и .devin/workflow-log.md.
Проверь, что ветка feature/tools-codenav и дерево чистое.
Выполни задачу по /process-story:story-loop, закрой по её Done-гейту,
обнови статус задачи в PLAN.md, закоммить и остановись.
```

Цикл задачи:

1. Readiness: проверить «Зависит от»; не выполнено — `BLOCKED`, стоп.
2. Реализация маленькими шагами; после каждого — узкая проверка.
3. Done-гейт:
   - `python3 scripts/audit.py validate` — 0 errors;
   - новые файлы в `plugins/` — с `.meta`, GUID уникальны; файлы в
     `.devin/` — без `.meta`;
   - задача правит AGENTS.md, `rules/`, `skills/` или `agents/` —
     `python3 scripts/audit.py claims > Logs/claims-<Txx>.txt`, сверка
     с base: правила не потеряны и не продублированы;
   - запись в `.devin/workflow-log.md`: дата, задача, команды, итог;
   - статус задачи → `DONE` (или `PENDING: <что не проверено>`).
4. Коммит: версию `package.json` в рабочей ветке не изменять; бамп —
   один раз при мерже в `main`. Сообщение на русском без трейлеров;
   subject до ~72 символов, детали в body; одна задача — один коммит.
5. Прерывание — `/process-story:checkpoint`; продолжение —
   `/process-story:restore`.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | Фикс `validate.mjs`: формат `mcp__*` | — | TODO |
| T02 | Плагин `tools-codenav` | T01 | TODO |
| T03 | Гейты бэкендов + A/B-матрица на живом Unity-проекте | T02 | TODO |
| T04 | Независимое ревью, решение о merge | T03 | TODO |

## Задачи

### T01. Фикс `validate.mjs`: формат `mcp__*`

Без изменений: фикс нужен независимо от бэкенда — `catalog.json` уже
содержит `mcp__rider__*`, CI-валидатор падает на main.

- Портировать `MCP_RULE_RE` (`^mcp__[\w*]+$`) из `audit.py` в
  `validate.mjs`: правило валидно, если матчит `ruleRe` ИЛИ
  `MCP_RULE_RE`.
- Заодно выровнять набор проверяемых ключей `checkRules` с `audit.py`:
  сейчас `validate.mjs` смотрит только `allow/ask/deny`, а правила в
  `denyWhenOff` в CI не валидируются вообще.
- AC: прогон на текущем `catalog.json` — без ошибок permissions,
  включая правила в `denyWhenOff`. До push — локальный микротест на
  python: извлечь все permission rules (allow/ask/deny/denyWhenOff),
  проверить против эквивалента JS-регэкспа, сверить с `audit.py`.

### T02. Плагин `tools-codenav`

- `plugins/tools-codenav/.devin-plugin/plugin.json`: name
  `tools-codenav`, version `0.1.0`, description (RU), keywords
  `["code-navigation", "code-graph", "cli", "unity"]`. Без
  `mcpServers` — MCP не регистрируется ни в каком виде.
- `plugins/tools-codenav/scripts/codenav_cli.py` — **ядро интеграции**,
  read-only wrapper (python3 stdlib, образец компактности —
  `ide-rider/scripts/rider_nav.py`):
  - единый интерфейс `<операция> [--backend X] --project <abs-path>
    [аргументы]`; операции: ориентация/обзор, поиск символа,
    usages/callers, цепочки вызовов, blast radius (transitive callers
    до depth N; бэкенд без поддержки — понятная ошибка), сигнатура/
    источник;
  - whitelist операций конструктивно: любая destructive-подкоманда
    бэкенда (`change`, `delete_project`, `manage_adr`, `write`, `edit`
    и подобные) отклоняется до exec с понятной ошибкой;
  - трансляция операции в CLI каждого из пяти бэкендов с флагами
    ограничения вывода; вывод ограничен лимитом строк/байт —
    truncation по полям ответа (обрезка массивов результатов),
    freshness/trust-метаданные сохраняются всегда;
  - `--project` обязателен; inference по cwd запрещён;
  - `--backend` опционален: без него — авто-детект установленных
    бэкендов; при нескольких живых — детерминированный приоритет
    Roslyn/MSBuild (graphify-csharp → roslyn-nav → code-index), затем
    tree-sitter (code-cortex → gortex); override только явным флагом;
    детект задокументировать.
  - AC-wrapper: пробный destructive-вызов (`change`/`delete_project`)
    отклонён без запуска бэкенда.
- `plugins/tools-codenav/AGENTS.md` (always-on, RU, компактно):
  - иерархия: `rider_nav.py` при живом Rider и включённом `ide-rider`
    → `codenav_cli.py` при живом индексе → grep;
  - прямые вызовы бинарей бэкендов запрещены, только wrapper;
  - `mcp__rider__*` не baseline навигации;
  - слепые зоны Unity и «0 usages ≠ мёртвый код» (по SPEC);
  - DI: регистрации `builder.Register<T>()` в `LifetimeScope`;
  - freshness-дисциплина; индекс не заменяет сборку.
- `skills/codenav-navigating/SKILL.md` — «вопрос → вызов wrapper'а»,
  по образцу компактности `rider-navigating`: таблица операций,
  count-формы для «сколько», точечное чтение по строкам после
  координат, freshness-проверка перед деструктивными выводами.
  Frontmatter по конвенции репо; `allowed-tools` — `exec`, без `mcp__*`.
- `skills/codenav-setup/SKILL.md` — установка per-backend без
  user-level side effects:
  - общее: пин версии фиксируется в SKILL.md вместе с SHA256/
    провенансом; никаких `install.sh`/`init`/`install` команд бэкендов;
  - gortex `v0.64.12`: установка бинаря → `.gortex.yaml` из
    references-шаблона (только `exclude`, включая `**/*.meta`;
    существующий конфиг не перезаписывать, конфликт ключей — стоп и
    доклад) → верификация механизма отключения LSP-enrichment по
    документации тега, результат записать в SKILL.md → daemon →
    `gortex track .` → проверка `status`/`doctor`;
  - code-cortex: пин по GitHub releases → бинарь в `~/.local/bin`
    (`chmod +x`, проверка `code-cortex-mcp doctor`; cosign/attestation
    если есть, иначе SHA256 в SKILL.md) → авто-update не включать →
    обязательное исследование механизма исключений и поведения на
    `Library/`, результат в SKILL.md или раздел «нерешённое»;
  - graphify-csharp: установка .NET 10 SDK задокументирована (brew
    `dotnet-sdk` или официальный install-скрипт — выбрать и записать)
    → `dotnet tool install --global Graphify.CSharp --framework
    net10.0` пиненой версии → smoke `graphify-csharp` на тестовом
    `.sln` → зафиксировать требование Unity-сгенерированных проектов
    (и что делать, если `.sln` не сгенерирован);
  - roslyn-nav: установка не из NuGet — clone по пиненому commit SHA
    → `dotnet pack` → `dotnet tool install --global --add-source`;
    в SKILL.md зафиксировать commit SHA, версию .NET SDK и SHA256
    собранного `.nupkg`/бинаря (исходники ≠ воспроизводимый бинарь);
    smoke `find-usages` на тестовом `.sln`; проверить, требует ли
    `.sln`/`.csproj` и как обходится его отсутствие;
  - code-index: пин по GitHub releases/commit → установка как
    dotnet tool (`dotnet run` не использовать — пересборка на каждый
    вызов ломает метрики и permission) → smoke build+query на
    тестовом `.sln` → зафиксировать требования к Unity-проектам;
  - диагностика «индекс не жив»: бинарь отсутствует, daemon не
    поднялся, проект не проиндексирован, плагин не подключён.
- `skills/codenav-setup/references/gortex.yaml.unity` — шаблон exclude
  по SPEC.
- `hooks.json` + `hooks/grep-reminder.sh` — `PreToolUse`, matcher
  `^(grep|exec)$` (иначе shell-поиск через `exec` обходит напоминание):
  - для инструмента `grep` — паттерн из tool input; для `exec` —
    только если команда содержит `grep`/`rg`/`ag`; схема payload хука
    (имя инструмента, аргументы `pattern`/`command`, session_id, cwd)
    проверяется в T02 до реализации — если аргументы недоступны,
    fallback: один warning на сессию при живом индексе;
  - warning только при «идентификаторе» — точный C#-идентификатор
    (форма regex фиксируется в T02; glob, путь, regex-альтернатива,
    не-идентификатор → тихо) и доказанно живом индексе любого
    бэкенда;
  - критерий «живого индекса» и конкретная read-only probe-команда
    per-backend фиксируются в T02: gortex — daemon status;
    code-cortex — статус проекта; graphify-csharp — активная
    `watch`-сессия или свежий timestamp экспорта (демона нет);
    roslyn-nav/code-index резидентного индекса не имеют — вероятно
    `hook: deferred` для них. Probe обязан быть без side effects и
    укладываться в timeout;
  - источник `session_id` и project hash — поля входного JSON хука;
    точные имена зафиксировать в T02 по фактической схеме payload;
    имена cache-файлов санитизируются (разделители пути, длина).
  - probe машинно-читаемый, без side effects; жёсткий контракт
    edge-cases: non-zero exit, невалидный JSON, отсутствие бинаря,
    зависание — всё трактуется как «не жив» → тихо; timeout 2 секунды;
  - кеш 30 секунд в `${TMPDIR:-/tmp}` (mode 0600) по session_id +
    project hash; rate-limit отдельным файлом; не чаще одного warning
    на сессию и проект; cache-hit без внешних процессов. Нет probe ни у
    одного бэкенда — `hook: deferred` с причиной, DONE не блокирует.
- `catalog.json`: запись в `plugins` — `{id: "tools-codenav", label,
  description (RU), pluginPath: "plugins/tools-codenav"}` — поле
  `pluginPath` обязательно, без него профили не загружают плагин;
  permission `{id: "codenav-cli", label, description (RU),
  allow/denyWhenOff: ["Exec(gortex)", "Exec(code-cortex-mcp)",
  "Exec(graphify-csharp)", "Exec(roslyn-nav)", "Exec(code-index)",
  "Exec(dotnet tool)", "Exec(dotnet pack)", "Exec(dotnet run)",
  "Exec(dotnet build)"]}` — `label` обязателен,
  без него `audit.py validate` падает. `Exec(dotnet tool)` префиксом
  покрывает и `update`/`uninstall`, `Exec(gortex)` — destructive-
  подкоманды: до проверки гранулярности аргументов в T02 это
  сдерживает только дисциплина AGENTS.md/SKILL.md; если гранулярность
  поддерживается — сузить записи. В `profiles.default` не добавлять.
- `README.md`/`README.ru.md`: всегда строка в таблице плагинов и в
  дереве каталогов; в `COOKBOOK.md` — строка, если скиллы плагина
  закрывают задачу из её таблицы (по образцу `process-contracts`).
- Все новые файлы в `plugins/` — `.meta` с уникальным GUID (32 hex).
- AC: `audit.py validate` 0 errors. Ручные кейсы hook по контракту.
  Security-чеклист T02: ни один шаг setup не регистрирует MCP, не
  пишет в пользовательские конфиги агентов, не запускает
  `install.sh`/`init`/`install` бэкендов.

### T03. Гейты бэкендов + A/B-матрица на живом Unity-проекте

- Тестовый проект: `/Users/andrey.sachuk/ZooWorldPrototype`
  (`UnityProject/` внутри; asmdef-границы `ZooWorld.Runtime`/`Tests`/
  `PlayModeTests`, VContainer через `GameLifetimeScope` — подходят под
  гейт code-cortex и correctness-контроль). На время работ изменения
  проекта не коммитить.

- Версии пинются из T02; фактические — в RESULTS.md, серии не
  смешивать.
- **Гейты допуска до матрицы** (по SPEC «Приёмка»):
  - gortex: read-only подтверждён — пробный destructive-вызов через
    wrapper отклонён, write-подкоманды бэкенда либо отключены
    подтверждённым механизмом, либо отсутствие механизма зафиксировано
    в RESULTS.md как принятый риск; LSP-enrichment доказанно
    отключён;
  - code-cortex: контроль C#-качества (asmdef-границы, generic-метод,
    partial-класс, наследник в другой сборке);
  - graphify-csharp: MSBuild успешно оценивает Unity-сгенерированные
    проекты тестового проекта; `query symbols` возвращает
    compiler-resolved результат;
  - roslyn-nav и code-index: MSBuild/Roslyn успешно оценивает
    Unity-проекты; `find-usages`/`find_references` по реальному
    символу возвращает результат; для roslyn-nav — отдельная проверка
    глубины семантики (compiler-resolved или best-effort).
  Провал гейта = бэкенд выбывает, причина в RESULTS.md.
- Smoke каждого прошедшего бэкенда: эквивалент `find_usages` через
  wrapper по реальному символу возвращает usages; исключения применены;
  freshness-сигналы наблюдаемы.
- Correctness-контроль: фиксированный набор символов, сверка usages с
  ground truth (`rider_nav.py` при живом Rider, иначе ручная проверка);
  FP/FN зафиксированы для каждого бэкенда.
- Security-чеклист прогона: MCP не зарегистрирован нигде (проверить
  конфиги сессии командами, зафиксировать вывод); destructive-вызовы
  через wrapper отклонены; `.gortex.yaml` содержит только `exclude`;
  SHA256/провенанс бинарей в RESULTS.md.
- A/B `/harness-test`. Матрица: без живого Rider — grep против каждого
  прошедшего бэкенда; с живым Rider — baseline `rider_nav.py` против
  `rider_nav.py` + индекс. Фиксированная задача (навигация + правка)
  одинакова во всех прогонах.
- Метрики: токены, wall time запросов (серия со stdev), **index
  build/cold-start time отдельно**, tool calls, чтения файлов,
  grep/search-вызовы, CLI-вызовы, ложные warning, correctness.
  Отчёт — `RESULTS.md` с версиями и ссылками на сырые логи.
- Полнота CLI-режима против MCP каждого бэкенда — факт матрицы.
- Слепые зоны вручную: метод из `UnityEvent` в сцене — индекс
  показывает 0, правило удерживает агента от удаления.
- Критерии вывода:
  - merge готовить только если CLI-индекс сокращает чтения файлов и
    grep-вызовы без регресса токенов/wall time и без провала
    correctness;
  - заранее заданного tie-break нет: пользователь выбирает по
    RESULTS.md, где correctness важнее токенов, токены важнее
    поверхности;
  - при живом Rider без добавленной ценности индекса — область
    применения сужается до headless/multi-repo/cross-language;
  - провал всех бэкендов = «откат», merge не готовить;
  - ложные warning hook в недоступных состояниях — блокер merge.
- AC: RESULTS.md с цифрами и выводом.

### T04. Независимое ревью, решение о merge

- Предусловие: `process-contracts` доведён до проверенного состояния —
  он входит в scope ветки по решению пользователя.
- Ревью диффа ветки целиком через `/process-verify` + сверка со SPEC.
- Отдельно проверить «Риски и ограничения»: зрелость бэкендов, полнота
  CLI, permission-гранулярность, дублирование Rider, шум напоминаний.
- Решение о merge — пользователь.

## Приложение: индексация документации Unity API и ресурсов проекта

В merge-scope ветки не входит. Вопрос открытый, решение о том, нужна
ли вообще такая индексация, принимается по измерению боли, а не по
спискам инструментов. Отдельная ветка/сессия, когда пользователь
решит запустить:

1. **Замер боли (первый шаг, без установки чего-либо).** Разбор
   реальных сессий (логи Devin, `Logs/`) по двум маркерам:
   - сколько раз агент правил код с несуществующими/ошибочными
     сигнатурами Unity API и сколько это стоило (правки, пересборки,
     токены);
   - сколько раз в headless-сессиях задавались вопросы о структуре
     сцен/префабов/ассетов и чем они разрешались (чтение YAML
     целиком, просьбы к пользователю, отказы).
   Если маркеры в пределах шума — вопрос закрыт как несуществующий,
   инструменты не нужны. Формат и пороги — по образцу token-budget
   серий.
2. **Решение по документации** (только если боль подтверждена):
   кандидат по стеку harness — SQLite-БД unity-api-mcp, опрашиваемая
   `sqlite3` напрямую из скилла, без python-сервера и uvx; серверный
   вариант не рассматривать (python 3.10+/uv отсутствуют).
3. **Решение по ресурсам** (только если боль подтверждена): read-only
   парсер Unity YAML (`.unity`/`.prefab`/`.asset`) внутри harness на
   python3 stdlib — извлечение иерархии GameObject и inspector-полей
   в компактной форме; внешние node-инструменты (archived) не
   использовать. Покрывает слепые зоны `UnityEvent`/`[SerializeField]`
   в headless, дополняя эту ветку.
