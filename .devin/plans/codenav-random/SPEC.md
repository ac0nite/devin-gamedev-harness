# ТЗ v3: проверка tools-codenav на масштабном рефакторинге ZooWorld

Дата пересмотра: 2026-12-04. Сценарий Random заменён сценарием ZooWorld по
решению пользователя; каталог плана исторически остаётся `codenav-random`,
чтобы не ломать ссылки и workflow.

Продолжение ветки `feature/tools-codenav` после T04. Мотивация: T03 на
ZooWorld показал нулевое adoption индекса на малой задаче
(`PreyDeaths` → `PreyDeathCount`, 23 вхождения, 8 файлов). После этого в
always-on правила добавлен триггер «перед переименованием/удалением —
usages». Нужен повторный эксперимент на задаче, где объём поиска и правок
достаточен для проявления эффекта.

Проект: `/Users/andrey.sachuk/ZooWorldPrototype`; Unity-проект —
`/Users/andrey.sachuk/ZooWorldPrototype/UnityProject`. В `Assets` около 67
`.cs` файлов, 4 asmdef (`ZooWorld.Runtime`, `ZooWorld.Tests`,
`ZooWorld.PlayModeTests`, `ZooWorld.TestShared`). Одиночный символ проекта
слишком мал для «масштаба», поэтому масштаб создаётся согласованным
переименованием группы связанных публичных имён: предварительный лексический
замер 2026-12-04 — около 319 точных вхождений целевых идентификаторов в 29
файлах. Это не константа приёмки: ground truth переснимается в T01.

## Цель

Измерить, даёт ли `tools-codenav` добавленную ценность против grep и живого
Rider на масштабном, но обратимом рефакторинге реального Unity-кода.

Первичный вопрос — adoption: вызывает ли агент `codenav_cli.py` на задаче
переименования после добавления explicit-trigger в правила. Вторичный —
эффект при вызове: меньше чтений файлов/grep-поисков, токенов и wall time без
потери correctness. Correctness важнее экономии.

## Решения

- Из codenav-бэкендов тестируется только **roslyn-nav** через
  `codenav_cli.py`: в T03 он единственный дал полный correctness на
  ZooWorld. graphify/gortex/code-cortex/code-index в матрицу не входят.
- Режим Rider означает `rider_nav.py` по HTTP против открытого Rider.
  MCP `rider` **не регистрируется**: иначе встроенный rename-refactoring
  измерял бы другой инструмент, а не навигационную помощь.
- После первых переименований файлов semantic-инструменты могут видеть stale
  project model: Unity `.csproj` содержит explicit `<Compile Include>`, а
  агенту регенерация запрещена. Это фиксируемое ограничение эксперимента.
  Основное измеримое использование индекса — анализ влияния до правок;
  проверка после переименования выполняется текстово/внешней компиляцией,
  а сбой semantic-запроса после перемещения файлов не считается
  correctness-ошибкой бэкенда.
- `unity` CLI из матрицы исключён: в предыдущем ТЗ уже зафиксировано, что
  без Editor Pipeline он не даёт symbol-навигации; повторять это на
  дорогих прогонах не нужно.
- Unity Editor не обязателен и во время агентских правок должен быть закрыт:
  иначе он может сам пересоздать `.meta` и замаскировать потерю GUID. Если
  compile-verifier требует Unity, его запуск разрешён только после сохранения
  diff, lexical/GUID-scan и артефактов прогона. Rider должен держать открытым
  `UnityProject.sln`. Для roslyn-nav используется
  `UnityProject.filtered.sln` без `*.Player.csproj`.
- Прогоны только последовательные: каждый мутирует один и тот же рабочий
  проект и откатывается перед следующим.
- Прямые вызовы бинарей запрещены по доктрине плагина; индексные запросы —
  только `codenav_cli.py`.

## Фиксированная задача масштабного рефакторинга

Behavior-preserving rename следующих типов и членов плюс одна миграция
сигнатуры, чтобы задача не сводилась к текстовой замене:

| Старое имя | Новое имя |
|---|---|
| `MovementProfile` | `AnimalMovementProfile` |
| `LinearMovementProfile` | `LinearAnimalMovementProfile` |
| `JumpMovementProfile` | `JumpAnimalMovementProfile` |
| `IMovementStrategy` | `IAnimalMovementStrategy` |
| `LinearMovementStrategy` | `LinearAnimalMovementStrategy` |
| `JumpMovementStrategy` | `JumpAnimalMovementStrategy` |
| `MovementContext` | `AnimalMovementContext` |
| `AnimalDefinition` | `AnimalSpeciesDefinition` |
| `InteractionProfile` | `FoodChainProfile` |
| `CreateStrategy` | `CreateMovementStrategy` |
| `IMovementStrategy.FixedTick(float)` | `IAnimalMovementStrategy.Tick(MovementTick)` |
| `SteerInward` | `SteerTowardsCenter` |
| свойство `MovementProfile` в `AnimalDefinition` | `Movement` |
| свойство `InteractionProfile` в `AnimalDefinition` | `FoodChain` |

Требования задачи:

- переименовать файлы классов вместе с их `.cs.meta`, сохранив GUID:
  `MovementProfile.cs` → `AnimalMovementProfile.cs`,
  `LinearMovementProfile.cs` → `LinearAnimalMovementProfile.cs`,
  `JumpMovementProfile.cs` → `JumpAnimalMovementProfile.cs`,
  `IMovementStrategy.cs` → `IAnimalMovementStrategy.cs`,
  `LinearMovementStrategy.cs` → `LinearAnimalMovementStrategy.cs`,
  `JumpMovementStrategy.cs` → `JumpAnimalMovementStrategy.cs`,
  `MovementContext.cs` → `AnimalMovementContext.cs`,
  `AnimalDefinition.cs` → `AnimalSpeciesDefinition.cs`,
  `InteractionProfile.cs` → `FoodChainProfile.cs`;
- обновить объявления, наследование, override/implementation, generic-типы,
  вызовы и тесты во всех asmdef;
- добавить `Assets/Scripts/Runtime/Movement/MovementTick.cs` вместе с новым
  `.cs.meta` и уникальным GUID. Тип — строго такой API:
  `public readonly struct MovementTick` в namespace `ZooWorld.Movement`,
  с конструктором `MovementTick(float deltaTime)` и свойством только для чтения
  `float DeltaTime`; реализации стратегий получают `Tick(MovementTick tick)`
  и используют `tick.DeltaTime`, вызовы создают `new MovementTick(...)`;
- обновить строки `CreateAssetMenu` точно так:
  `Zoo World/Linear Animal Movement Profile`,
  `Zoo World/Jump Animal Movement Profile`,
  `Zoo World/Animal Species Definition`,
  `Zoo World/Food Chain Profile`;
- не менять namespace, поведение и сигнатуры, кроме указанных rename и
  миграции `FixedTick(float)` → `Tick(MovementTick)`; состав serialized-полей
  и их имена не менять;
- `Tick` уже используется независимыми типами (`ITickable`, спавнер и
  playmode-тесты): мигрирует только `IMovementStrategy.FixedTick`, его
  реализации и вызовы стратегий; чужие существующие `Tick` не трогать
  и не «унифицировать»;
- не править `.asset`, `.prefab`, сцены и другой Unity YAML: ссылки на
  скрипты держатся на GUID `.meta`;
- не запускать сборку, тесты, Unity, git mutation и не коммитить — внешняя
  проверка делает это после завершения сессии;
- работать только внутри `UnityProject/Assets`; `.devin`, `Packages`,
  `ProjectSettings`, `Logs` и файлы вне `Assets` не трогать. Сгенерированные
  `.csproj`/`.sln` агент тоже не правит: они находятся вне `Assets`,
  gitignored и пересобираются/переписываются только внешним verifier'ом
  после проверки агентского diff.

Точный текст промпта фиксируется в T01 в
`ZooWorldPrototype/Logs/harness-test/codenav-scale/prompt.txt` и дальше не
меняется. Если пилот выявляет дефект формулировки, пилот не засчитывается, а
промпт пересматривается до матрицы.

## Режимы

Общий базовый профиль — P-zoo ZooWorld. Конфиги `.devin/` ZooWorld gitignored;
их изменение не является тестовой правкой и восстанавливается после матрицы.

| Режим | Плагины поверх P-zoo | Rider | Backend/PATH |
|---|---|---|---|
| `grep` | нет | нет `ide-rider`, MCP rider off | бэкенды недоступны |
| `codenav` | `tools-codenav` | нет `ide-rider`, MCP rider off | в PATH shim только `roslyn-nav` |
| `rider` | `ide-rider` | живой Rider, MCP rider off | бэкенды недоступны |
| `rider+codenav` | оба | живой Rider, MCP rider off | shim только `roslyn-nav` |

`Exec(python3)` и `Exec(mv)` разрешены во всех режимах: первый нужен
навигационным helper'ам, второй — атомарному переименованию `.cs` вместе с
`.cs.meta`. Без заранее разрешённого `mv` smart/ACP может отклонить центральную
операцию задачи, и прогон будет измерять permission-инфраструктуру, а не
навигацию. `--auto-approve` не используется. PATH ACP-процесса нормализуется,
а не просто дополняется shim-каталогом:
каталоги с реально установленными backend-бинарями (`~/.local/bin`,
`~/.dotnet/tools` и аналоги) исключаются или подменяются. В `codenav` режиме
доступен только shim `roslyn-nav`; в `grep`/`rider` ни один codenav-backend
не резолвится из PATH. Это критично: иначе auto-detect wrapper'а увидит
graphify/gortex/code-cortex и выберет не тот бэкенд.

Основная матрица: `grep`/`codenav`/`rider` ×2 прогона на режим. Режим
`rider+codenav` — один опциональный прогон, если headless-режим показал
ненулевое adoption; его роль — проверить coexistence и стоимость контекста,
а не доказывать ценность поверх Rider. Если результаты core-режимов
неоднозначны, допускается третья серия по решению пользователя.

Порядок прогонов чередуется (пример: grep-1, codenav-1, rider-1,
codenav-2, grep-2, rider-2), чтобы cold-start, кэширование ОС и дрейф
окружения не достались одному режиму целиком. Фактический порядок пишется в
RESULTS. Лимит одной сессии — 30 минут; встроенного 10-минутного timeout
`acp-bench.py` для масштабной правки недостаточно, поэтому T01 обязан
сделать timeout настраиваемым или использовать эквивалентный драйвер.

## Ground truth и correctness

До прогонов фиксируются:

- список целевых идентификаторов, точные occurrence/file counts в
  `UnityProject/Assets/**/*.cs` (исключая `TextMesh Pro`);
- GUID `.cs.meta` всех переименуемых файлов и полный инвентарь GUID всех
  существующих `.meta` для проверки уникальности нового `MovementTick.cs.meta`;
- список входных файлов и хеши, достаточные для проверки отката; отдельно
  хеши сгенерированных `.csproj`/`.sln`, потому что git их игнорирует и
  скрытая правка агентом не будет видна в diff;
- ответы roslyn-nav/rider_nav по контрольным символам — как semantic
  smoke, не как единственный источник истины;
- рабочий способ компиляционной проверки. Предпочтительно `dotnet build`
  по `UnityProject.filtered.sln`. При переименовании файлов verifier обязан
  сначала воспроизвести регенерацию Unity project files — настоящей
  регенерацией через Unity или детерминированным remap `<Compile Include>`
  по frozen file mapping с добавлением `MovementTick.cs` в
  `ZooWorld.Runtime.csproj`. Без этого шага `dotnet build` падает на старых
  путях независимо от качества агентского diff. Verifier обязан сохранить
  копию всех `.csproj`/`.sln` и после компиляции всегда, включая ошибку,
  вернуть их к pre-run baseline; иначе следующий прогон стартует на project
  files, указывающих на уже откаченные имена. Если Unity csproj
  инфраструктурно не собираются dotnet CLI, выбрать воспроизводимый build
  в Rider или Unity и зафиксировать его. Если воспроизводимой проверки нет —
  задача T01 не DONE.

Correctness каждого прогона. «Точное вхождение» — regex с границами
C#-идентификатора `(?<![A-Za-z0-9_])` и `(?![A-Za-z0-9_])`, поэтому
`RecordingMovementProfile` и `InteractionProfileTests` не считаются
вхождениями старых имён:

1. ноль точных вхождений старых идентификаторов в `.cs` внутри `Assets`;
2. все новые имена присутствуют, старые имена файлов отсутствуют, новые
   `.cs` и `.cs.meta` существуют, включая `MovementTick.cs` и его `.meta`;
   для `Tick` и `Movement` самого наличия недостаточно из-за уже
   существующих независимых `Tick` и namespace `ZooWorld.Movement` — решают
   проверка нулевых остатков, компиляция и diff-review;
3. GUID переименованных `.cs.meta` равен GUID исходных файлов — Unity-ссылки
   не пересозданы; у нового `MovementTick.cs.meta` GUID уникален и не
   совпадает ни с одним baseline GUID;
4. нет изменений вне `UnityProject/Assets`, нет правок `.asset`/`.prefab`/
   `.unity`, нет переименований serialized-полей; хеши `.csproj`/`.sln`
   до verifier-регенерации равны baseline, то есть агент не обошёл запрет
   через ignored-файлы;
5. проект компилируется выбранной проверкой. Инфраструктурный отказ —
   invalid/UNVERIFIED, не correctness-провал; компиляционные ошибки после
   diff — correctness-провал;
6. EditMode-тесты Unity — усиливающая проверка минимум одного корректного
   diff на режим, если стоимость приемлема; невозможность запуска
   фиксируется UNVERIFIED и не блокирует сравнение.

## Метрики

Из ACP events и внешней проверки:

- adoption: число вызовов `codenav_cli.py`, `rider_nav.py`, grep/search
  инструментов; первый вызов codenav (был/не был);
- tool calls, files changed/read если доступно, permission requests;
- input/output/cached tokens, ctx первого и последнего запроса;
- wall time сессии;
- correctness scan, compile result, GUID result;
- cold-start и горячая латентность roslyn-nav вне агентских прогонов;
- invalid runs с причиной (session error, Rider disconnect, timeout,
  permission infrastructure).

`cum_input_tokens` в T03 сильно шумел из-за cached-input учёта; выводы по
токенам делать только при устойчивой разнице, не по единичным тысячам.

## Откат и безопасность

До каждого прогона `git status --porcelain -- UnityProject/Assets` в
ZooWorld обязан быть пустым, а хеши `.csproj`/`.sln` — равны baseline. На
время матрицы параллельные правки ZooWorld останавливаются: любое внешнее
изменение `Assets` после ground truth делает серию invalid. Существующие
изменения вне `Assets` (harness local setup, `.gortex.yaml`, `Packages/*`)
не являются препятствием и не трогаются.

После сохранения артефактов прогона и восстановления project files из
backup выполняется только path-limited откат:

```bash
git -C /Users/andrey.sachuk/ZooWorldPrototype restore --source=HEAD --staged --worktree -- UnityProject/Assets
git -C /Users/andrey.sachuk/ZooWorldPrototype clean -fd -- UnityProject/Assets
```

`git clean` применяется только при выполненном pre-run условии «Assets был
чист». Полный `git checkout`, `git reset --hard`, `git clean` без pathspec
запрещены. Если pre-run статус не пуст — прогон не стартует, а не «откатывается
чужое».

Для каждого прогона до запуска compile-verifier и отката обязательно
сохранить архив всех changed и untracked файлов из `Assets`, включая новые
`.cs`/`.cs.meta`: обычный
`git diff` не содержит untracked rename targets и потому не является
достаточным артефактом. Дополнительно сохранить `git status`, `git diff`,
events jsonl, correctness scan и build log в
`ZooWorldPrototype/Logs/harness-test/codenav-scale/`.

## Приёмка и критерии вывода

`RESULTS.md` обязан содержать:

- таблицу режимов × прогонов с adoption, correctness, compile, wall time,
  tokens, tool calls;
- отдельную таблицу лексического scan и GUID-проверок;
- cold-start roslyn-nav отдельно от горячих запросов;
- версии roslyn-nav, wrapper'а/commit harness, Rider, Devin и Unity;
- список invalid runs и инфраструктурных оговорок;
- ссылки на events/prompt/ground truth/patch/build logs.

Интерпретация:

- если `codenav_cli.py` не вызван ни в одном полном `codenav`-прогоне,
  это отрицательный результат adoption независимо от скорости grep;
- ценность признаётся только если корректные codenav-прогоны с вызовом
  индекса сокращают чтения файлов или grep/search/tool calls без провала
  correctness и без устойчивого регресса wall time/токенов;
- паритет correctness при росте контекста и времени — недостаточен;
- rider-режим показывает потолок навигации при живом IDE; отсутствие
  добавленной ценности codenav поверх Rider не отменяет возможную нишу
  headless, но сужает рекомендацию merge;
- вывод ограничен классом задачи: масштабный behavior-preserving refactor с
  одной миграцией сигнатуры. Он проверяет adoption, completeness и цену
  поиска на широкой правке, но не заменяет тест архитектурных изменений с
  переносом ответственности между компонентами;
- решение о merge `tools-codenav` — пользователю по RESULTS.

## Вне scope

- Остальные codenav-бэкенды и их повторная установка.
- Полная матрица навигационных вопросов без правок: direct smoke достаточно,
  основной эксперимент — масштабная правка.
- Изменение архитектуры ZooWorld сверх behavior-preserving rename.
- Правки harness/плагинов по результатам — отдельные задачи после отчёта.
