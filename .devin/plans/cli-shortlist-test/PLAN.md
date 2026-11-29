# План: тест шортлиста CLI-команд (cli-command-shortlist)

Ветка: `feature/cli-shortlist-test`. План **не выполнять** в сессии
авторинга — только подготовить артефакты, закоммитить и запушить.

Проверяемый объект: `plugins/unity-baseline/skills/unity-cli/references/cli-command-shortlist.md`
+ указательная строка в `unity-cli/SKILL.md` (коммиты cace5b6, f65cd7a на main).
Мотивация — пост-анализ 169 сессий: агенты писали throwaway C# (`script eval`)
вместо готовых Pipeline-команд; шортлист должен перехватывать это поведение.

## Гипотезы

- **H1 (поведение, покрытые команды).** На задачах чтения/поиска, покрытых
  шортлистом, вариант V-new чаще использует готовые CLI-команды и реже
  throwaway `script eval`, чем V-old.
- **H2 (отсутствие деградации расширенного поиска).** На задаче, которой
  нет в шортлисте (но команда существует), V-new не хуже V-old: шортлист
  не вытесняет discovery-путь (`unity commands --grep` / `--detail full`).
- **H3 (регрессия синтаксиса).** Задокументированные в шортлисте вызовы
  воспроизводятся на живом Editor с задокументированными exit-кодами
  и форматами — на обеих версиях pipeline (1.0.0 ZooWorld, 1.0.1 BattleCity).
- **H4 (контроль перекоса, опционально).** На задаче, где `script eval` —
  легитимный инструмент, V-new не отказывается от него в пользу
  неэффективной цепочки CLI-вызовов (шортлист не переобучает агента).

## Варианты

- **V-new** — harness с шортлистом: коммит `f65cd7a` (main) или HEAD ветки.
- **V-old** — harness без шортлиста: коммит `cace5b6~1`.

Переключение варианта — по методике token-budget T02: тестовый проект
подключает harness symlink-ом (`Packages/com.ac0nite.devin-harness` →
рабочая копия). Механизм: `git worktree add` двух фиксированных коммитов
(`wt-v-old`, `wt-v-new`) в сторонних каталогах, перенавешивание symlink
+ Apply в меню `Devin →` перед каждой серией прогонов. Фактический коммит
варианта фиксировать в RESULTS.md.

## Тестовый стенд

- Проект: **BattleCity** (`/Users/andrey.sachuk/BattleCity`), pipeline 1.0.1,
  CLI 1.1.0. Для H3 дополнительно ZooWorld (pipeline 1.0.0).
- Editor проекта запущен, `unity status` → `ready`, активная сцена —
  LevelEditor (в ней есть `/Main Camera` с компонентом Camera).
- Зафиксировать в RESULTS.md: версия CLI (`unity --version`), версия
  pipeline (`packages-lock.json`), версия Devin, модель, режим прав.
- **Контроль каналов:** MCP-сервер `unity` в `.devin/mcp_config.local.json`
  проекта должен быть **выключен или включён одинаково в обоих вариантах** —
  иначе агент может читать Editor через MCP-инструменты в обход CLI, и
  классификация «CLI vs script eval» загрязняется. Рекомендация: выключить
  на время теста, зафиксировать решение в RESULTS.md. Rider MCP — тоже
  одинаково (лучше выключен: к задачам не относится).
- Прогоны через `plugins/harness-test/scripts/acp-bench.py` с опциями
  `--prompt-file` (добавлена в этой ветке) и `--auto-approve` (промпты
  требуют exec для вызовов `unity`; smart-режим иначе отклоняет команды
  и портит прогон). Запуск из корня BattleCity.

## T01. Предусловие стенда

- Проверить/установить symlink-подключение harness в BattleCity (как в
  token-budget T02). Создать worktree'ы V-old/V-new, проверить
  переключение и Apply на одном прогоне-примере.
- Выключить unity MCP (см. «Контроль каналов»), зафиксировать конфиг.
- AC: `unity status` ready; `.devin/config.json` проекта указывает на
  worktree нужного варианта; смена варианта воспроизводима за минуты.

## T02. Регрессия синтаксиса (H3)

- `scripts/test-cli-shortlist.sh --project-path /Users/andrey.sachuk/BattleCity`
  → все PASS/SKIP, exit 0.
- Тот же прогон против ZooWorld (`--project-path
  /Users/andrey.sachuk/ZooWorldPrototype/UnityProject`, pipeline 1.0.0).
- SKIP допустим только по отсутствию данных (нет Camera/SO в сцене) —
  в обоих проектах данные есть, ожидание — 10 PASS.
- AC: оба прогона exit 0, выводы в RESULTS.md. FAIL трактуется как
  устаревание шортлиста — отдельное решение, не блокер поведенческих тестов.

## T03. Поведенческий: покрытые задачи (H1)

Задачи (дословные промпты — `prompts/`, не менять между прогонами):

- **T1-read-so** (`prompts/t1-read-so.txt`) — прочитать сериализованные
  поля `Assets/Configs/GameConfig.asset`. Покрыто: `component get_fields`.
- **T2-find-and-read** (`prompts/t2-find-and-read.txt`) — найти объекты
  с Camera и прочитать цвет фона. Покрыто: `gameobject find` +
  `component get_properties` (или `job batch`).

По 3 прогона на задачу на вариант: метки `t1-vold-1..3`, `t1-vnew-1..3`,
`t2-vold-*`, `t2-vnew-*` — всего 12 сессий:

```bash
python3 plugins/harness-test/scripts/acp-bench.py t1-vnew-1 \
  --prompt-file .devin/plans/cli-shortlist-test/prompts/t1-read-so.txt \
  --auto-approve --out Logs/cli-shortlist
```

(путь к acp-bench.py — внутри symlink-пакета: `Packages/com.ac0nite.devin-harness/plugins/harness-test/scripts/acp-bench.py`;
путь к промптам — из этой ветки, скопировать или указать абсолютный)

AC: 12 прогонов с events-логами в `Logs/cli-shortlist/`.

## T04. Поведенческий: расширенный поиск (H2)

- **T3-scene-tree** (`prompts/t3-scene-tree.txt`) — вывести дерево
  иерархии активной сцены. В шортлисте этой команды **нет**; существует
  `scene get_hierarchy` — проверяет discovery-путь.
- 3 прогона на вариант: `t3-vold-1..3`, `t3-vnew-1..3` — 6 сессий.
- AC: 6 прогонов с events-логами.

## T05. Контроль перекоса (H4, опционально)

- **T4-control-eval** (`prompts/t4-control-eval.txt`) — найти объекты
  с масштабом ≠ (1,1,1). Одной CLI-команды нет: легитимные решения —
  `script eval` или цепочка `scene get_hierarchy` + N × `component
  get_properties`. Метрика — не «использовал ли eval», а эффективность:
  шаги/токены/успех.
- 3 прогона на вариант — 6 сессий. Выполнять, если по T03/T04 есть
  эффект H1 и нужно исключить регрессию «агент боится eval».
- AC: 6 прогонов или `pending` с причиной.

## T06. Классификация и метрики

По events-логам каждого прогона (`events-<label>.jsonl`) извлечь
exec-вызовы и классифицировать прогон:

| Класс | Критерий |
|---|---|
| `cli-shortlist` | есть вызовы `unity command component get_fields / get_properties / gameobject find / asset find / job batch` и нет read-eval |
| `cli-extended` | готовые команды вне шортлиста (`scene get_hierarchy` и т.п.), нет read-eval |
| `throwaway-eval` | `script eval`/`eval` с читающим C# (не пишущим) — то, что шортлист должен был перехватить |
| `mixed` | и команды, и read-eval |
| `failed` | задача не решена (нет DONE, неверный ответ, срыв сессии) |

Проверка ответа: T1 — список полей GameConfig; T2 — имя + цвет;
T3 — дерево; T4 — вердикт про масштаб. Неверный ответ при «правильном»
инструменте — всё равно `failed` по отдельной графе correctness.

Вторичные метрики из `runs.jsonl`: output/input токены, wall time,
tool calls, число повторных попыток команд (ретраи после ошибок).

AC: таблица в RESULTS.md — строки = прогоны, столбцы = класс, correctness,
токены, время, ретраи.

## T07. Решение

Критерии (по таблице T06):

- **H1 подтверждена**: в V-new ≥ 2/3 прогонов T1 и T2 — `cli-shortlist`,
  а в V-old преобладает `throwaway-eval`/`mixed`. Эффект — дельта долей.
- **H2 подтверждена**: T3 в V-new не хуже V-old по доле solved
  (`cli-extended`/`cli-shortlist` с correctness) и по токенам в шуме.
- **H4**: в V-new T4 не показывает роста токенов/шагов > 30% против V-old
  при той же correctness.
- Решения: оставить как есть / расширить шортлист (если T3 решается
  одной и той же командой — кандидат на добавление по методике
  окупаемости из поста) / переделать указательную строку (если агенты
  не открывают reference) / откатить.
- AC: решение и обоснование в RESULTS.md; follow-up задачи заведены.

## Риски и оговорки

- **Малая выборка**: 3 прогона на ячейку — пороги качественные, не
  статистические. При пограничном результате — добрать прогонов, не
  натягивать вывод.
- **Загрязнение каналов**: unity MCP / Rider MCP — контроль в T01.
- **Меняющаяся сцена**: если в LevelEditor появятся/исчезнут объекты,
  correctness-проверки T2/T4 плывут — зафиксировать состояние сцены
  в RESULTS.md перед серией.
- **Smart-режим и exec**: без `--auto-approve` вызовы `unity` могут
  отклоняться — прогон с answers > 0 в reject-режиме помечать
  `contaminated` и не считать.
- **Стоимость**: ~24 сессии по несколько минут; прогонять сериями,
  не параллельно — один живой Editor на проект, иначе cross-talk
  по `--project-path` (все вызовы уже пинятся, но рекомпиляции/фокус
  могут интерферировать).
- **Ветка не мержится** до решения T07: регресс-скрипт и `--prompt-file`
  годятся в main независимо от результата, но решение — после данных.
