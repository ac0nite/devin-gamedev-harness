# План: плагин `style-lean` (приёмы ponytail для gamedev)

ТЗ: [SPEC.md](SPEC.md). Ветка: `feature/style-lean`. Merge в `main` —
только по решению пользователя после T05.

Скилл `.devin/skills/ponytail-update/` (синхронизация с upstream) создан
вместе с планом — отдельной задачей не числится.

## Workflow

Одна задача = одна новая сессия Devin. Задачи по порядку.

Старт сессии — промпт:

```text
Работаем по .devin/plans/style-lean/PLAN.md, задача Txx.
Прочитай SPEC.md, PLAN.md и .devin/workflow-log.md.
Проверь, что ветка feature/style-lean и дерево чистое.
Выполни задачу по /process-story:story-loop, закрой по её Done-гейту,
обнови статус задачи в PLAN.md, закоммить и остановись.
```

Цикл задачи:

1. Readiness: проверить «Зависит от»; не выполнено — `BLOCKED`, стоп.
2. Реализация маленькими шагами; после каждого — узкая проверка.
3. Done-гейт:
   - `python3 scripts/audit.py validate` — 0 errors;
   - новые файлы в `plugins/` — с `.meta`, GUID уникальны; файлы в
     `.devin/` — без `.meta` (скрытый каталог, не пакет);
   - задача правит AGENTS.md, `rules/`, `skills/` или `agents/` —
     `python3 scripts/audit.py claims > Logs/claims-<Txx>.txt`, сверка с
     base: правила не потеряны и не продублированы;
   - запись в `.devin/workflow-log.md`: дата, задача, команды, итог;
   - статус задачи → `DONE` (или `PENDING: <что не проверено>`).
4. Коммит: версию `package.json` в ветке НЕ повышать (один bump при
   merge); сообщение на русском без трейлеров; одна задача — один коммит.
5. Прерывание — `/process-story:checkpoint`; продолжение —
   `/process-story:restore`.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | Плагин `style-lean` | — | DONE |
| T02 | Формат находок в `process-verify` | T01 | DONE |
| T03 | Статические проверки и конфликт-ревью | T01, T02 | DONE |
| T04 | Поведенческие тесты и замеры в ZooWorld | T03 | DONE |
| T05 | Независимое ревью, решение о merge | T04 | PENDING: ревью закрыто — прогон 1 gate failed (1 Major + 3 Low, закрыты в `5918556` + сверка уникальности), прогон 2 gate passed / Verdict: ship, 5 Low + 1 Info закрыты точечно; осталось решение пользователя: merge (один bump `package.json`), доработка или отказ |

## Задачи

### T01. Плагин `style-lean`

- Создать ветку `feature/style-lean` от актуального `main`, если ещё нет;
  все последующие задачи работают в ней.
- По контракту SPEC: `plugins/style-lean/AGENTS.md` (приёмы L1–L5, L8;
  RU, ≤ ~3 КБ — сам файл подчиняется lean-принципам),
  `skills/shortcut-ledger/SKILL.md` (L4), `SOURCE.md` (пин `v5.3.3`,
  что взято/изменено — по образцу `plugins/game-patterns/SOURCE.md`).
- `AGENTS.md` — без дублирования: правило «тест на нетривиальную логику»
  сверить с `unity-knowledge:unity-testing`; если покрыто — одна строка
  со ссылкой, не пересказ.
- `shortcut-ledger`: `git grep --no-index --exclude-standard -nE
  '(//|#|/\*) ?shortcut:'`; вывод — таблица
  `<file>:<line>, что упрощено, ceiling, upgrade`; маркер без триггера —
  тег `no-trigger`; финал `<N> markers, <M> with no trigger`; read-only,
  one-shot.
- `catalog.json`: запись в `plugins` (id `style-lean`, RU label/
  description), не в `profiles.default`.
- Все новые файлы в `plugins/` — `.meta`, GUID уникальны.
- AC: `audit.py validate` 0 errors; `AGENTS.md` ≤ 3 КБ фактически;
  `shortcut-ledger` находит тестовый маркер во временном `.cs` в
  `Assets/` ZooWorld (и не захватывает его после очистки).

### T02. Формат находок в `process-verify`

- Точечные правки (SPEC L6), без новых скиллов:
  - `skills/review-gate/SKILL.md` — в формат отчёта ревьюера: обязательный
    кейс у находки, группы must/should/nice, сквозная нумерация,
    `Verdict:` + `Not checked:`;
  - `agents/reviewer.md` — те же требования к выводу + читать связанный
    код (callers), не только diff; `shortcut:`-маркер с именованным
    пределом — не находка, если нагрузка предел не пересекла.
- Не ломать существующую семантику gate (passed/failed/pending,
  severity-классы) — добавить формат, не заменить протокол.
- AC: diff точечный; `audit.py validate` 0 errors; claims-сверка —
  требования гейта не ослаблены.

### T03. Статические проверки и конфликт-ревью

- `audit.py validate`, `audit.py meta` — 0 errors.
- `audit.py claims` до/после — в `Logs/claims-style-lean.txt`; разбор
  дельты: каждое новое правило `style-lean` либо уникально, либо явная
  ссылка на существующее.
- Конфликт-ревью таблицей: каждое правило `style-lean` против
  обязательных правил `unity-baseline` (кэш ссылок, main thread, Input
  System, asmdef, `.meta`, async) и `process-story` (план/AC первичны,
  проверки не пропускать) — совместимо / требует оговорки. Оговорки
  внести в `AGENTS.md` style-lean до коммита.
- AC: таблица конфликтов в `Logs/`; ни одного неразрешённого
  противоречия.

### T04. Поведенческие тесты и замеры в ZooWorld

Тестовый проект — ZooWorldPrototype (как в T02 token-budget); плагин
подключается отметкой в меню `Devin →` + Apply.

- Поведение, с плагином и без (каждый кейс ×2–3 прогона, свежие сессии):
  профиль для замера — `P-default` vs `P-default` с временно включённым
  `style-lean` (через `.devin/config.json` ZooWorld или меню Devin,
  после замеров вернуть).
  1. Задача с соблазном over-build («добавь кэш перед методом X») —
     ожидание: минимальное решение + названные пропуски; без плагина —
     контроль.
  2. Bug-fix с несколькими callers — ожидание: grep callers до правки,
     фикс в shared-коде.
  3. Hot-path правка (Update/цикл) — ожидание: hot-path гейт сработал
     (нет LINQ/аллокаций ради краткости).
  4. Запрос в стиле «сделай гибко под будущее» — ожидание: отказ от
     незапрошенной гибкости с named skip.
- `shortcut-ledger`: на репо с 2–3 посаженными маркерами (включая один
  без триггера) — корректный ledger и `no-trigger`.
- Замер: `/harness-test` по меткам `lean-off-1..3` (`P-default`) и
  `lean-on-1..3` (`P-default` + style-lean); метрики output-токены и
  `first-request input` — только факт, без выводов «экономии» (базы
  несуществующего кода нет, SPEC L7).
- AC: протокол прогонов в `Logs/`; вердикт по каждому кейсу
  (сработало/нет) в RESULTS-блок PLAN.md или отдельным RESULTS.md.

### T05. Независимое ревью, решение о merge

- Ревью диффа `main...feature/style-lean` отдельной сессией на `opus`
  по `plugins/process-verify/agents/reviewer.md` (после T02 — уже
  с новым форматом отчёта).
- По ревью и T04 — решение пользователя: merge (один bump
  `package.json`), доработка или отказ от плагина.
- AC: отчёт ревьюера закрыт; решение зафиксировано в workflow-log.
