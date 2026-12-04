# План: тест tools-codenav на масштабном рефакторинге ZooWorld

ТЗ: [SPEC.md](SPEC.md) (v3, 2026-12-04). Ветка: `feature/tools-codenav`.
Merge в `main` — только по решению пользователя после T04.

Сценарий Random заменён ZooWorld по решению пользователя. Каталог плана
`codenav-random` оставлен историческим, чтобы не ломать ссылки и стартовый
workflow. Главный вопрос эксперимента — вызывает ли агент индекс на большой
задаче переименования и даёт ли это измеримую пользу против grep/Rider.

## Workflow

Одна задача = одна новая сессия Devin. Задачи по порядку. Старт сессии —
тот же промпт, что в `.devin/plans/tools-codenav/PLAN.md` (читать SPEC.md,
PLAN.md, `.devin/workflow-log.md`; ветка `feature/tools-codenav`, чистое
дерево; `/process-story:story-loop`; done-гейт; коммит без бампа версии),
но путь плана — `.devin/plans/codenav-random/PLAN.md`.

Done-гейт общий: `python3 scripts/audit.py validate` — 0 errors; новые
файлы в `plugins/` — с `.meta`; правки `AGENTS.md`/`rules/`/`skills/`/
`agents/` — `audit.py claims > Logs/claims-<Txx>.txt` со сверкой; запись
в `.devin/workflow-log.md`; статус → DONE (или PENDING: <что не проверено>).

Для ZooWorld «чистое дерево» означает только
`git status --porcelain -- UnityProject/Assets` пуст. Существующие
harness-local изменения вне `Assets` фиксируются и не трогаются.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | Подготовка ZooWorld, ground truth, prompt и verifier | — | DONE |
| T02 | Пилот масштабного прогона и заморозка протокола | T01 | DONE |
| T03 | Основная матрица масштабного рефакторинга | T02 | TODO |
| T04 | Отчёт RESULTS.md + решение о merge | T03 | TODO |

## Задачи

### T01. Подготовка ZooWorld, ground truth, prompt и verifier

- Проверить состояние harness (`feature/tools-codenav`, чистое дерево) и
  ZooWorld (`UnityProject/Assets` чист; изменения вне Assets записать как
  исходные и не трогать). Unity Editor ZooWorld закрыть на время агентских
  правок; Rider остаётся открытым.
- Проверить/пересоздать `UnityProject/UnityProject.filtered.sln` без
  `*.Player.csproj`; стоковый `UnityProject.sln` оставить для Rider.
- Открыть `UnityProject.sln` в Rider и дождаться индексации. Smoke:
  `rider_nav.py --project /Users/andrey.sachuk/ZooWorldPrototype/UnityProject
  usages ZooWorld.Definitions.AnimalDefinition --count` (допустим более
  короткий qualified/unqualified вариант, если Rider требует иначе — записать).
- Собрать controlled PATH для ACP: backend-бинарии из реального
  `~/.local/bin`/`~/.dotnet/tools` не должны резолвиться; в codenav-режиме
  добавляется shim только с `roslyn-nav` (плюс `DOTNET_ROOT`/доступ к
  `~/.dotnet`, если smoke подтвердит требование MSBuildLocator). Smoke через wrapper:
  `codenav_cli.py --backend roslyn-nav --project
  /Users/andrey.sachuk/ZooWorldPrototype/UnityProject symbol AnimalDefinition`.
  Отдельно замерить cold-start и 3 горячих запроса.
- Зафиксировать ground truth до любого тестового прогона:
  - точные counts/файлы всех старых идентификаторов из SPEC (12 уникальных
    лексических имён; переименования свойств сверяются отдельно);
  - GUID `.cs.meta` девяти переименуемых файлов и полный инвентарь GUID
    существующих `.meta` для проверки уникальности нового `MovementTick`;
  - контрольные semantic-запросы roslyn-nav/rider_nav (`AnimalDefinition`,
    `MovementProfile.CreateStrategy`, `IMovementStrategy.FixedTick`,
    `MovementContext.TryCreate`, `InteractionProfile.CreateSnapshot`).
- Зафиксировать дословный промпт масштабного рефакторинга в
  `ZooWorldPrototype/Logs/harness-test/codenav-scale/prompt.txt` по SPEC.
- Подготовить воспроизводимый способ режимов поверх `acp-bench.py`:
  скрипт/конфиги режимов, которые временно выставляют requiredPlugins и
  rider off в `.devin/` ZooWorld, добавляют `tools-codenav`/`ide-rider` по
  матрице SPEC и восстанавливают исходный `.devin/config.json` +
  `mcp_config.local.json`. `acp-bench.py --prompt-file` уже поддерживает
  фиксированный промпт; доработать драйвер минимум до настраиваемого timeout
  (30 минут на масштабную правку) или выбрать эквивалентный воспроизводимый
  драйвер и зафиксировать решение.
- Установить compile-verifier до прогонов: сначала проверить baseline
  `dotnet build` по filtered sln; отдельно решить регенерацию Unity project
  files после rename (настоящая регенерация или deterministic remap
  `<Compile Include>` по frozen mapping с добавлением `MovementTick.cs` в
  `ZooWorld.Runtime.csproj`), потому что исходные csproj держат старые пути.
  Verifier обязан сохранять копию всех `.csproj`/`.sln` перед
  remap/re-generation и восстанавливать pre-run baseline после compile —
  иначе следующий прогон получит project files от чужого rename. Если
  baseline инфраструктурно не работает, выбрать Rider/Unity build с точной
  командой и записать ограничение. Без воспроизводимого verifier задачу не
  закрывать DONE.
- Подготовить checker прогона: scan старых/новых идентификаторов, имена
  файлов, GUID `.meta` (для нового `MovementTick.cs.meta` — уникальность,
  не baseline equality), запрет изменений вне Assets, хеши ignored
  `.csproj`/`.sln` до verifier-регенерации и проверку build.
- AC: prompt, ground truth, режимы, shim, checker и verifier зафиксированы;
  smoke wrapper/rider проходят; исходное состояние ZooWorld восстановлено;
  в harness `audit.py validate` 0 errors.

### T02. Пилот масштабного прогона и заморозка протокола

- Выполнить один полный pilot в режиме `codenav` с frozen prompt. Pilot нужен
  для проверки драйвера, permission, rollback, events-парсинга и checker'а;
  он не является статистической репетицией.
- После сессии до отката:
  - сохранить events, `git status`/`git diff` и обязательный архив всех
    changed/untracked файлов `Assets` (одного patch недостаточно: untracked
    rename targets не попадают в `git diff`);
  - прогнать lexical/GUID/diff-scope checker;
  - выполнить compile-verifier;
  - разобрать events: был ли вызов `codenav_cli.py`, были ли ложные
    permission requests, видны ли grep/read/edit цепочки.
- Выполнить path-limited rollback строго по SPEC; проверить
  `git status --porcelain -- UnityProject/Assets` пустым и GUID/хэши
  вернувшимися к baseline.
- Если prompt/config/checker не менялись после пилота и прогон валиден,
  разрешается засчитать его как `codenav-1`; если что-то исправлялось —
  пометить pilot invalid и не смешивать с матрицей.
- Исправить только дефекты протокола/драйвера. Нельзя подгонять промпт под
  желаемое использование индекса после первых результатов.
- Заморозить протокол: prompt, режимы, checker, compile command, порядок
  серий. Все исправления пилота записать в workflow-log/артефакты.
- AC: rollback доказан; checker и events-парсер работают; frozen protocol
  лежит в `Logs/harness-test/codenav-scale/`; решение о зачёте pilot
  зафиксировано.

### T03. Основная матрица масштабного рефакторинга

- Core-матрица: `grep`/`codenav`/`rider` ×2 валидных прогона на режим.
  Прогоны только последовательные, порядок чередовать. Один опциональный
  `rider+codenav` — по условию SPEC.
- Перед каждым прогоном проверять чистоту `UnityProject/Assets`, baseline
  hash `.csproj`/`.sln` и отсутствие живого Unity Editor; выставлять конфиг
  режима и controlled PATH; после прогона сохранять events, метрики, полный
  archive changed/untracked файлов, checker output и build log; затем
  восстанавливать project files из снимка verifier'а и откатывать только
  Assets.
- Invalid run: session error/timeout, отсутствие Rider, сломанный driver,
  нарушение окружения. Такие прогоны не считать репетицией, но сохранить в
  артефактах с причиной.
- Correctness run: lexical scan + file/GUID/scope + compile по frozen
  verifier. EditMode-тесты Unity — минимум для одного корректного diff на
  режим, если стоимость приемлема; UNVERIFIED фиксировать явно.
- После каждого прогона восстанавливать исходный `.devin`-конфиг ZooWorld
  или сразу выставлять конфиг следующего режима; в конце матрицы вернуть
  исходный P-zoo.
- Заполнить машинную сводку runs: mode, label, wall, tokens, tool calls,
  grep/read counts, codenav/rider_nav calls, correctness, compile,
  permission requests, invalid reason.
- AC: есть по 2 валидных core-прогона на режим или зафиксированная причина,
  почему серия остановлена; `UnityProject/Assets` чист; исходный `.devin`
  ZooWorld восстановлен; все артефакты лежат в
  `Logs/harness-test/codenav-scale/`.

### T04. Отчёт и решение

- Создать `RESULTS.md` рядом с PLAN/SPEC: сводка матрицы, adoption,
  correctness/compile/GUID, токены/wall/tool calls, cold-start, версии,
  invalid runs, ссылки на prompt/ground truth/events/patches/build logs.
- Сравнить с критериями SPEC. Отдельно ответить на два вопроса:
  1. появилось ли adoption индекса на масштабной правке;
  2. если да, дал ли индекс измеримую пользу против grep и/или Rider.
- Проверить security-чеклист: MCP для codenav не регистрировался; rider MCP
  оставался off; destructive через wrapper не использовались; тестовые правки
  ZooWorld откачены; `.devin` ZooWorld восстановлен; нет side effects вне
  разрешённых shim/Logs.
- `python3 scripts/audit.py validate` — 0 errors; workflow-log; статус задач.
- Вывод и решение о merge `tools-codenav` — пользователь.
