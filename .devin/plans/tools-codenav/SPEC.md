# ТЗ: плагин `tools-codenav` — headless-навигация по коду через CLI индекса символов

Ветка: `feature/tools-codenav` (пересоздана от main 2026-12-03 вместо
удалённой `feature/tools-gortex`); плагин и интеграция бэкенд-нейтральные. Версия 3 пересмотра (2026-12-03):
добавлен третий кандидат graphify-csharp и правки независимого ревью.
Версия 4 (2026-12-03): внешний поиск добавил кандидатов RoslynNavigator
и code-index; scip-dotnet, lsif-dotnet, Roslynk, RoslynMcp, Zoekt и
universal-ctags/ast-grep разобраны и отвергнуты.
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
Ограничения: требует .NET SDK под выбранный tool asset (`net10.0` или
`net11.0`; на машине .NET 8 — установка документируется в T02); нужен
Unity-сгенерированный `.sln`/`.csproj`; MSBuild-оценка Unity-проектов не
проверена — это его гейт в T03; ранняя зрелость (релизы v0.x, один
автор, публичен с 2026-09 — фактическую версию фиксировать по релизам
в T02); холодный запрос переоценивает MSBuild каждый раз.

### RoslynNavigator (`roslyn-nav`, Forgate-Labs), версия пинится в T02

.NET global tool на Roslyn; командная поверхность совпадает с нишей:
`find-symbol`, `find-usages`, `find-callers`, `get-method`, `list-class`.
Помимо навигации умеет мутации членов через AST — destructive-
поверхность отсекается тем же wrapper whitelist. Установка не из NuGet:
clone + `dotnet pack` + `dotnet tool install --global --add-source` —
провенанс по commit SHA, версии .NET SDK и SHA256 собранного пакета,
не по релизу. 7 звёзд, ~100 коммитов,
один автор; глубина «семантики» (compiler-resolved usages или
workspace best-effort) — проверяется гейтом T03 наравне с остальными.

### code-index (donsimpson66), версия пинится в T02

.NET 10 CLI, index-first: детерминированные JSON-артефакты
(symbols/edges/references), запросы `find-symbol`/`get-symbol`/
`get-children`/`find_references`, call flow, test links,
инкрементальная пересборка из артефакта. Опциональный MCP-сервер
игнорируется — используется только CLI. Самый сырой кандидат:
0 звёзд, ~40 коммитов; гейт T03 по MSBuild-оценке Unity-проектов
обязателен.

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
- scip-dotnet (Sourcegraph) — строит `index.scip` для выгрузки в
  Sourcegraph; локального query-инструмента нет (protobuf + `src` CLI
  на инстанс). Для локальных точечных запросов это формат и чужая
  инфраструктура, а не инструмент; свой SCIP-запросчик
  непропорционален.
- lsif-dotnet — .NET 6, проверен только на Windows, заброшен.
- Roslynk — резидентный HTTP-сервер на loopback, тот же класс что
  Serena.
- RoslynMcp — MCP-сервер, прямое нарушение решения «без MCP».
- Zoekt — триграммный full-text поиск без семантики символов: решает
  «лучший grep», а не usages/callers; индекс ~3.5× корпуса.
- universal-ctags — только name→definition без usages.
- ast-grep — структурный поиск по AST без call graph; нишу не
  закрывает. Не в этой ветке; кандидат на улучшение grep-уровня
  иерархии, если матрица покажет, что он — узкое место.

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
  `blast radius` = transitive callers до depth N, бэкенд без
  поддержки — понятная ошибка; вывод ограничен (лимит строк/байт) —
  truncation по полям ответа, freshness/trust-метаданные сохраняются.
- MCP не регистрируется ни для одного бэкенда. Если в T03 выяснится,
  что CLI-режим какого-то бэкенда функционально урезан против его MCP —
  это факт матрицы, не повод зарегистрировать MCP молча.
- Иерархия навигации по C#: `rider_nav.py` при живом Rider и включённом
  `ide-rider` → wrapper индекса при живом индексе → grep. Выбор бэкенда
  в рантайме — скилл: `which`/probe установленных бэкендов; при
  нескольких живых — детерминированный приоритет Roslyn/MSBuild
  (graphify-csharp → roslyn-nav → code-index), затем tree-sitter
  (code-cortex → gortex), override через `--backend`; ни одного живого —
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
- Permission в каталоге: `{id: "codenav-cli", label, description}` с
  allow/denyWhenOff на `Exec(gortex)`, `Exec(code-cortex-mcp)`,
  `Exec(graphify-csharp)`, `Exec(roslyn-nav)`, `Exec(code-index)` и
  `Exec(dotnet tool)`, `Exec(dotnet pack)`, `Exec(dotnet run)`,
  `Exec(dotnet build)` для установки — `label`
  обязателен, оба валидатора его требуют. В `profiles.default` не
  добавлять. Осознанно: permission-правила — контроль friction/автоаппрува,
  а не sandbox; конструктивная защита — wrapper whitelist + запрет
  прямых вызовов бэкендов в скилле. `Exec(gortex)` в `allow`
  пропускает destructive-подкоманды, `Exec(dotnet tool)` —
  `update`/`uninstall`: сдерживает только дисциплина скилла, поэтому
  гранулярность аргументов в permission rules выясняется в T02; если
  поддерживается — сузить.
- `PreToolUse`-хук на поиск: matcher `^(grep|exec)$` — иначе
  shell-поиск через `exec` обходит напоминание; для `exec` срабатывает
  только если команда содержит `grep`/`rg`/`ag`. Схема payload хука
  (имя инструмента, аргументы `pattern`/`command`, session_id, cwd)
  проверяется в T02 до реализации; если аргументы недоступны —
  fallback: один warning на сессию при живом индексе. Warning только
  при «идентификаторе» (точный C#-идентификатор; glob/путь/regex-
  альтернатива — тихо) и доказанно живом индексе; probe
  машинно-читаемый, без side effects, укладывается в timeout 2
  секунды; конкретная probe-команда per-backend фиксируется в T02
  (gortex — daemon status; code-cortex — статус проекта; graphify —
  активная `watch`-сессия или свежий timestamp экспорта; roslyn-nav/
  code-index резидентного индекса не имеют — вероятно `hook:
  deferred`). Любой сбой probe (non-zero, невалидный JSON, отсутствие
  бинаря, зависание) трактуется как «индекс не жив» → тихо; кеш 30
  секунд в `${TMPDIR:-/tmp}` (mode 0600) по session_id + project hash
  (имена cache-файлов санитизируются); warning не чаще одного на
  сессию и проект. Нет probe ни у одного бэкенда — hook не добавлять
  (`hook: deferred`).
- Ни один бэкенд — не компилятор (кроме graphify-csharp по построению,
  но и его вывод не заменяет сборку): после правок проверка сборкой
  (`unity`/`build_solution_*`).

## Транспорт CLI vs MCP — открытая гипотеза (2026-12-04)

Решение «только CLI» взвешивало фиксированную цену резидентной
MCP-схемы и поверхность безопасности, но не взвешивало маржинальную
цену вызова CLI: spawn процесса на каждый запрос, permission-трение,
отсутствие тёплого состояния (workspace/индекс грузится заново, если
бэкенд не имеет собственного daemon'а), невидимость инструмента для
модели — adoption держится только на скиллах и правилах, что и
показал провал T03. Пробел выявлен в обсуждении после T03 и по
мотивам мнения сообщества: «всё мерить и фитить под свои задачи»;
утверждения вида «всегда X, никогда Y» требуют чисел.

Гипотеза thin MCP: резидентный сервер с 5–10 навигационными
операциями поверх выбранного бэкенда — тёплый workspace, видимость в
схеме инструментов каждой сессии, дешёвый вызов, server-side
агрегация цепочек. Цена — фиксированные ~500–1500 токенов схемы
каждую сессию, включая сессии без навигации. Токеново тонкий CLI с
truncation ≈ тонкий MCP на вызов; реальная разница — wall-time
холодного старта, adoption и permission-трение.

Не реализуется в этой ветке — кандидатов-готовых thin MCP у бэкендов
нет, это отдельный проект. Решение принимается по данным
codenav-random: per-call wall time после прогрева (кеширует ли
бэкенд workspace между CLI-процессами), фактическая частота вызовов
в edit-задаче, adoption при CLI + триггере в AGENTS.md. Если
per-call стоимость высока из-за холодного старта или adoption не
поднимается — thin MCP выносится в отдельную ветку с пересмотром
security-контекста (фильтрация инструментов по образцу disabledTools
rider вместо полной схемы).

## Риски и ограничения

- Зрелость всех пяти бэкендов ограничена; версии пинятся, смена версии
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
main. `audit.py` формат принимает (отдельный `MCP_RULE_RE`). T01 также
выравнивает `checkRules` в `validate.mjs` по ключам с `audit.py`
(`denyWhenOff` сейчас в CI не валидируется).

## Приёмка

- `python3 scripts/audit.py validate` — 0 errors; `validate.mjs` — в
  CI зелёный.
- Гейты допуска (до матрицы, каждый со своим барьером):
  - gortex: read-only подтверждён — destructive через wrapper отклонён
    пробой, write-подкоманды бэкенда либо отключены подтверждённым
    механизмом, либо отсутствие механизма зафиксировано в RESULTS.md
    как принятый риск; LSP-enrichment доказанно отключён;
  - code-cortex: контроль C#-качества — usages/symbol-info для символов
    через границы asmdef, generic-метода, partial-класса;
  - graphify-csharp: MSBuild успешно оценивает Unity-сгенерированные
    проекты тестового проекта; `query symbols` по реальному символу
    возвращает compiler-resolved результат;
  - roslyn-nav и code-index: MSBuild/Roslyn успешно оценивает
    Unity-проекты тестового проекта; `find-usages`/`find_references`
    по реальному символу возвращает результат.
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
  gortex CLI, code-cortex CLI, graphify-csharp CLI, roslyn-nav CLI,
  code-index CLI (кто прошёл гейты);
  при доступном Rider baseline `rider_nav.py`. Метрики: токены, wall
  time запросов (серия со stdev), **index build/cold-start time**,
  tool calls, чтения файлов, grep/search-вызовы, CLI-вызовы, ложные
  warning, correctness.
- Вывод по метрикам: бэкенд (или ни одного) выбирается пользователем
  по RESULTS.md; заранее заданного tie-break нет — correctness важнее
  токенов, токены важнее поверхности. Провал всех бэкендов — откат к
  grep + `rider_nav.py`, merge не готовить.
- Smoke напоминаний хука по контракту.
