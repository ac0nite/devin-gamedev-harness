# devin-gamedev-harness

[English](README.md) | Русский

Конфигурационный harness Devin CLI для Unity gamedev-проектов.

Один репозиторий — три части:

- **UPM-пакет** (`package.json`, корень) — меню `Devin →` в Unity Editor
  для покомпонентной настройки проекта. Единственная точка входа.
- **Манифест Devin-плагина** (`.devin-plugin/plugin.json`) — идентичность
  репозитория; зависимостей не объявляет — установка идёт через меню,
  а не через plugin-resolution.
- **Каталог** (`catalog.json`) — источник истины для окна конфигурирования:
  плагины, профили, эксклюзивные выборы, MCP-серверы, разрешения.

## Содержимое

| Плагин | Что внутри |
|---|---|
| unity-baseline | Всегда-активные правила + скиллы: стиль C#, workflow unity-cli, гигиена проекта |
| unity-mcp | Скиллы и доки Unity MCP (сервер-мост к Editor подключается через меню) |
| unity-knowledge | Глубокие знания Unity 6 API: scripting, physics, UI, animation, input, testing, performance (26 скиллов) |
| unity-workflow | Codegen-workflows: scaffold фичи, NUnit-тесты, UI Toolkit binding, FSM, SO-архитектура, game feel, debugging, editor tooling |
| ui-ux | Чеклисты и правила раскладки uGUI |
| game-patterns | Карта «проблема → паттерн»: спавн, события, состояния, UI, DI, анти-паттерны |
| netcode-patterns | Подходы к мультиплееру: топологии, авторитет, синхронизация, prediction/interpolation, транспорт, security-чеклист ревью |
| process-story | Жизненный цикл задачи (story-loop), дизайн-доки (design-lite + полные шаблоны design-docs), workflow-log, checkpoint/restore сессии |
| process-verify | Скиллы verify/commit/trace/ai-slop-cleaner, агенты reviewer + plan-reviewer, мутационные проверки, evidence-гейты + advisory-хуки |
| process-contracts | Согласованность многослойных доков: правило один раз в определителе, производные ссылаются `contract:Имя`, чекер + advisory-гейт на коммите; конфиг проекта `.devin/docs-contracts.json` |
| ide-rider | Скиллы через Rider MCP: семантический рефакторинг, навигация по индексу IDE через компактный `rider_nav.py`, отладчик, поиск тестов, Unity-профайлер + синхронизация порта `rider-connect` (нужен запущенный Rider с включённым MCP) |
| tools-codenav | Headless-навигация по C# через CLI-индексы символов: read-only wrapper `codenav_cli.py` поверх graphify-csharp / roslyn-nav / code-index / code-cortex-mcp / gortex — без регистрации MCP; установка бэкендов и хук «индекс жив» |
| harness-guide | /general-guideline + /liveops-guidelines — гайды «что вызывать», генерируемые под реально подключённые плагины проекта |
| harness-test | /harness-test — контрольный прогон фиксированной задачи в дочерней `devin -p` сессии, отчёт ресурсов (модель, токены, время) для A/B-сравнения плагин вкл/выкл |

| Библиотека | Заменяет / покрывает |
|---|---|
| lib-unitask | Task/корутины → GC-free async |
| lib-prime-tween, lib-dotween | корутины/lerp → твин-движки |
| lib-vcontainer | ручное связывание → DI-контейнер со scoping |
| lib-r3 | UniRx → reactive streams |
| lib-memorypack, lib-messagepack | Бинарная сериализация |
| lib-netcode, lib-mirror, lib-litenetlib | Сетевые стеки (NGO, Mirror, RUDP) |
| lib-input-system | Ввод: ремаппинг, геймпады |
| lib-cinemachine | Процедурные камеры |
| lib-animancer | Animator .controller → код-дривен анимация |
| lib-addressables | Async-загрузка ассетов, DLC |
| lib-naughty-attributes | Атрибуты инспектора без CustomEditor |
| lib-zlogger | Zero-alloc логирование |
| lib-nsubstitute | Моки для EditMode-тестов |
| lib-unity-localization | Локализация, таблицы строк |

| Инструментарий репо | Назначение |
|---|---|
| Окно `Devin →` | catalog.json → `.devin/config.json` в потребляющем проекте |
| Тоглы разрешений | списки allow/deny/ask, `denyWhenOff` — жёсткий блок |
| harness-check | Аудит репо: `validate`, `meta_audit`, `freshness`, `collect_claims` (MCP + CLI + `/harness-check`) |
| /mirror-*, /rider-* | Мейнтейнерские скиллы: дрейф-аудит vendored-плагинов против апстрима + точечный репорт (lib-mirror, ide-rider) |
| scripts/audit.py | CLI-зеркало валидатора (Python 3, без Node) |
| scripts/validate.mjs | Те же структурные проверки для CI (Node 20) |

## Структура

```
├── package.json               # манифест UPM-пакета (com.ac0nite.devin-harness)
├── .devin-plugin/plugin.json  # мета-плагин Devin
├── catalog.json               # плагины/профили/MCP/разрешения для окна
├── COOKBOOK.md                # маршрутизация «задача → инструмент» и связки
├── .devin/
│   ├── mcp_config.json        # MCP-сервер harness-check (репо-локальный, в git)
│   └── skills/                # repo-локальные: /harness-check, /mirror-*, /rider-*
├── Editor/                    # код Unity Editor (DevinHarness.*)
├── plugins/
│   ├── unity-baseline/        # правила + скиллы (C#-стиль, unity-cli, …)
│   ├── unity-mcp/             # доки Unity MCP (сервер подключается через меню)
│   ├── unity-knowledge/       # глубокие знания Unity 6 API (vendored)
│   ├── unity-workflow/        # codegen-workflows (scaffold, тесты, FSM, SO)
│   ├── ui-ux/                 # чеклисты uGUI
│   ├── game-patterns/         # карта «проблема → паттерн»
│   ├── netcode-patterns/      # каталог подходов к мультиплееру
│   ├── process-story/         # жизненный цикл задачи, design-lite, workflow-log, checkpoint
│   ├── process-verify/        # verify/commit/trace/cleanup, ревью-агенты, guard'ы
│   ├── process-contracts/     # согласованность доков: именованные контракты + чекер ссылок + гейт
│   ├── ide-rider/             # скиллы Rider MCP + rider_nav.py (рефакторинг, навигация, отладка, тесты, профайлер)
│   ├── tools-codenav/         # CLI-навигация по индексу кода: codenav_cli.py + скиллы бэкендов и хук
│   ├── harness-guide/         # /general-guideline + /liveops-guidelines
│   ├── harness-test/          # /harness-test — бенчмарк-сессия с замером ресурсов
│   └── lib-*/                 # справочники библиотек (UniTask, VContainer, …)
└── scripts/
    ├── validate.mjs           # структурная валидация (CI, Node 20)
    ├── audit.py               # те же проверки в CLI (локально, без Node)
    └── harness_check_mcp.py   # MCP stdio-обёртка над audit.py
```

## Установка в Unity-проект

Добавить в `Packages/manifest.json`:

```json
"com.ac0nite.devin-harness": "https://github.com/ac0nite/devin-gamedev-harness.git"
```

Дальше — меню `Devin` в редакторе: **Update**. На свежем проекте он
создаёт `.devin/` и пишет `requiredPlugins` профиля default; состав плагинов
дальше меняется через **Configure**.

Требуется: Devin CLI/Desktop, `unity` CLI, `com.unity.pipeline` в проекте
(Unity 6+).

## Окно конфигурирования

`Devin → Configure` читает `catalog.json` и пишет
`<проект>/.devin/config.json`:

- **Плагины** — чекбокс на запись каталога; применяются как
  `requiredPlugins`. При git-установке пакета — `git-subdir` на
  `repoUrl` с пином `"sha"` на коммит установленного пакета
  (`packages-lock.json`): контент плагинов жёстко следует за версией
  харнесса в проекте, а не за липким резолвом remote HEAD. При
  embedded-установке (`Packages/com.ac0nite.devin-harness`) — `local`
  источник на живую копию пакета.
- **Профили** — пресеты наборов плагинов (напр. `default` =
  unity-baseline + unity-mcp).
- **MCP-серверы** — записи попадают в `.devin/mcp_config.local.json`
  (в .gitignore; секреты остаются локальными). Сервер `rider` — по HTTP
  и при первой регистрации пишется **выключенным** (`"disabled": true`,
  dormant-by-default: схемы `mcp__rider__*` не входят в контекст сессии,
  пока инструменты не нужны). Активация: `devin mcp enable rider` —
  инструменты появятся в новой сессии, горячей перезагрузки нет;
  `devin mcp disable rider` — возврат в dormant. Дальше флаг
  пользовательский — Apply его не перезаписывает. Apply пробует
  записанный url, кастомный `mcpServerPort` из настроек Rider и дефолт
  64482 и пишет первый живой endpoint. Из сессии Devin активацию,
  синхронизацию порта и диагностику делает скилл
  `/ide-rider:rider-connect`. Read-only навигация по C# активации не
  требует: `rider_nav.py` ходит в Rider по HTTP напрямую.
- **Эксклюзивные выборы** (`exclusiveGroups`) — радио-варианты, где выбор
  одного отменяет остальные. `logging`: `game-debug` (генерируемая
  обёртка из `unity-debugging`) или `zlogger`. Пишется в
  `harness.choices.<группа>`; `pluginPath` выбранного варианта
  принудительно синхронизируется с чекбоксами плагинов при Apply.
- **Разрешения** — см. ниже.

Всё, что пишет окно, помечено managed; правила, добавленные вручную,
сохраняются при следующем Apply.

## Обновление harness

1. Обновить UPM-пакет в Unity Package Manager (re-resolve).
2. Выполнить `Devin → Update`.
3. Перезапустить сессию Devin — плагины загружаются на старте сессии.

`Update` обновляет инструменты машины, проверяет проектную обвязку и
переписывает только поле `"sha"` у существующих записей harness в
`requiredPlugins`. Он не пересобирает список, не меняет порядок, url и path
записей и не трогает сторонние плагины; состав меняется явно через
`Devin → Configure`. Если в профиле default новой версии пакета появились
плагины, которых нет в конфиге проекта, `Update` покажет их в диалоге, но не
включит автоматически.

## Разрешения

Модель Devin — три состояния: `allow` выполняет молча, команда вне списков
спрашивает, `deny` блокирует. Окно пишет все три списка.

`permissionsBaseline` применяется всегда: read-only команды
(`git status`, `diff`, `log`, `show`, `blame`, `ls-files`, `rev-parse`,
`describe`) разрешены; необратимые операции (`push --force`,
`reset --hard`, `clean`, `reflog expire`, `filter-branch`, `git config`)
запрещены.

Три git-тогла управляют изменяющими операциями. Правила `denyWhenOff`
тогла уходят в `deny`, когда он выключен — «off» это блок, а не вопрос:

| Тогл | ON разрешает | OFF запрещает |
|---|---|---|
| git-repo | `init`, `clone`, `remote add` | то же |
| git-commit | `add`, `commit`, `stash`, `restore --staged` | `add`, `commit`, `stash` |
| git-push | `push`, `pull`, `fetch` | то же |

Четвёртый тогл, `rider-mcp`, — не про git: ON разрешает все вызовы
`mcp__rider__*` (навигация, рефакторинг, отладчик, тесты,
Unity-профайлер), OFF уводит их в `deny`.

### Известный предел

Правила матчатся по префиксу команды. Они не видят внутрь составных
команд (`git remote -v && git push --force`), subshell и пайпов. Хук
`exec-guard` из `process-verify` закрывает этот зазор для очевидных
длинных форм деструктивных операций; короткие флаги вроде `push -f`
покрыты baseline deny-записями, а не полноценным парсингом shell.
Это намеренно — трактовать как перила, а не песочницу.

## Процессные плагины

Три опциональных плагина добавляют workflow-слой поверх справочных скиллов.

**process-story** — `story-loop` (готовность → реализация → проверка →
done), `design-lite` (GDD-lite, ADR, шаблоны acceptance-критериев),
`checkpoint` + `restore` (состояние сессии в `CHECKPOINT.md`, продолжение
после clear/компакции с drift-проверкой).
Всегда-активные правила: планы и дизайн-документы — источник истины;
проверенные рабочие процессы — в `.devin/workflow-log.md`; невыполненные
проверки отчитываются как `pending`, никогда «done».

**process-verify** — `verify` (найти и прогнать собственные проверки
проекта, отчёт Verified/Unverified), `commit` (коммиты в конвенции
проекта, разбитые по смыслу, secret-scan добавляемых строк), `trace`
(отладка конкурирующими гипотезами через параллельные read-only
субагенты), `ai-slop-cleaner` (чистка без смены поведения, под замком
тестов), `review-gate` (независимый read-only reviewer-агент,
фолбэк `subagent_explore`), агент `plan-reviewer` (дифф против плана),
`mutation-check` (одно поведенческое изменение
за раз в отдельном worktree), `evidence-check` (визуальные изменения
требуют реального скриншота, а не зелёных тестов), `claim-check` (факты
о внешних системах — реверс оригинала, библиотеки, протоколы — требуют
evidence-артефактов инструментов; у `review-gate` есть реверс-режим
«спека против первоисточника», шаблон матрицы `source-evidence.md`
в design-docs).
Advisory-хуки:
`read-guard` предупреждает о больших markdown-чтениях, `commit-guard` — о
staged `.env`/TODO/битом JSON, `exec-guard` — о деструктивном git в
составных командах, `unity-files-guard` — о правках `.meta`/`.csproj`/`.sln`
и путей `Library`/`Temp`/`obj`/`UserSettings`.

**process-contracts** — согласованность многослойных документов (ТЗ →
производные конверты/чек-листы), где одно правило, переписанное в
нескольких файлах разными словами, молча дрейфует. Правило пишется один
раз в файле-определителе под стабильным именем; производные ссылаются
на имя (`contract:Имя`), а не пересказывают текст. `contracts-check.py`
резолвит каждую ссылку против реестра, извлечённого из определителей
(marker-regex), и сообщает о битых ссылках, requireRef-файлах без единой
ссылки, дублях имён и пропавших источниках — пересказ без ссылки он не
видит, эта часть держится конвенцией. Advisory-хуки:
`contracts-commit-guard` прогоняет чекер, когда `git add`/`git commit`
трогает контрактный скоуп (на commit — staged-контент, на add/`-a` —
рабочее дерево), `contracts-edit-warn` добавляет контекст при правке
определителя или производного файла. Проект подключает механизм через
`.devin/docs-contracts.json` (файлы-определители + маркер, паттерн
ссылки, производные glob'ы); без конфига всё — тихий no-op. Скилл:
`/process-contracts:contract-edit`.

Enforcing-вариант — подключить те же скрипты в `.devin/hooks.v1.json`
потребляющего проекта в режиме block: хуки плагина спроектированы
advisory (fail-open).

Маршрутизация «задача → инструмент» и связки — в [COOKBOOK.md](COOKBOOK.md).

## harness-check (аудит репозитория)

Инструментарий проверки самого harness'а. Живёт только в этом
репозитории — потребляющие проекты его не получают.

- MCP: `.devin/mcp_config.json` регистрирует `harness-check`
  (`validate`, `meta_audit`, `freshness`, `collect_claims`) в любой
  Devin-сессии, открытой здесь.
- CLI: `python3 scripts/audit.py [validate|meta|freshness|claims]` —
  те же проверки без сессии. `freshness` сравнивает `lib-*` плагины с
  апстрим-тегами GitHub (нужна сеть; версия пинится строкой
  `upstream-version:` в SKILL.md; честный SKIP для репозиториев без
  semver-тегов). `claims` извлекает императивные правила из всех `.md`
  для прохода на противоречия — инструмент собирает, агент судит.
- Slash-команда: `/harness-check [validate|meta|freshness|claims|all]`
  — сначала MCP, фолбэк на CLI.
- По той же схеме — дрейф vendored-плагинов: `/mirror-check` +
  `/mirror-update` (lib-mirror против MirrorNetworking/Mirror),
  `/rider-check` + `/rider-update` (ide-rider против
  JetBrains/rider-skills и живого toolset локального Rider).

## harness-test (бенчмарк сессии)

`plugins/harness-test` отдаёт потребляющим проектам `/harness-test
[label]`. Один прогон = одна дочерняя `devin -p` сессия внутри проекта,
выполняющая фиксированную задачу (`harness-bench v2`): создать три
C#-файла в `.harness-test-scratch/` — утилитный класс, его consumer и
NUnit-фикстуру — затем переименовать метод и перенести класс в новый
namespace с правкой всех ссылок. Задача нейтральна к плагину и одинакова
во всех прогонах; какой плагин тестируется — ей безразлично. Тесты
только пишутся, не запускаются (exec в дочерней сессии запрещён), а
ожидаемые значения выбраны выводимыми рассуждением — у `Sha8` проверяется
формат, не литерал хеша.

A/B-сценарий: два прогона с переключением плагина/MCP между ними —
`devin mcp disable rider` / `devin mcp enable rider` или меню `Devin →` —
например `/harness-test rider-off`, затем `/harness-test rider-on`;
сравниваются строки отчётов. Отчёт — таблица: модель, токены, wall time,
число шагов/tool calls, exit code.

Нюансы:

- Нужен `devin` CLI (PATH или путь внутри Devin.app) и залогиненный
  аккаунт — дочерний прогон расходует ресурсы как обычная сессия.
- Дочерняя сессия идёт с `--permission-mode smart`: workspace-правки
  автоматически одобрены и MCP-вызовы могут выполняться без промптов —
  `accept-edits` заблокировал бы MCP-промпты и обесценил бы
  A/B-сравнение. `smart` по-прежнему блокирует высокорисковые команды
  (`rm`, `sudo`, мутирующий `git`, установки пакетов). Если `smart`
  недоступен в аккаунте, прогон падает обратно на `accept-edits`, и отчёт
  помечает искажение. Промпт задачи дополнительно запрещает
  терминал/exec.
- Токены и модель берутся из `--export` транскрипта (ATIF), имена полей
  которого — не документированный контракт: скилл смотрит реальную схему
  и пишет `n/a` вместо выдуманных цифр. Wall time и exit code
  измеряются всегда.
- Очистка обязательна даже при падении: scratch-каталог удаляется, запись
  дочерней сессии стирается через `devin rm --force`, `git status`
  проверяется на stray-файлы.

Как читать результат: тест *измеряет* дельту, а не обещает её. Плагин
помогает только там, где задача упирается в то, что он даёт — для Rider
это шаги переименования/навигации. На задаче такого размера включённый
MCP ещё и добавляет определения инструментов в контекст, поэтому честный
исход — прирост, паритет или небольшой оверхед; именно эту дельту и
показывает пара прогонов.

## Валидация

- `python3 scripts/audit.py validate` — манифесты, catalog↔файловая
  система, frontmatter скиллов/агентов, hooks.json (события, regex,
  пути скриптов), покрытие `.meta`, дубли GUID, orphan-ссылки.
  Работает везде, где есть Python 3.
- `node scripts/validate.mjs` — тот же структурный слой для CI
  (`.github/workflows/validate.yml`, Node 20).

Перед коммитом оба должны отчитаться `0 errors, 0 warnings`.

## Лицензирование

Сам harness — MIT (см. манифесты плагинов). Файлы, которые его скиллы
записывают в потребляющий проект — `.devin/config.json`, `.editorconfig`,
`CHECKPOINT.md`, workflow-log, сгенерированный код — MIT No Attribution
(MIT-0): можно использовать без сохранения уведомления.
