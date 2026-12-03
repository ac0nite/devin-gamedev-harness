# RESULTS — T03: гейты бэкендов + A/B-матрица

Дата: 2026-12-03/04. Тестовый проект: `/Users/andrey.sachuk/ZooWorldPrototype`
(Unity 6000.6.2f1, живой Editor; `.sln` — `UnityProject/UnityProject.sln`,
32 проекта, asmdef-границы Runtime/Tests/PlayModeTests/TestShared,
VContainer через `GameLifetimeScope`).

## Установленные версии (пины T02)

| Бэкенд | Версия | Провенанс |
|---|---|---|
| gortex | v0.64.12+824fbf7 | release asset `gortex_darwin_arm64.tar.gz`, SHA256 сверен с `checksums.txt` ✅; cosign `.sig`/`.pem` в релизе есть, cosign на машине нет |
| code-cortex-mcp | 0.24.0 | release asset, SHA256 сверен ✅; sigstore `.bundle` есть, cosign нет |
| graphify-csharp | 0.2.2 (`Graphify.CSharp`, net10.0) | NuGet `dotnet tool install --global` |
| roslyn-nav | commit `4461b98` → package **3.0.0** (не 2.0.3 — SKILL.md T02 устарел по номеру пакета) | clone+`dotnet pack`; `RoslynNavigator.3.0.0.nupkg` SHA256 `9f39f3a4…f099` |
| code-index | commit `cc2ffd9` → `CodeIndex.Cli.0.1.0` | clone+`dotnet pack`; `CodeIndex.Cli.0.1.0.nupkg` SHA256 `52f38fa4…80f8` |

Окружение: .NET SDK **10.0.404** установлен `dotnet-install.sh --channel 10.0`
в `~/.dotnet` (на машине был только .NET 8). Три dotnet-tool связаны
симлинками в `~/.local/bin`; для `code-index`/`roslyn-nav` (Roslyn
MSBuildLocator) нужен `DOTNET_ROOT=$HOME/.dotnet` или `~/.dotnet` в PATH —
иначе «No .NET SDKs were found».

## Гейты допуска

### gortex — PASS

- `daemon start --detach` + `track .`; `.gortex.yaml` в корне репо —
  только `exclude` (шаблон + дубли с префиксом `UnityProject/`, т.к.
  репо-root ≠ Unity root) и `semantic.enabled: false`.
- LSP-enrichment отключён: по процессам — только `gortex daemon`,
  semantic-слой/LSP-router не подняты (механизм верифицирован в T02 по
  docs v0.64.12 + `internal/config`).
- Read-only: destructive-вызовы через wrapper отклонены до exec
  (`change`, `delete_project`, `manage_adr`, `write`, `edit`, `delete`,
  `track`, `refresh` → `kind: destructive`, rc 2). Механизма
  read-only-режима на стороне бэкенда не найдено (`gortex call`
  экспонирует домены `change`/`edit`/`refactor`) — **принятый риск**:
  сдерживает wrapper whitelist + запрет прямых вызовов в AGENTS.md.
- Индекс: 82 файла / 1528 nodes / 13822 edges; build+analysis ~1–2 мин.

### code-cortex — FAIL (quality gate)

- Индекс за 0.27 c (`index_repository --mode fast`), freshness-поля есть
  (`index.indexed_at`, `file_modified_after_index`).
- `inspect_symbol`/`trace_path` callers находят только прямые
  ctor-call-рёбра (`cs_ctor`): `AnimalFactory` → 1 caller
  (`GameLifetimeScope.Configure`), реально ~34. `GameLifetimeScope` → 0
  (реально 18), `PreyDeaths` → 0 (реально 22), `AnimalSpawner.Tick` → 0,
  `MovementProfile`/`RecordingMovementProfile` → 0. Generic-метод
  `InvokeSafely<T>` → 2/2 корректно — единственное попадание.
- Property-usages, `Resolve<T>`/`AddComponent<T>` generic-аргументы,
  interface dispatch — не покрываются. Для ниши «usages символа»
  бэкенд неюзабелен → выбывает. В A/B-матрицу включён для полноты;
  агент его не вызывал (см. «Ключевой факт» ниже).

### graphify-csharp — PASS с оговорками

- MSBuild/.NET 10 SDK успешно оценивает все 32 Unity-сгенерированных
  проекта (warnings: Mono MSBuild отсутствует → .NET Core SDK fallback;
  «ссылка на проект без метаданных» — нефатально).
- `query symbols` — compiler-resolved с file/line.
- **Но `query usages` неполон**: по type-узлу возвращает только
  `references`-рёбра и только из Runtime-сборки — `AnimalFactory` 7 vs 34,
  `PreyDeaths` 7 vs 22, `GameLifetimeScope` 0; ссылки из
  `ZooWorld.Tests`/`ZooWorld.PlayModeTests` отсутствуют. Method-level
  работает (`InvokeSafely` 2/2, `CreateStrategy` overrides+calls).
- Cold query = полный пересбор MSBuild **~54 c/запрос** (n=3,
  stdev 2.1 c); `watch`-сессия не поднималась (по политике — только по
  явному решению).

### roslyn-nav — PASS с оговоркой

- Стоковый `UnityProject.sln` **отклонён**: «The solution file has two
  projects named "Unity.Collections"» — Unity генерирует `.Player`-
  варианты с теми же display-именами.
- Workaround: фильтрованный `.sln` без `*.Player.csproj`
  (`UnityProject/UnityProject.filtered.sln`, оставлен в проекте,
  gitignored). На нём `find-usages` — compiler-grade: `GameLifetimeScope`
  18/18, `AnimalFactory` 34, `PreyDeaths` 22, `InvokeSafely` 2 —
  совпадает с grep ground truth. ~4.2 c/запрос (n=5, stdev 0.34).
- Неоднозначные имена требуют qualified (`CreateStrategy` → 0;
  `MovementProfile.CreateStrategy` → 2 call-site + overrides отдельно).

### code-index — FAIL (гейт)

- `code-index build` на `UnityProject.sln` и на одиночный
  `ZooWorld.Runtime.csproj` → `InvalidOperationException`:
  MSBuildWorkspace не может загрузить Unity non-SDK csproj
  («ссылка на проект без соответствующей ссылки на метаданные» →
  fatal). Артефакт не создан. Выбывает.

## Correctness-контроль (usages; truth = roslyn-nav + grep)

| Символ | Truth | gortex | code-cortex | graphify | roslyn-nav |
|---|---|---|---|---|---|
| `GameLifetimeScope` (class) | 18 | 18 ✅ | 0 ❌ | 0 ❌ | 18 ✅ |
| `AnimalFactory` (class) | 34 | 34 ✅ | 1 ❌ | 7 ⚠️ только Runtime | 34 ✅ |
| `PreyDeaths` (property) | 22 | 1 ❌ | 0 ❌ | 7 ⚠️ только Runtime | 22 ✅ |
| `InvokeSafely<T>` (generic) | 2 | 2 ✅ | 2 ✅ | 2 ✅ | 2 ✅ |
| `CreateStrategy` (method) | 2 calls + 3 overrides | 1 ⚠️ | n/a | 0 ❌ | 2 calls ✅ (+3 overrides отдельно) |

Итог: roslyn-nav — полный correctness; gortex — корректен для
type/method-ссылок, но теряет property-reads (1/22) и часть
virtual-dispatch; graphify —FN по тестовым сборкам; code-cortex —
глубокие FN.

## Freshness / trust-сигналы

- gortex: per-edge `confidence_label`/`origin`/`tier`, `usage_summary`;
  явного stale/pending маркера в `find_usages` не видно
  (`fetched_at` узлов не заполнен).
- code-cortex: `index.indexed_at` + `file_modified_after_index` —
  явные.
- graphify: `snapshot` generations + `scope.operation_complete=false`
  на каждом cold-запросе (честный флаг неполноты).
- roslyn-nav: живой парс каждого запроса — свежесть по построению.

## A/B `/harness-test` (acp-bench, smart mode, SWE-2 High)

Фиксированная задача во всех прогонах: переименовать `PreyDeaths` →
`PreyDeathCount` (объявление + все использования, включая тесты;
23 вхождения, 8 файлов, 3 asmdef). Промпт — `/tmp/t03-prompt.txt`,
одинаковый. Режимы: `grep` = P-zoo без tools-codenav и без
backend-бинарей в PATH; `<backend>` = P-zoo + tools-codenav +
`Exec(python3)` allow, в PATH только бинарь этого бэкенда
(shim-каталоги; остальные `installed:false` → auto-detect выбирает
его). Конфиг ZooWorld после прогонов возвращён в P-zoo.

| Прогон | Wall | Tool calls | Files | in tok | out tok | ctx last | ctx first | Верно |
|---|---|---|---|---|---|---|---|---|
| grep-1 | 24s | 11 | 8 | 30 958 | 1 392 | 32 017 | 27 827 | ✅ 0 `PreyDeaths` |
| grep-2 | 27s | 13 | 8 | 3 840 | 2 398 | 33 129 | 27 827 | ✅ |
| gortex-1 | 32s | 19 | 8 | 49 435 | 3 143 | 57 340 | 28 925 | ✅ |
| gortex-2 | 17s | 11 | 8 | 2 784 | 1 393 | 32 721 | 28 925 | ✅ |
| code-cortex-1 | 25s | 19 | 8 | 36 782 | 2 163 | 56 100 | 28 925 | ✅ |
| code-cortex-2 | 18s | 12 | 8 | 5 774 | 1 662 | 35 864 | 28 925 | ✅ |
| graphify-1 | 48s | 19 | 8 | 56 398 | 2 195 | 56 108 | 28 928 | ✅ |
| graphify-2 | 22s | 20 | 8 | 10 378 | 2 525 | 41 188 | 28 925 | ✅ |
| roslyn-nav-1 | 53s | 23 | 8 | 61 312 | 3 432 | 60 961 | 28 928 | ✅ |
| roslyn-nav-2 | 29s | 21 | 8 | 16 912 | 2 919 | 48 115 | 28 925 | ✅ |

**Ключевой факт: во всех 10 прогонах агент выполнил задачу через
grep/search + read + edit и ни разу не вызвал `codenav_cli.py`**
(проверено по `events-*.jsonl`: ноль execute-вызовов wrapper'а;
скиллы codenav были в `available_commands`, но не триггерились —
задача edit-формы, не navigation-вопрос). Индекс добавил ~1 100 токенов
к первому запросу (27 827 → 28 925), измеренной пользы — ноль.
`cum_input_tokens` между прогонами сильно шумит (2.7k–61k,
cached-input учёт) — сравнивать серии осторожно.

Слепые зоны: `AnimalSpawner.Tick` — 0 usages в roslyn-nav, но метод
вызывается VContainer через `ITickable` — живое подтверждение правила
«0 usages ≠ мёртвый код». UnityEvent-подписок в сценах/префабах
проекта нет (`m_Calls: []`) — этот конкретный кейс N/A.

## Security-чеклист

- MCP не зарегистрирован нигде: `.devin/mcp_config.local.json` —
  только `unity`; `plugin.json` без `mcpServers`; `install.sh`/
  `init`/`install` бэкендов не запускались (code-cortex `install.sh`
  проигнорирован).
- `.gortex.yaml` — только `exclude` + `semantic.enabled: false`.
- Destructive через wrapper отклонены (проба выше).
- SHA256/провенанс — в таблице версий.
- Ложные warning хука: в ACP-событиях не наблюдаемы (хуки в
  `devin acp` не фиксируются в jsonl); ручные кейсы — T02.

## CLI vs MCP полнота

- gortex: `call` — generic MCP escape hatch → вся поверхность
  достижима (compact-имена работают, проверено живьём).
- code-cortex: `cli <tool>` покрывает все 15 MCP-инструментов.
- graphify-csharp: CLI — основной интерфейс; bounded JSON pages;
  `watch` — отдельный foreground-режим, не использовался.
- roslyn-nav: CLI-only по дизайну; `dotnet *`-мутации отрезаны
  wrapper'ом.
- code-index: CLI primary; MCP опционален, проигнорирован.

## Вывод

По критериям PLAN merge **не готовить**: на фиксированной
навигационно-правочной задаче индекс не был использован агентом ни в
одном режиме — чтения файлов и grep-вызовы не сократились, контекст
вырос на ~1 100 токенов. Correctness бэкендов сам по себе неоднороден:
полный только у roslyn-nav (с обязательной дедупликацией `.sln`),
gortex частичен (property-reads), graphify — FN по тестовым сборкам +
~54 c/cold query, code-cortex и code-index не прошли гейты.

Ограничение вывода: задача мала (23 вхождения); на больших проектах
агент может чаще доставать индекс — это не измерено. Решение о
merge/scope — за пользователем по этому отчёту.

Инцидент T03: шаблон `references/gortex.yaml.unity` был перезаписан
живым Unity Editor — суффикс `.unity` внутри пакета импортируется как
сцена и сериализуется. Шаблон переименован в `gortex.yaml.txt`
(.meta перенесён с GUID, ссылка в SKILL.md обновлена с пометкой).

## Логи и артефакты

- `Logs/harness-test/events-t03-*.jsonl`, `runs.jsonl` — ACP-события и
  метрики всех прогонов.
- `/tmp/t03-queries/*.json|time` — correctness/usages-ответы бэкендов
  (точные вызовы wrapper'а); `/tmp/t03-latency/usages.txt` — серии
  wall time.
- В ZooWorld оставлены: `.gortex.yaml`, `UnityProject.filtered.sln`
  (gitignored, workaround для roslyn-nav — при регенерации `.sln`
  пересоздать), индексы gortex (untracked); gortex daemon остановлен
  после прогонов; `.devin/config.json` возвращён в P-zoo.
- Одноразовые файлы прогонов (`/tmp/t03-*`) скопированы в
  `ZooWorldPrototype/Logs/harness-test/t03-artifacts/` — /tmp
  очищается, там их не найти.
