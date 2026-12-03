# ТЗ: плагин `tools-codenav` — headless-навигация по коду через CLI индекса символов

Ветка: `feature/tools-codenav` (пересоздана от main 2026-12-03 вместо
удалённой `feature/tools-gortex`); плагин и интеграция бэкенд-нейтральные. Версия 3 пересмотра (2026-12-03):
добавлен третий кандидат graphify-csharp и правки независимого ревью.
Предыдущие формулировки — в истории git.

## Контекст

Задача: агент читает веер файлов вместо точечного запроса к индексу
символов — лишние tool calls, токены, промахи. Ниша в harness:
навигация в headless-сессиях. `ide-rider` закрывает её только при живом
Rider (`rider_nav.py`); `unity` CLI закрывает ресурсы и сцены только
при живом Editor; без IDE агент падает на grep.

Security-контекст (проверено 2026-12-03): у Gortex закрыт кластер из
шести advisories (CVE-2026-62964 write-вне-репозитория; в v0.64.12 —
repo-local config с исполнением команд, запись в `.git`, симлинки
наружу, трекинг `$HOME`, DNS rebinding) плюс задокументированный
остаточный риск LSP-enrichment. Вывод: поверхность инструмента должна
соответствовать нише read-only навигации; каждая неиспользуемая
возможность — чистый риск. Доктрина harness: zero-schema CLI по образцу
`rider_nav.py` — никаких резидентных MCP-схем.

Принципы интеграции:

1. **Только CLI, без регистрации MCP** ни в манифесте плагина, ни в
   пользовательском конфиге.
2. **Бэкенд — переменная**; выбор по измерениям T03.
3. **Единая точка входа — read-only wrapper** `codenav_cli.py`: скилл
   вызывает только его; wrapper валидирует операцию по whitelist и
   отсекает destructive-подкоманды любого бэкенда конструктивно, а не
   инструкцией.

## Кандидаты бэкенда

### Gortex (zzet/gortex), целевая `v0.64.12`

Статический бинарь, bespoke C#-tier (tree-sitter + resolver), daemon с
fsnotify, мультирепо, CLI `gortex call <compact-tool>`. Сильная
сторона — зрелость резолвера и freshness-маркировка ответов. Слабости:
security-история выше; дрейф (377 PR в релизе); daemon обязателен;
compact surface включает write-операции (`change` и др.) — допуск к
матрице только если read-only ограничение достижимо (wrapper whitelist
+ проверенный механизм отключения write-операций, если существует).

### code-cortex-mcp (tigercosmos), версия пинится в T02

Статический бинарь без зависимостей, tree-sitter по 155 языкам с type
resolution для C#. Read-only по файлам, но CLI содержит destructive
`delete_project` и `manage_adr update` — отсекаются wrapper'ом. Каждый
инструмент доступен как `code-cortex-mcp cli <tool>`; bounded replies
(`max_bytes`); trust-сигналы freshness в `inspect_symbol`. Слабости:
молодой (2026-05, один автор), бенчмарки самопальные, качество C#
resolution на Unity multi-assembly не проверено — контроль в T03.
`install.sh` не запускать никогда (прописывает клиентские интеграции и
hooks); авто-update не использовать.

### graphify-csharp (zachsaw/graphify-csharp), версия пинится в T02

Не путать с mainline Graphify (см. «Отвергнуты») — это независимый
проект. Headless Roslyn/MSBuild-индексер: компиляторная точность
usages/callers/overrides/implementations через границы проектов —
семантически тот же класс движка, что у Rider. Read-only конструктивно
и полностью: операции query/export/refresh/diagnostics/stop, записи в
исходники нет в принципе. CLI-first, bounded JSON pages; cold one-shot
queries с явным `--input` без резидентных процессов; `watch` — явный
foreground по решению. Честно документирует static-analysis limits
(«zero inbound edges ≠ unreachable» — совпадает с доктриной слепых
зон). NuGet-дистрибуция (`dotnet tool install`), MIT.
Ограничения: требует **.NET 10 SDK** (на машине .NET 8 — установка
документируется в T02); нужен Unity-сгенерированный `.sln`/`.csproj`;
MSBuild-оценка Unity-проектов не проверена — это его гейт в T03;
зрелость v0.2, один автор, публичен с 2026-09; холодный запрос
переоценивает MSBuild каждый раз.

## Отвергнуты

- **Graphify mainline (Graphify-Labs/graphify)** — C# парсится
  tree-sitter, не компилятором; открытый issue #5376: вызовы через
  статическое свойство-экземпляр (`AudioManager.Instance.Play()`,
  доминирующая Unity-идиома) не дают edges — в реальном проекте ~1170
  потерянных call sites на 2000 файлов. Retrieval — substring-поиск по
  labels, `graph.json` плохо масштабируется, зависимость Python
  3.11+/uv. Кодовый проход действительно локальный/бесплатный, но для
  навигации по Unity это не спасает.
- Serena — Roslyn LS требует .NET 10 плюс весь LSP-стек, 29
  MCP-инструментов в контексте, Unity-специфичные падения
  (oraios/serena#1014); семантически дублирует `ide-rider`. Тот же
  движок, что у graphify-csharp, но в форме тяжёлого резидентного
  сервера — именно то, чего избегаем.
- codesurface — только декларации публичного API, без usages/callers:
  нишу навигации не решает; python 3.10+/uvx.
- UnityIndexMCP — заброшен (2026-08, 0 звёзд, high-CVE в
  npm-зависимостях), требует node 22.
- unity-mcp-efficient — фасад над MCP for Unity; противоречит решению
  `b9fb1a0` (отказ в пользу `unity` CLI).
- ContextForge — репозиторий недоступен (404).
- unity-prefab-parser-mcp — archived, node; ниша ресурсов — отдельная
  задача (см. «Вне scope»).
- CodeGraph, Graphify-обёртки, CodeGraphContext, Sourcegraph MCP,
  Cognee — по исходным причинам (см. историю SPEC).

## Вне scope этой ветки

Исходный запрос включал индексацию документации Unity API и ресурсов
проекта (префабы/сцены). Это отдельные ниши, не смешиваем с навигацией.
Нужны ли они вообще — открытый вопрос: он решается замером боли в
реальных сессиях (частота ошибочных сигнатур API и headless-вопросов о
ресурсах, их стоимость в токенах и пересборках), а не подбором
инструментов. Процедура замера, пороги и кандидаты решений
(SQLite-БД unity-api-mcp через `sqlite3` для документации; read-only
парсер Unity YAML на python3 stdlib для ресурсов) — в приложении к
PLAN.md. До подтверждения боли ничего не строим.

## Решения

- Плагин `tools-codenav`, бэкенд-нейтральный. Навигационный скилл
  вызывает **только wrapper** `scripts/codenav_cli.py`; прямые вызовы
  бинарей бэкендов в скилле запрещены. После выбора бэкенда в T03
  допустимо сузить скилл до победителя — решение в RESULTS.md.
- Wrapper `codenav_cli.py` (python3 stdlib, по образцу компактности
  `rider_nav.py`): единая команда `codenav_cli.py <операция>
  [--backend X] [--project <abs-path>] [аргументы]`; whitelist операций
  (ориентация, поиск символа, usages/callers, цепочки вызовов, blast
  radius, сигнатура/источник) транслируется в CLI конкретного бэкенда;
  destructive-подкоманды (`change`/`delete_project`/`manage_adr`/
  `write`/`edit` и подобные) отсекаются до exec независимо от бэкенда;
  вывод ограничен (лимит строк/байт), freshness-сигналы не вырезаются.
- MCP не регистрируется ни для одного бэкенда. Если в T03 выяснится,
  что CLI-режим какого-то бэкенда функционально урезан против его MCP —
  это факт матрицы, не повод зарегистрировать MCP молча.
- Иерархия навигации по C#: `rider_nav.py` при живом Rider и включённом
  `ide-rider` → wrapper индекса при живом индексе → grep. Выбор бэкенда
  в рантайме — скилл: `which`/probe установленных бэкендов, приоритет
  по решению T03, до решения — тот, чей индекс жив; ни одного живого —
  тихий fallback на grep без warning.
- Слепые зоны Unity: связи через `.unity`/`.prefab`/`.asset`,
  `UnityEvent` из инспектора, `[SerializeField]`, строковые
  `SendMessage`/`Invoke`, рефлексия — «0 usages ≠ мёртвый код».
- DI (VContainer и аналоги): точки входа искать в регистрациях
  `builder.Register<T>()` у наследников `LifetimeScope`.
- Свежесть индекса: перед удалением/ренеймом по мотивам «нет usages»
  проверить freshness/trust-сигналы ответа; stale/partial/pending или
  отсутствие сигналов — запрет вывода о мёртвом коде. Для
  graphify-csharp freshness — барьер сессии/refresh по документации
  пиненой версии.
- Скоуп индекса gortex — `.gortex.yaml`, верхнеуровневый `exclude:`.
  Базовый Unity-набор: `Library/`, `Temp/`, `Logs/`, `obj/`, `Build*/`,
  `UserSettings/`, `MemoryCaptures/`, `Assets/TextMesh Pro/`,
  `**/*.g.cs`, `**/*.Designer.cs`, `**/*.meta`. `Assets/Plugins/` не
  включать без осознанной проверки. Шаблон — только `exclude`;
  исполнительные ключи (`index.transforms`, `index.grammars`,
  `extractor_plugins`, `semantic.providers`, `llm`) запрещены.
  LSP-enrichment отключён; точный механизм (`GORTEX_LSP_DISABLE` /
  `semantic.enabled: false`) верифицируется в T02 по документации
  v0.64.12 — неподтверждённый механизм = гейт не пройден.
- Скоуп индекса code-cortex — механизм исключений выясняется в T02;
  до подтверждения — нерешённая проблема, фиксируется в матрице.
- Скоуп индекса graphify-csharp — определяется составом `.sln`;
  Unity генерирует csproj для `Assets/` и embedded-пакетов, но не для
  immutable registry-пакетов. Полнота покрытия — факт матрицы.
- Все запросы — с явным путём проекта (`--project`/`--input`/
  эквивалент); inference по cwd запрещён — cwd сессии это корень
  harness, а не целевой проект.
- Permission в каталоге: `{id: "codenav-cli"}` с allow/denyWhenOff на
  `Exec(gortex)`, `Exec(code-cortex-mcp)`, `Exec(graphify-csharp)` и
  `Exec(dotnet tool)` для установки. В `profiles.default` не добавлять.
  Осознанно: permission-правила — контроль friction/автоаппрува, а не
  sandbox; конструктивная защита — wrapper whitelist. Гранулярность
  аргументов в permission rules выясняется в T2; если поддерживается —
  сузить.
- `PreToolUse`-хук на `grep`: warning только при идентификаторе и
  доказанно живом индексе; probe машинно-читаемый, без side effects,
  timeout 2 секунды; любой сбой probe (non-zero, невалидный JSON,
  отсутствие бинаря, зависание) трактуется как «индекс не жив» → тихо;
  кеш 30 секунд в `${TMPDIR:-/tmp}` (mode 0600); warning не чаще
  одного на сессию и проект. Нет probe ни у одного бэкенда — hook не
  добавлять (`hook: deferred`).
- Ни один бэкенд — не компилятор (кроме graphify-csharp по построению,
  но и его вывод не заменяет сборку): после правок проверка сборкой
  (`unity`/`build_solution_*`).

## Риски и ограничения

- Зрелость всех трёх бэкендов ограничена; версии пинятся, смена версии
  — пересмотр SPEC.
- Гейты допуска разные у каждого бэкенда (см. Приёмку); провал гейта —
  бэкенд выбывает без матрицы.
- CLI-режим может отставать от MCP-режима по полноте — мерить в T03.
- Холодный запрос graphify-csharp переоценивает MSBuild; стоимость
  cold-start всех бэкендов — метрика матрицы.
- Дублирование Rider: при живом Rider базовая навигация — `rider_nav.py`.
- Permission rules не sandbox: защита — wrapper + дисциплина скилла.

## Преднайденный баг (см. T01)

`scripts/validate.mjs` принимает правила только `Mcp(...)`, а
`catalog.json` уже содержит `mcp__rider__*` → CI-валидатор падает на
main. `audit.py` формат принимает (отдельный `MCP_RULE_RE`).

## Приёмка

- `python3 scripts/audit.py validate` — 0 errors; `validate.mjs` — в
  CI зелёный.
- Гейты допуска (до матрицы, каждый со своим барьером):
  - gortex: read-only ограничение подтверждено (wrapper + механизм
    отключения write-операций, если существует), LSP-enrichment
    доказанно отключён;
  - code-cortex: контроль C#-качества — usages/symbol-info для символов
    через границы asmdef, generic-метода, partial-класса;
  - graphify-csharp: MSBuild успешно оценивает Unity-сгенерированные
    проекты тестового проекта; `query symbols` по реальному символу
    возвращает compiler-resolved результат.
- Smoke: индекс/сессия построены с учётом исключений; эквивалент
  `find_usages` через wrapper по реальному C#-символу возвращает
  usages; freshness-сигналы наблюдаемы.
- Correctness-контроль: для фиксированного набора символов usages
  каждого бэкенда сверены с ground truth (`rider_nav.py` при живом
  Rider или ручная проверка); false positives/negatives зафиксированы.
  Индекс, экономящий токены ценой неправильных usages, хуже grep.
- Security-чеклист: MCP не зарегистрирован нигде; установка без
  клиентских интеграций/hooks; в `.gortex.yaml` только `exclude`;
  контрольные суммы/провенанс бинарей записаны; wrapper отсекает
  destructive-вызовы (пробный destructive-вызов отклонён).
- A/B через `/harness-test`: фиксированная задача в режимах grep,
  gortex CLI, code-cortex CLI, graphify-csharp CLI (кто прошёл гейты);
  при доступном Rider baseline `rider_nav.py`. Метрики: токены, wall
  time запросов (серия со stdev), **index build/cold-start time**,
  tool calls, чтения файлов, grep/search-вызовы, CLI-вызовы, ложные
  warning, correctness.
- Вывод по метрикам: бэкенд (или ни одного) выбирается пользователем
  по RESULTS.md; заранее заданного tie-break нет — correctness важнее
  токенов, токены важнее поверхности. Провал всех бэкендов — откат к
  grep + `rider_nav.py`, merge не готовить.
- Smoke напоминаний хука по контракту.
