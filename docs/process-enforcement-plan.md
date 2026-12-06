# План переработки Harness: от советов к enforceable process

Дата: 2026-12-06
Статус: активный план; базовый слой P0 уже реализован в `0.1.60`.

## Цель

Harness должен быть не набором советов агенту, а runtime-системой процесса:

- обязательный порядок определяется машинно, а не только текстом правил;
- project mutations не начинаются до восстановляемого состояния;
- read-only исследование и независимая проверка не пропускаются молча;
- любой незакрытый gate становится явным `pending` с причиной;
- Plan/Ask выполняют все действия Code mode, которые не изменяют проект;
- переполнение/компакция контекста не приводит к безмолвной потере состояния.

## Architectural invariant

Harness развивается как runtime enforcement system. Гибкость допустима в policy
layer, но не в отмене enforcement core.

Негибкий core:

- машинно читаемое состояние процесса;
- evidence-based gates;
- блокировка mutations/stop до выполнения обязательных этапов;
- явный `pending` вместо скрытого пропуска;
- независимое review без подмены self-review;
- regression tests на фактическое enforcement behavior.

Гибкий policy layer:

- классы задач, считающиеся нетривиальными;
- набор обязательных артефактов и subagent profiles;
- project-specific exceptions;
- explicit overrides пользователя (`без субагентов`, `quick answer`);
- строгость для prototype/production.

Нельзя делать гибким принцип «процесс можно пропустить молча»: это возвращает
Harness к набору советов.

## Принцип разделения ответственности

Harness может enforce'ить только то, что видит runtime CLI/Desktop: hooks,
permissions, файлы состояния, вызовы инструментов. Он не может сам расширить
список инструментов, который платформа отфильтровала в Plan/Ask. Поэтому план
разделяет работу на harness-controlled и platform-dependent части; второе не
выдаётся за решённое, пока нет поддержки в CLI/Desktop.

## P0 — реализованный минимум enforcing

Уже сделано в `0.1.60`:

1. В `process-story/AGENTS.md` добавлен always-on runtime contract:
   `story-loop` → `CHECKPOINT.md` + `.devin/stage-log.md` до mutation →
   `run_subagent` для разведки/архитектуры/реверса → independent review →
   workflow-log.
2. `UserPromptSubmit` классифицирует нетривиальные задачи и инжектирует
   обязательный порядок на каждый активный ход.
3. `PreToolUse` блокирует `edit/write` и очевидные shell mutations до свежих
   `CHECKPOINT.md` и `.devin/stage-log.md`.
4. `Stop` один раз блокирует молчаливое завершение с missing gates, затем
   требует явный pending-отчёт вместо бесконечного цикла.
5. `PreCompact` пишет минимальный аварийный checkpoint, если агент не успел
   сохранить полноценный.
6. Managed-блок `AGENTS.md` потребляющего проекта теперь содержит runtime
   contract и обновляется при `Devin → Update`, а не только при первой
   установке.

Ограничение P0: enforcement проверяет наличие и свежесть артефактов, но не их
семантическое качество; shell mutation detection эвристический.

## Целевая модель состояния

Ввести машиночитаемый state machine, а не разрозненные напоминания:

```text
inactive
  → classified
  → readiness-recorded
  → checkpointed
  → exploration-complete
  → implementation-complete
  → verification-complete
  → independent-review-complete
  → done | done-with-explicit-pending
```

Источники состояния:

- `.devin/process-state.json` — runtime state, prompt/session ids, required
  gates, evidence bits, переходы и timestamps;
- `CHECKPOINT.md` — человеко-читаемое восстановление сессии;
- `.devin/stage-log.md` — текущее состояние этапа и отложенные обязательства;
- `.devin/workflow-log.md` — фактическая история проверенных действий;
- `.devin/process-events.jsonl` — append-only журнал hook events для аудита.

Переходы должны записываться hooks, а не зависеть только от дисциплины модели.

## Mode matrix: требуемое поведение Plan/Ask

Целевое требование: Plan/Ask запускают и выполняют всё, что делает Code mode,
кроме изменений проекта.

| Действие | Plan/Ask target | Текущий статус | Владелец изменения |
|---|---|---|---|
| Чтение файлов/поиск | выполнять | поддержано | платформа/harness |
| Read-only shell checks/tests, если не пишут в проект | выполнять | частично зависит от permissions | платформа + harness policy |
| Web/research read-only | выполнять | поддерживается в новых версиях CLI | платформа |
| Read-only explore subagent | выполнять | в наблюдавшихся сессиях `run_subagent` фильтровался | platform-dependent |
| Reviewer subagent | выполнять, если он read-only | в Plan/Ask недоступен вместе с `run_subagent` | platform-dependent |
| Составление patch/plan без применения | выполнять | поддержано концептуально | harness |
| Project mutations | запрещены | корректно запрещены | платформа |
| Запись process-control artifacts | желательно разрешить точечно или выполнять через hook-side writer | сейчас зависит от платформенной фильтрации write tools | platform-dependent + harness |
| Финальный ответ | обязан включать gates/pending | enforce'ится частично Stop hook | harness |

Platform-dependent минимум, без которого требование не может быть выполнено
полностью:

1. Разрешить `run_subagent` в Plan/Ask для read-only профилей
   (`subagent_explore`, `process-verify:reviewer`, `plan-reviewer`), продолжая
   запрещать write-capable `subagent_general`.
2. Разрешить write operations только для allowlist process-control paths:
   `CHECKPOINT.md`, `.devin/stage-log.md`, `.devin/workflow-log.md`,
   `.devin/handoff-prompt.md`, `.devin/process-state.json`.
3. Либо предоставить hook-side API/конвенцию, через которую hooks могут
   атомарно записывать control-plane artifacts даже в read-only режиме без
   открытия общей записи в проект.

До реализации этих платформенных изменений Harness обязан не имитировать
выполнение: недоступные gates фиксируются `pending(plan-ask-tool-filtered)`.

## P1 — machine-readable artifacts и validators

1. Определить JSON/YAML schema для:
   - process state;
   - checkpoint frontmatter;
   - stage-log entry;
   - workflow-log entry.
2. Добавить `process-gate validate-artifacts`:
   - обязательные секции checkpoint;
   - наличие `Следующее действие`;
   - запрет пустых шаблонных строк;
   - pending нельзя скрывать;
   - workflow entry содержит дату, действие, проверку/либо explicit pending.
3. `PostToolUse` на запись процессных файлов валидирует содержимое и блокирует
   пустую формальную запись.
4. `Stop` проверяет не только mtime, но и валидность artifact.

Критерий приёмки: файл-пустышка не закрывает gate; в отчёте hook названо,
какое поле отсутствует.

## P2 — точная классификация задач и пользовательские override

Сейчас классификация regex-эвристическая. Цель:

1. Детерминированные правила для явных команд/режимов.
2. LLM prompt hook как classifier только для неоднозначных случаев, с
   записью решения и причины в `.devin/process-events.jsonl`.
3. Явные пользовательские override:
   - `без harness` — процесс выключен для prompt;
   - `без субагентов` — subagent gate не требуется;
   - `без ревью` — review gate не требуется;
   - `process:strict` — все gates обязательны;
   - `process:manual` — только напоминания, без blocking.
4. Override записывается в state и показывается в финальном отчёте.

Критерий приёмки: короткий вопрос не запускает процесс; архитектурный разбор
GDD/TDD запускает всегда; явный override воспроизводимо отключает только
названный gate.

## P3 — subagent orchestration и evidence

1. Routing matrix:
   - fanout exploration → `subagent_explore`;
   - architecture/design consistency → `plan-reviewer` или explore +
     reviewer;
   - implementation review → `reviewer`;
   - фактология/реверс → reviewer reverse mode.
2. Hook должен распознавать не только сам `run_subagent`, но и профиль из
   tool input; evidence bits разделяются на explore/reviewer/plan-reviewer.
3. Для background subagents `PostToolUse`/completion должно быть привязано к
   prompt/state, чтобы нельзя было засчитать старый запуск.
4. Добавить cost policy: один обязательный reviewer для нетривиального этапа,
   fanout ограничен разумным числом параллельных задач; пользователь может
   явно расширить.
5. Если subagent отключён настройкой `subagents_enabled=false` или org policy,
   gate не silently skip: `pending(subagents-disabled)`.

Критерий приёмки: self-review и unrelated subagent не закрывают review gate;
отчёт содержит профиль и verdict.

## P4 — compaction recovery и handoff

1. Полноценный checkpoint остаётся обязанностью агента: hook не знает его
   рассуждений.
2. `PreCompact` сохраняет аварийный минимум всегда, когда активен нетривиальный
   процесс; при наличии свежего checkpoint hook обновляет только event log.
3. `PostCompaction` обязан восстановить состояние из checkpoint/stage-log до
   продолжения любой работы.
4. `session-handoff` генерирует промт только после валидного checkpoint.
5. Повторные compaction events без нового checkpoint — предупреждение о
   degraded state и предложение handoff в новую сессию.

Критерий приёмки: после auto-compaction новая сессия может восстановить ветку,
HEAD, dirty files, исходный prompt, следующий шаг и pending без полного
перечитывания истории.

## P5 — enforcement безопасности и shell coverage

1. Расширить shell parser для очевидных mutations: redirection, `sed -i`,
   `perl -pi`, `tee`, `mv/cp/mkdir/touch/rm`, mutating git.
2. Не пытаться доказать произвольный shell: неизвестные write-capable команды
   в strict mode помечаются ask/block по project policy.
3. Оставить read-only команды свободными: `git status/diff/log/show`, тесты
   без записи в проект, search/read.
4. Не использовать hook enforcement как security boundary для вредоносного
   агента; это процессный gate, а не sandbox. Security boundary — permissions
   и OS sandbox.

Критерий приёмки: типичный обход `echo > file` блокируется до process
artifacts; read-only `git status 2>&1` не блокируется.

## P6 — regression tests Harness

Добавить harness-test сценарии:

1. Нетривиальная architecture задача в Code mode:
   - mutation до checkpoint блокируется;
   - после checkpoint/stage-log разрешается;
   - stop без reviewer блокируется один раз;
   - после reviewer и workflow-log stop проходит.
2. Та же задача в Plan mode:
   - project mutation не выполняется;
   - read-only исследование выполняется;
   - недоступные platform gates явно pending.
3. Компакция без checkpoint:
   - аварийный snapshot существует;
   - post-compaction восстановление начинается с него.
4. Trivial question:
   - process gate не активируется.
5. Explicit overrides:
   - `без harness` отключает gate;
   - `без субагентов` отключает только subagent requirement.

Метрики: число blocking events, false positives, false negatives, token cost,
время до done, количество silent pending (цель — ноль).

## P7 — rollout и миграция проектов

1. Версия `0.1.60` — baseline enforcing.
2. Обновление проекта: UPM re-resolve → `Devin → Update` → перезапуск сессии.
3. `Devin → Update` обновляет managed AGENTS block, не трогая проектные
   правила вне managed block.
4. Для существующих проектов миграция должна быть явной в changelog: strict
   hooks могут заблокировать привычный порядок правок.
5. Escape hatch документируется, но каждое использование видно в state/events.

## Не цели

- Harness не должен имитировать выполненное ревью без reviewer.
- Harness не должен записывать содержательный checkpoint вместо агента и
  выдавать его за полноценный.
- Harness не должен обходить org/user permissions или включать subagents,
  отключённые политикой.
- Harness не должен превращать Plan/Ask в скрытый write mode.

## Текущий следующий шаг

Реализовать P1: machine-readable schema и validators для checkpoint/stage-log/
workflow-log. Это закроет главный оставшийся обход P0 — формальное создание
пустых артефактов ради прохождения gate.
