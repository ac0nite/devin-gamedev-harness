# ТЗ v2: проверка tools-codenav на реальном большом Unity-проекте (Random)

Продолжение ветки `feature/tools-codenav` после T04. Мотивация: T03 на
ZooWorldPrototype показал, что индекс не был вызван ни в одном прогоне —
выборка слишком мала (23 вхождения). Нужен больший проект и матрица с
живым Rider. Проект: `/Users/andrey.sachuk/random/Random` (Unity,
179 csproj в корне, `Random.sln`, Assets ~12 ГБ, git-репозиторий с
чистым деревом).

## Цель

Измерить, даёт ли индекс добавленную ценность против grep на реальном
проекте: навигационные запросы (этап A) и одна задача-правка (этап B).
Базовые линии: grep, `rider_nav.py` (живой Rider), `unity` CLI.

## Решения (подтверждены пользователем 2026-12-04)

- Матрица: **grep / roslyn-nav через `codenav_cli.py` / `rider_nav.py` /
  `unity` CLI**. Только roslyn-nav из codenav-бэкендов — единственный с
  полным correctness в T03; остальные не setup'ятся.
- Два этапа: навигационные запросы без правок кода, затем одна
  задача-правка.
- Rider открывается на `Random.sln`; Unity Editor **не** поднимается.
- Индексные запросы — только через `codenav_cli.py` (доктрина плагина:
  прямые вызовы бинарей запрещены — выбор `.sln`, truncation,
  destructive-whitelist живут в wrapper'е).

## Подготовка (side effects на реальном проекте)

1. `Random.filtered.sln` = `grep -v '\.Player\.csproj' Random.sln >
   Random.filtered.sln` — без него roslyn-nav отклонит стоковый sln
   (дубли display-имён `*.Player.csproj`). Сам отказ — фиксируемый факт.
2. `.devin/config.json` в Random: `requiredPlugins` с `tools-codenav`
   и `ide-rider`, allow `Exec(python3)`/`Exec(grep)`. MCP `rider` **не**
   регистрируется — `rider_nav.py` ходит в Rider по HTTP напрямую
   (плагин dormant-by-default), endpoint находится самим скриптом
   (`mcp_config*`/`mcpServer.xml`/default `127.0.0.1:64482`).
3. Открыть `Random.sln` в Rider (179 проектов — длительное открытие);
   `rider_nav.py --project <Random> usages <символ> --count` — smoke.
4. PATH-shim: в PATH сессий только `roslyn-nav` из бэкендов —
   auto-detect не подхватит лишнего.
5. Проверить acp-bench на чужом проекте: драйвер писался под
   `UnityProject/.devin/config.json` ZooWorld — для Random может
   потребоваться адаптация; при невозможности — fallback на ручные
   ACP/Devin-сессии в каталоге Random.

## Этап A — навигационные запросы

- 10–12 фиксированных вопросов: `usages`/`callers`/`symbol`/`signature`/
  `overview` по реальным символам Random; включить cross-asmdef, generic
  и перегруженный (qualified-имя) случаи.
- Символы и ground truth фиксируются до прогонов: roslyn-nav (filtered
  sln) + grep-спотчеки; ответы rider_nav сверяются с тем же truth.
- Режимы (отдельные сессии, одинаковый промпт на вопрос):
  `grep` / `codenav` / `rider` / `rider+codenav` / `unity-cli`.
- Метрики: tool calls, прочитанные файлы, токены (in/out, ctx
  first/last), wall time на запрос (серия со stdev), correctness
  ответа против ground truth, **cold-start roslyn-nav на 179 проектах
  отдельно** (не усреднять с горячими запросами).

## Этап B — одна задача-правка

- Фиксированная задача: rename/refactor по символу с известным
  usage-набором из этапа A (или добавление малого класса с usages —
  выбрать по обратимости).
- Те же режимы и метрики + correctness: 0 остатков старого имени,
  компиляция не сломана (`dotnet build` по filtered sln или сборка в
  Rider).
- Откат: `git checkout`/`git clean` по затронутым файлам; дерево до
  теста чистое — это проверяется перед стартом.
- Проверка сборки после правки: build в открытом Rider (дорого на 179
  проектах — один раз); `dotnet build` filtered sln как дешёвая
  альтернатива, но Unity csproj может не собраться dotnet CLI —
  инфраструктурный отказ фиксируется UNVERIFIED, не correctness-провал.

## Ожидаемые оговорки (фиксируются, не как провал)

- `unity` CLI без Editor для symbol-навигации бесполезен by design
  (`status`/`command` требуют Pipeline-сервер): ожидаемый результат —
  «unity cli ≈ grep для кода», его ниша (ресурсы/сцены) тестом не
  покрывается. Сам факт фиксируется.
- Первый запрос roslyn-nav может быть очень долгим (загрузка
  workspace 179 проектов) — cold-start метрика.
- `rider_nav.py` зависит от того, что Rider держит `Random.sln`;
  разрыв соединения — invalid run, перезапуск.

## Приёмка

- Отчёт `RESULTS.md` в плане: таблица режимов × метрик по этапам A и B,
  correctness-таблица, cold-start отдельно, версии (roslyn-nav package
  3.0.0, commit 4461b98; Rider; Devin).
- Вывод по критериям: индекс добавляет ценность, если сокращает
  чтения/grep-вызовы без регресса токенов/wall time и без провала
  correctness; решение о merge `tools-codenav` — пользователю по
  результатам (T03-вердикт «не готовить» может быть пересмотрен).
- Security-чеклист как в T03: MCP не регистрируется для бэкендов,
  destructive через wrapper отклонены, тестовая правка откачена,
  `.devin/`-конфиг Random задокументирован (gitignored или оставлен
  осознанно).

## Вне scope

- Остальные codenav-бэкенды (gortex/code-cortex/graphify/code-index) —
  не setup'ятся; их статус остаётся по T03.
- Индексация документации Unity API и ресурсов — приложение PLAN.md
  tools-codenav, отдельная ветка.
- Правки harness/плагинов по итогам — отдельные задачи.
