# RESULTS: тест tools-codenav на масштабном рефакторинге ZooWorld

Дата: 2026-12-04. ТЗ: [SPEC.md](SPEC.md) v3. План: [PLAN.md](PLAN.md).
Ветка harness: `feature/tools-codenav`. Проект:
`/Users/andrey.sachuk/ZooWorldPrototype`, Unity-проект
`UnityProject/` (~67 `.cs`, 4 asmdef).

Задача прогонов: frozen prompt `prompt.txt` — 14 rename
(12 типов/членов + 2 свойства), миграция сигнатуры
`FixedTick(float)` → `Tick(MovementTick)`, 9 обязательных rename
файлов вместе с `.cs.meta`, новый `MovementTick.cs` с уникальным GUID.
Ground truth: 319 точных вхождений 12 старых идентификаторов в 29 файлах.

## Сводная матрица

Порядок прогонов (последовательно, с чередованием):
codenav-1 (pilot T02) → grep-1 → rider-1 → codenav-2 →
grep-2 (попытка invalid) → grep-2 → rider-2 (попытка invalid) → rider-2.

| Прогон | Режим | wall, с | tool calls | exec/search/read/edit | codenav_cli | rider_nav | perm | input tok | output tok | cached in |
|---|---|---|---|---|---|---|---|---|---|---|
| codenav-1 | codenav | 206 | 61 | 9/4/42/6 | 0 | 0 | 2 | 142 889 | 15 692 | 1 813 504 |
| codenav-2 | codenav | 416 | 136 | 7/8/34/85 | 0 | 0 | 3 | 169 334 | 42 682 | 3 595 200 |
| grep-1 | grep | 571 | 146 | 23/3/33/87 | 0 | 0 | 5 | 121 523 | 44 953 | 5 875 840 |
| grep-2 | grep | 497 | 146 | 29/3/8/106 | 0 | 0 | 3 | 104 120 | 38 680 | 4 054 656 |
| rider-1 | rider | 469 | 169 | 8/8/33/119 | 0 | 0 | 3 | 142 790 | 49 089 | 2 918 656 |
| rider-2 | rider | 553 | 134 | 9/13/27/85 | 0 | 0 | 3 | 122 221 | 37 287 | 4 581 952 |

Все прогоны завершились `stop_reason=end_turn`, сессии удалены.
`codenav_cli`/`rider_nav` — фактические exec-вызовы по rawInput
(упоминания в `available_commands`/`plugins_activated` не считаются).
Плагины подтверждены в events: `tools-codenav` активирован в обоих
codenav-прогонах, `ide-rider` — в обоих rider-прогонах.

## Correctness: lexical scan и GUID

По каждому валидному прогону checker (`runs/<label>/checker.json`):

| Проверка | codenav-1 | codenav-2 | grep-1 | grep-2 | rider-1 | rider-2 |
|---|---|---|---|---|---|---|
| Точные вхождения старых имён | 0 | 0 | 0 | 0 | 0 | 0 |
| Новые идентификаторы (15), всего вхождений | 428 | 428 | 428 | 428 | 428 | 428 |
| Пропущенные новые имена | нет | нет | нет | нет | нет | нет |
| GUID 9 rename `.cs.meta` = baseline | да | да | да | да | да | да |
| `MovementTick.cs` + meta, GUID уникален, не в baseline | да | да | да | да | да | да |
| Scope (нет правок вне Assets, нет `.asset`/`.prefab`/`.unity`) | 0 наруш. | 0 наруш. | 0 наруш. | 0 наруш. | 0 наруш. | 0 наруш. |
| Хеши `.csproj`/`.sln` = baseline до verifier | да | да | да | да | да | да |
| checker_rc | 0 | 0 | 0 | 0 | 0 | 0 |
| compile (frozen verifier) | rc=0 | rc=0 | rc=0 | rc=0 | rc=0 | rc=1* |

\* rider-2: агент переименовал 3 тестовых файла сверх обязательных 9
(`InteractionProfileTests`→`FoodChainProfileTests`,
`MovementStrategyTests`→`AnimalMovementStrategyTests`,
`RecordingMovementProfile`→`RecordingAnimalMovementProfile`); frozen
remap verifier'а покрывает только обязательные rename → CS2001. Post-hoc
диагностика полным remap (9+3+`MovementTick`): `dotnet build` rc=0 —
diff компиляционно консистентен, провал — граница приближения verifier'а.
Записанный результат не менялся. См. `runs/rider-2/DIAGNOSTIC.md`,
`runs/rider-2/diagnostic-full-remap-build.log`.

Compile-метод: backup `.csproj`/`.sln` → deterministic remap
`<Compile Include>` + `MovementTick.cs` →
`dotnet build UnityProject.filtered.sln --no-restore -v:minimal` →
всегда restore project files. Baseline build rc=0 зафиксирован в T01.

EditMode-тесты Unity: **UNVERIFIED** — Unity Editor не запускался ни в
одном прогоне (SPEC допускает фиксацию UNVERIFIED).

## Латентность roslyn-nav (вне агентских прогонов)

`codenav_cli.py --backend roslyn-nav --project UnityProject`
(`roslyn-latency.json`):

- cold-start после `dotnet build-server shutdown`: **2.575 с**
  (`symbol AnimalDefinition`, rc=0, точный ответ).
- горячие запросы `usages MovementContext.TryCreate` ×3:
  **3.52 / 3.58 / 3.56 с** (totalUsages=12, rc=0).

## Версии

- Devin CLI/Desktop: 3000.16.16 (37875ab7ce1e)
- roslyn-nav: 3.0.0 (commit 4461b98), .NET SDK 10.0.404
- Rider: 2026.3.0.1 (`UnityProject.sln` открыт во время rider-прогонов)
- Unity: 6000.6.2f1 (Editor закрыт во время прогонов)
- harness: `feature/tools-codenav`, код драйвера/протокола — коммит T02
  `bbbd61f`; артефакты T03 — `9a9893f`
- драйвер: `plugins/harness-test/scripts/zooworld-scale.py` +
  `acp-bench.py --prompt-file --timeout 1800 --no-scratch`,
  permission `reject_once`, без `--auto-approve`

## Invalid runs

| Прогон | Причина | Артефакты |
|---|---|---|
| grep-2, попытка 1 | ACP stream `connection_retry` → `stopReason=cancelled` на ~100 с — инфра-обрыв сессии | `runs/grep-2-invalid-conn-cancelled/` |
| rider-2, попытка 1 | pre-run check `rider-not-live`: `symbol AnimalDefinition` total=0 — модель Rider в ресинхронизации после rollback; через ~1 мин восстановилась (symbol 1, usages 80) | `runs/rider-2-invalid-rider-stale-model/` |

## Инфраструктурные оговорки

- `grep_reminder`-хук плагина в roslyn-nav-режиме структурно нем:
  probe — `('roslyn-nav', lambda p: False)`. Ограничение зафиксировано
  в протоколе до матрицы; правка после результатов была бы подгонкой
  под adoption.
- Permission requests во всех прогонах — auto-`reject_once` на
  `Exec(rg|uuidgen|cat|wc|xargs|perl)`; агенты обходились
  search/read/edit-инструментами и разрешёнными `Exec(python3)`/`Exec(mv)`.
  Навигационные helper'ы (`codenav_cli.py`, `rider_nav.py`) агенты
  не пытались вызвать ни разу — отказов на них не было.
- `files_changed` в runs.jsonl занижен: `mv`-rename не считается write;
  источник — archive/checker.
- `cum_cached_input_tokens` шумный и по модам не сопоставим детально;
  выводы по токенам только по input/output.

## Ответы на вопросы SPEC

### 1. Появилось ли adoption индекса на масштабной правке?

**Нет.** `codenav_cli.py` — 0 вызовов в обоих валидных codenav-прогонах
при активированном плагине, explicit-trigger в always-on правилах,
разрешённом `Exec(python3)` и доступном shim `roslyn-nav`. Поведение
идентично малой задаче T03 (`PreyDeaths`, 23 вхождения): масштаб до
319 вхождений/29 файлов/14 rename + миграция сигнатуры adoption не
пробудил. Агент в обоих codenav-прогонах выбрал find + grep-tool +
mass-read + python/perl bulk replace + `mv`.

Симметрично `rider_nav.py` — 0 вызовов в обоих rider-прогонах: агент
решил задачу текстовыми инструментами и при живом Rider.

По критерию SPEC это **отрицательный результат adoption**
независимо от скорости прогонов.

### 2. Дал ли индекс измеримую пользу против grep/Rider?

**Не измеримо** — индекс не вызывался, поэтому дифференциальной пользы
приписать ему нельзя. Факты для контекста:

- grep-режим — полный correctness за 571/497 с: текстовая стратегия
  уже достаточна для этого класса задачи.
- codenav-1 (206 с) быстрее остальных, но при 0 вызовов индекса это
  не объяснимо инструментом: вероятная причина — агент раньше перешёл
  к bulk replace после mass-read (42 read, 6 edit). При n=2 и
  разбросе 206–571 с вывод о скорости режима не делается.
- Живой Rider не использовался как навигационный инструмент ни разу:
  потолок IDE-навигации на этой задаче не измерен — задача решалась
  без него.

Опциональный `rider+codenav` не запускался: условие SPEC (ненулевое
adoption в core) не выполнено.

## Security-чеклист

- MCP для codenav не регистрировался: `mcp_config.local.json` ZooWorld
  содержит только `unity`; rider-сервер удалён, `mcp__rider__*` в deny
  во всех режимах; `.devin` ZooWorld восстановлен байт-в-байт к
  `config-baseline/` (diff — идентично).
- Destructive-команды через wrapper не использовались: scan всех
  events-*.jsonl — ни `rm -rf`, `git reset`, `git clean`, `git checkout`,
  `dotnet build`, `unity` в exec-вызовах агентов; все permission
  requests — reject_once.
- Тестовые правки ZooWorld откачены:
  `git status --porcelain -- UnityProject/Assets` пуст;
  35 tracked-файлов вне Assets — sha256 = `repo-status-baseline.json`;
  git status = baseline-записи (manifest/packages-lock `M`,
  `.gortex.yaml`, `com.ac0nite.devin-harness` — исходные, не тронуты).
- `.csproj`/`.sln` восстановлены verifier'ом к baseline-хешам после
  каждой сборки.
- Side effects только в разрешённых местах:
  `Logs/harness-test/codenav-scale/` (артефакты, shims), backup-копии
  project files внутри `runs/<label>/project-files-backup`.

## Ссылки на артефакты

Корень артефактов:
`/Users/andrey.sachuk/ZooWorldPrototype/Logs/harness-test/codenav-scale/`

- frozen prompt: `prompt.txt`; протокол: `PROTOCOL.md`; режимы:
  `modes.json`; ground truth: `lexical-baseline-{old,new}.json`,
  `guid-baseline.json`, `project-files-baseline.json`,
  `repo-status-baseline.json`, `config-baseline/`
- сводка прогонов: `runs-summary.json`
- на прогон в `runs/<label>/`: `events-<label>.jsonl`,
  `git-status.txt`, `git-diff-assets.patch`, `git-diff-assets.stat`,
  `assets-changed-untracked.tar.gz` + `assets-archive-manifest.json`,
  `checker.json`, `compile-verifier.json`, `dotnet-build.log`,
  `acp-driver.log`, `run-summary.json`, `pre-run-check.json`
- латентность бэкенда: `roslyn-latency.json`; baseline-сборка:
  `baseline-dotnet-build.log`

## Ограничение вывода

Класс задачи: масштабный behavior-preserving rename с одной миграцией
сигнатуры на реальном Unity-коде. Результат проверяет adoption и цену
поиска на широкой правке; он не измеряет архитектурные изменения с
переносом ответственности и не экстраполируется на бэкенды кроме
roslyn-nav.
