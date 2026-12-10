# План переработки Harness: от советов к enforceable process

Дата: 2026-12-06
Статус: активный план; приведён в соответствие с
`docs/required-harness-reworked.md` (REQ-01..08); базовый слой P0
реализован в `0.1.60`, P1 (machine-readable artifacts + validators +
events.jsonl) — 2026-12-07.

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

## Реестр verifiable-инвариантов

Каждое правило классифицируется (REQ-01):

- **verifiable** — выразимо детерминированным предикатом над tool_input,
  состоянием ФС, git-диффом или выходом команды. Такое правило не должно
  оставаться только текстом: оно обязано иметь гейт.
- **judgment** — требует оценки. Остаётся в rules/skills; advisory-статус
  фиксируется явно и не маскируется под обязательное.

Ведётся `docs/harness-invariants.md` — manifest всех verifiable-инвариантов.
Каждая запись — кортеж: условие, предикат проверки, уровень гейта, точка
исполнения (hook event / permission / CI / structural). Реестр — источник
истины для критериев приёмки; добавление verifiable-правила без записи в
реестре — ошибка процесса.

Обязательные элементы поведения, которые ни один hook не может проверить,
не считаются гейтами и регистрируются как judgment/advisory. Пример:
присутствие списка pending в финальном ответе — `Stop` получает только
`stop_hook_active`, текст ответа hook недоступен.

Scope инвариантов двойной:

- **product invariants** — процессные gates внутри потребляющих проектов
  (checkpoint до mutation, independent review, pending visibility);
- **repo invariants** — правила самого репозитория harness из корневого
  `AGENTS.md` (P9).

## Требования к любому блокирующему гейту

Применяется ко всем гейтам всех фаз (REQ-05, REQ-08):

- **actionable block**: reason содержит конкретное действие починки
  (команда, путь, пример). Блокировка без пути наружу запрещена — агент
  обязан иметь возможность сам довести состояние до зелёного.
- **fail-closed для критичных инвариантов**: дефолт платформы — non-2 exit,
  таймаут и нечитаемый вывод логируются и пропускают (fail-open). Гейт
  критичного инварианта обязан ловить собственные ошибки и маппить их в
  `decision: block` с reason «gate error, run X». Два случая, которые
  скрипт fail-closed сделать не может: таймаут платформы (убитый hook не
  вернёт block) — закрывается только дублем на уровне 5; и `|| true` в
  команде hook (превращает падение скрипта в exit 0) — запрещён в командах
  критичных гейтов. Список критичных — в реестре. Некритичные гейты могут
  fail-open, чтобы падение гейта не останавливало работу целиком.
- **идемпотентность**: повторный запуск на том же состоянии даёт тот же
  результат; гейт — чистая функция состояния ФС и входа hook.
- **timeout задан явно** на каждом hook. Ширина matcher — минимально
  достаточная для предиката; для anti-bypass перехвата (P6) — по покрытию
  каналов, а не по латентности.
- **наблюдаемость**: каждое срабатывание пишет событие в
  `.devin/process-events.jsonl` — иначе ложные срабатывания и частота
  нарушений невидимы.

## P0 — реализованный минимум enforcing

Уже сделано в `0.1.60`:

1. В `process-story/AGENTS.md` добавлен always-on runtime contract:
   `story-loop` → `CHECKPOINT.md` + `.devin/stage-log.md` до mutation →
   `run_subagent` для разведки/архитектуры/реверса → independent review →
   workflow-log.
2. `UserPromptSubmit` классифицирует нетривиальные задачи и инжектирует
   обязательный порядок на каждый активный ход.
3. `PreToolUse` блокирует `edit`/`write`/`apply_patch` и очевидные shell
   mutations (`exec`, `write_to_process`) до свежих `CHECKPOINT.md` и
   `.devin/stage-log.md`.
4. `Stop` один раз блокирует молчаливое завершение с missing gates, затем
   требует явный pending-отчёт вместо бесконечного цикла.
5. `PreCompact` пишет минимальный аварийный checkpoint, если агент не успел
   сохранить полноценный. Событие недокументировано, но **верифицировано
   2026-12-07** (реестр §B, devin v3000.16.16): с matcher `""` срабатывает
   на `/compact` при непустом диалоге — исходный matcher `manual|auto`
   совпасть не мог (`tool_name` у non-tool событий нет). Остаток:
   срабатывание на auto-compaction не проверено.
6. Managed-блок `AGENTS.md` потребляющего проекта теперь содержит runtime
   contract и обновляется при `Devin → Update`, а не только при первой
   установке.

Ограничения P0: enforcement проверяет наличие и свежесть артефактов, но не их
семантическое качество; shell mutation detection эвристический (расширение —
P6); MCP write-tools не перекрыты; `.devin/process-events.jsonl` пока не
пишется (требование наблюдаемости выполнено начиная с P1); state-файл гейта
доступен агенту на запись до введения deny в P9.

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
| Запись process-control artifacts | разрешить точечно write-allowlist; запись со стороны hooks уже работает в любом режиме (hooks — обычные процессы) | агентская запись зависит от платформенной фильтрации write tools | platform-dependent + harness |
| Финальный ответ | обязан включать gates/pending | advisory: одноразовый Stop-reminder; текст ответа hook не проверяет | harness |

Platform-dependent минимум, без которого требование не может быть выполнено
полностью:

1. Разрешить `run_subagent` в Plan/Ask для read-only профилей
   (`subagent_explore`, `process-verify:reviewer`, `plan-reviewer`), продолжая
   запрещать write-capable `subagent_general`.
2. Разрешить write operations только для allowlist process-control paths:
   `CHECKPOINT.md`, `.devin/stage-log.md`, `.devin/workflow-log.md`,
   `.devin/handoff-prompt.md`. State/events-файлы (`process-state.json`,
   `process-gate-state.json`, `process-events.jsonl`, `skill-activation.json`)
   в allowlist не входят: их пишут только hooks, агентской записи в них быть
   не должно — иначе гейт отключается одной правкой state (P9).

Отдельный hook-side API не нужен: hooks — обычные процессы и уже пишут
control-plane artifacts в любом режиме (так работает `process-gate.py`).
Платформенная зависимость остаётся только для agent-side записи.

До реализации этих платформенных изменений Harness обязан не имитировать
выполнение: недоступные gates фиксируются `pending(plan-ask-tool-filtered)`.

## P1 — machine-readable artifacts и validators

Статус: реализовано 2026-12-07. Схемы — `plugins/process-story/schemas/`
(применяются локальным subset-валидатором `_schema_errors` к
нормализованным артефактам и state); валидаторы и `validate-artifacts` —
`process-gate.py`; PostToolUse маркирует невалидный артефакт (запись не
откатывается, gate не закрывается); `artifact_problems` заменяет
mtime-проверку в `handle_pre`/`handle_stop`; exemption только по точным
repo-relative путям; `.devin/process-events.jsonl` пишется на каждый
вызов с uniform-полями; state machine — `.devin/process-state.json`
(монотонные переходы пишут hooks); evidence `run_subagent` отзывается
при ошибке в PostToolUse; команды critical hooks в `hooks.json`
fail-closed (падение/отсутствие скрипта → `decision: block`);
канарейки — `scripts/process-gate-selftest.py`. Мягкая миграция:
checkpoint без frontmatter — warning в events, не блок.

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
3. `PostToolUse` на запись процессных файлов валидирует содержимое и помечает
   невалидный artifact: сама запись постфактум не откатывается, но файл не
   закрывает gate — следующие mutations и `Stop` блокируются до исправления.
4. `Stop` проверяет не только mtime, но и валидность artifact.
5. `.devin/process-events.jsonl`: каждый вызов hook пишет событие — event,
   tool_name, session/prompt ids, decision, reason, matched invariant и
   fail-open error. Иначе требование наблюдаемости остаётся декларативным.

Критерий приёмки: файл-пустышка не закрывает gate; в отчёте hook названо,
какое поле отсутствует.

## P2 — skill activation enforcement

Статус: реализовано 2026-12-07. Роутер —
`plugins/process-story/hooks/skill-router.py` (режимы `session-scan`,
`route`, `check-paths`, `lint`); схема —
`schemas/skill-activation.schema.json`; wiring — `hooks.json`
(UserPromptSubmit вторым хуком, PreToolUse incl. `skill`) +
`session-start.sh`; канарейки — `scripts/skill-router-selftest.py`
(39 проверок). Platform-верифицировано на `/tmp/harness-stand`
(см. реестр). Отклонения: compressed-блок = frontmatter
`activation.guidance` (выбран и зафиксирован); `skill` invocation
наблюдаем — verified, не platform gap; роутер advisory (сбой → warning);
check-paths только PreToolUse (PostToolUse не нужен для injection).
Пилотный набор метаданных — 32 skills; остальные ~25 плагинов —
`class=reference` default + pending-задача в реестре.

Исходная задумка Harness: если skill включён и его условия совпали с задачей,
его знание должно быть применено. Сейчас включение плагина лишь делает skill
доступным: модель видит имя/description и вероятностно решает вызвать его.
Это activation gap. Цель фазы — гарантировать применение знания, не требуя
загружать все 95 skills целиком в каждый контекст.

### Activation invariant

Если skill включён и его activation conditions совпали, Harness обязан либо:

1. ввести критическое compressed guidance этого skill в контекст;
2. добиться full skill invocation;
3. явно записать, почему skill не применён.

Decorative invocation сам по себе не является целью. Enforcement гарантирует
применение знания и наличие evidence, а не формальный вызов.

### Классификация skills

Каждый skill получает activation class:

- `enforced` — обязателен при совпадении условий; silent skip запрещён;
- `routed` — активируется deterministic router'ом при совпадении project/task
  conditions;
- `manual` — вызывается только явно (`commit`, handoff, benchmark);
- `reference` — справочный материал по запросу;
- `dormant` — выключен по умолчанию и объясняет исключение.

### Declarative metadata

В frontmatter skills добавляется machine-readable блок, например:

```yaml
activation:
  class: routed
  priority: 80
  task_types: [implementation, refactor, networking]
  packages: [mirror]
  namespaces: [Mirror]
  path_patterns:
    - "Assets/**/Net/**/*.cs"
  symbols: [NetworkBehaviour, NetworkManager, SyncVar]
  conflicts: [lib-netcode]
  negative_triggers: [singleplayer-only]
```

Минимальный набор полей: `class`, `priority`, `task_types`, `packages`,
`path_patterns`, `symbols`, `conflicts`, `negative_triggers`. Description
остаётся человеко-читаемым fallback, но не единственным источником routing.

### Deterministic router

1. `SessionStart` сканирует проект: `Packages/manifest.json`,
   `Packages/packages-lock.json`, `.asmdef`, vendored directories, project
   config и типы файлов.
2. Router пишет `.devin/skill-activation.json`: активные routes, winners по
   conflicts, причины и отключённые alternatives.
3. `UserPromptSubmit` сопоставляет prompt, task type и project routes, затем
   инжектирует 1–3 compressed mandatory guidance blocks вместо всего skill.
4. `PreToolUse`/`PostToolUse` дополнительно смотрит реальные file paths и
   symbols, потому что пользователь может не называть библиотеку словами.
5. Для full knowledge агент обязан вызвать соответствующий skill; compressed
   guidance задаёт только обязательный минимум и ссылку на полный skill.

Пример BattleCity:

- vendored/used Mirror → Mirror/netcode routes имеют priority над generic
  Netcode;
- используется MemoryPack → MemoryPack имеет priority над MessagePack;
- найден VContainer в asmdef → VContainer route активен для composition/DI;
- `.uxml/.uss`/`UIDocument` → UI Toolkit routes;
- test assemblies/files → testing workflow routes.

### Conflict и priority resolution

Router обязан выбирать project-specific winner:

- фактическая зависимость сильнее theoretical alternative;
- project rule сильнее generic pattern;
- explicit user instruction сильнее всего;
- vendored implementation важнее описания библиотеки как опции;
- manual-only skill не может победить автоматически без явного вызова.

Невыбранная альтернатива при архитектурном выборе должна быть объяснена, а не
просто пропущена.

### Evidence и observability

`.devin/process-events.jsonl` должен фиксировать:

- совпавшие activation conditions;
- выбранный route/skill;
- compressed injection или full invocation;
- отклонённые alternatives и причину;
- evidence того, что рекомендация повлияла на diff/verification, либо explicit
  `not-applicable`.

Если платформа не даёт наблюдать сам факт skill invocation, Harness обязан
фиксировать это ограничение и enforce'ить observable outcome, а не подделывать
usage evidence.

### Критерии приёмки

- Prompt про Mirror networking в проекте с Mirror активирует Mirror routes и
  не выбирает generic Netcode как winner.
- Serialization prompt в проекте с MemoryPack активирует MemoryPack и
  объясняет неприменение MessagePack.
- Edit `.uxml` активирует UI Toolkit route даже без слов «UI Toolkit» в prompt.
- Manual-only skill не срабатывает без явной команды.
- Regression fixtures различают `skill not relevant`, `route matched`,
  `guidance injected`, `full skill invoked` и `platform telemetry unavailable`.

## P3 — точная классификация задач и пользовательские override

Статус 2026-12-07: реализовано в
`plugins/process-story/hooks/process-gate.py` (predicates —
`docs/harness-invariants.md`, P3-секция). Отклонение от пункта 2:
LLM-классификатор на промпте **не достижим платформенно** — verified:
prompt-hooks (`type:"prompt"`) исполняются и работают на `PreToolUse`,
но на `UserPromptSubmit` их вывод не имеет эффекта (block/pass=false/
add_context игнорируются, writeback в state/events отсутствует).
Реализовано deterministic-only: неоднозначные промты fail-closed
активируются с событием `classify-ambiguous` (выбор «лишний процесс
лучше пропущенного» зафиксирован в реестре).

Сейчас классификация regex-эвристическая. Цель:

1. Детерминированные правила для явных команд/режимов.
   **Сделано**: verdict-цепочка mutation-intent → question-strong →
   nontrivial → question-weak/short → ambiguous-fallback; правило
   срабатывания — `matched_rule` в events.
2. ~~LLM prompt hook как classifier только для неоднозначных случаев~~
   → platform gap (verified, см. выше): deterministic-only +
   событие `classify-ambiguous` с причиной.
3. Явные пользовательские override:
   - `без harness` — процесс выключен для prompt;
   - `без субагентов` — subagent gate не требуется;
   - `без ревью` — review gate не требуется;
   - `process:strict` — все gates обязательны;
   - `process:manual` — только напоминания, без blocking.
   **Сделано**: единый словарь `OVERRIDE_RES` (+ семантические
   opt-out «без лишних шагов/документов», «просто сделай»,
   «quick answer»); override-only промты мержатся в текущий state.
4. Override записывается в state и показывается в финальном отчёте.
   **Сделано**: `state.overrides`/`mode`/`disabled_gates`; summary в
   prompt-context, stop-reason и events (`overrides-applied`,
   `override-conflict`, `manual-warn`, `manual_pending`).
5. Overrides действуют только на process gates. Repo-инварианты
   (уровень 5: `.meta`-покрытие, запрет бампа версии, audit) и security
   boundaries не отключаются никаким override — это свойство репозитория,
   а не process policy. **Сделано**: hook-owned файлы и запись events
   блокируются даже в manual-режиме (канарейка в selftest).

Критерий приёмки: короткий вопрос не запускает процесс; архитектурный разбор
GDD/TDD запускает всегда; явный override воспроизводимо отключает только
названный gate.

## P4 — subagent orchestration и evidence

Статус: реализовано 2026-12-08. Различение профилей — `_subagent_kind`
точным матчем (`plugins/process-story/hooks/process-gate.py` :1277,
таблица `_PROFILE_KIND` :183); evidence — `evidence.calls[]` с привязкой
к задаче (session_id/prompt_id/task_epoch, `_call_bound` :1319); gates —
`EXPLORE_GATE_KINDS`/`REVIEW_GATE_KINDS` + `_gate_evidence` (:1333);
disabled-детект по реальной причине — `SUBAGENT_DISABLED_RE` (:205) →
`pending(subagents-disabled)`; fanout-limit advisory (`FANOUT_LIMIT` :200)
+ пользовательский override `fanout-extend` → `fanout_override`; поля —
`schemas/process-state.schema.json`. Канарейки —
`scripts/process-gate-selftest.py` (229 проверок). Предикаты и
платформенная верификация (реальный `run_subagent` с profile-различением,
background `launched`, «no API providers» — не транзиент) —
`docs/harness-invariants.md`, блоки «P4». Pending: `bg-completion` —
исход background-субагента hook'ами не наблюдается (residual).

1. Routing matrix:
   - fanout exploration → `subagent_explore`;
   - architecture/design consistency → `plan-reviewer` или explore +
     reviewer;
   - implementation review → `reviewer`;
   - фактология/реверс → reviewer reverse mode.
2. Hook распознаёт `run_subagent` точным матчем (`^run_subagent$`; подстрока
   `subagent` ошибочно засчитывала `read_subagent`) и читает профиль из поля
   `profile` tool input; evidence bits разделяются на
   explore/reviewer/plan-reviewer. Подстрока «review» в тексте задачи
   reviewer-gate не засчитывает — только профиль.
3. Для background subagents `PostToolUse`/completion должно быть привязано к
   prompt/state, чтобы нельзя было засчитать старый запуск.
4. Добавить cost policy: один обязательный reviewer для нетривиального этапа,
   fanout ограничен разумным числом параллельных задач; пользователь может
   явно расширить.
5. Если subagent отключён настройкой или org policy, gate не silently skip:
   `pending(subagents-disabled)`. Имя настройки (`subagents_enabled`) не
   подтверждено документацией — фактический ключ проверить при реализации;
   отключение детектируется по реальной причине отказа `run_subagent`.

Критерий приёмки: self-review и unrelated subagent не закрывают review gate;
отчёт содержит профиль и verdict.

## P5 — compaction recovery и handoff

Статус: реализовано 2026-12-08; recovery-зависимость от PostCompaction
снята 2026-12-10. Режимы `precompact`/`postcompact` —
`plugins/process-story/hooks/process-gate.py`, wiring `PreCompact`/
`PostCompaction`/`skill` в `plugins/process-story/hooks.json`, поля
`needs_restore`/`compaction_pending`/`compactions_since_checkpoint` —
`schemas/process-state.schema.json`. `needs_restore` ставится без
PostCompaction: `precompact` при записи emergency-snapshot помечает
`compaction_pending`, первый промт после компакции промоционирует маркер
(`_promote_compaction_pending`); PostCompaction — опциональный
ускоритель той же установки, его недоставка через ACP verified, но
enforcement на ней не стоит. Канарейки —
`scripts/process-gate-selftest.py` (блок 34 — путь без PostCompaction).
Предикаты и платформенная верификация (`/compact` на стенде, полный цикл
snapshot→needs_restore→carry→restored) — `docs/harness-invariants.md`,
раздел «Product invariants (P5)». Pending: `trigger=auto`
(автокомпакция) — не воспроизведена; отменённый /compact ставит
needs_restore на живом контексте — принято (restore идемпотентен).

1. Полноценный checkpoint остаётся обязанностью агента: hook не знает его
   рассуждений.
2. `PreCompact` сохраняет аварийный минимум всегда, когда активен нетривиальный
   процесс; при наличии свежего checkpoint hook обновляет только event log.
   Предварительно — эмпирическая верификация: событие недокументировано.
   Лог-хук с matcher `""` + реальная компакция. Если событие на целевой
   версии платформы не fire'ит, аварийный snapshot в момент компакции
   недостижим: fallback — обязательный checkpoint + восстановление в
   `PostCompaction`; platform gap фиксируется в реестре.
3. `PostCompaction` обязан восстановить состояние из checkpoint/stage-log до
   продолжения любой работы.
4. `session-handoff` генерирует промт только после валидного checkpoint.
5. Повторные compaction events без нового checkpoint — предупреждение о
   degraded state и предложение handoff в новую сессию.

Критерий приёмки: после auto-compaction новая сессия может восстановить ветку,
HEAD, dirty files, исходный prompt, следующий шаг и pending без полного
перечитывания истории.

## P6 — enforcement безопасности и shell coverage

Статус: реализовано 2026-12-08. Сегментный разбор shell в `exec_scan`
(`plugins/process-story/hooks/process-gate.py` :818): shlex-сплит,
снятие обёрток (`sudo`/`env -i`/`nice`/`timeout`/`xargs`/`VAR=x`),
`parse_git_invocation` с разбором global-флагов и read-only форм
(`clean -n`, `stash list`, `commit --dry-run`), basename-цели
`cp/mv → dir/`, деструктивные предки hook-owned, `apply_patch` и
`write_to_process` в matcher. Write без разрешимой цели (opaque,
экстракторы, `patch`, непарсящийся shell) → консервативная
project-mutation. Непрозрачные write-capable каналы → событие
`exec-unrecognized` (signature) + context-warning, не блок — отклонение
от п.4: block поменян на warn, чтобы не ломать легитимные пайплайны;
канал виден в `process-events.jsonl`. Матрица покрытия «канал ×
repo-gate × process-gate» и residuals — в
`docs/harness-invariants.md` (раздел P6); канарейки — блок 33
`scripts/process-gate-selftest.py` (307 проверок, зелёные).

1. Перекрыть все write-capable каналы, а не только `edit`/`write`/`exec`:
   `apply_patch` (пути извлекаются из patch-текста; patch только на
   process-файлы разрешён до артефактов) и `write_to_process` входят в
   matcher. `write_to_process` — частичное покрытие: hook видит текст каждого
   ввода, но не состояние уже открытой интерактивной сессии (`cat > f`,
   heredoc) — остаточный риск фиксируется в реестре вместе с MCP write-tools.
2. Расширить shell parser для очевидных mutations: redirection, `sed -i`,
   `perl -pi`, `tee`, `mv/cp/mkdir/touch/rm`, mutating git. Process-exemption
   — только когда все write-targetы команды — process artifacts; команда,
   смешивающая process и project файлы (`echo > CHECKPOINT.md; echo > src.txt`),
   трактуется как project mutation.
3. Git-вызовы парсятся, а не матчатся подстрокой: `git -C`, `git --no-pager`,
   `git -c k=v commit` обходят матч на `git commit`; commit-gate определяет
   подкоманду после global-флагов.
4. Не пытаться доказать произвольный shell: неизвестные write-capable команды
   в strict mode помечаются ask/block по project policy.
5. Оставить read-only команды свободными: `git status/diff/log/show`, тесты
   без записи в проект, search/read.
6. Не использовать hook enforcement как security boundary для вредоносного
   агента; это процессный gate, а не sandbox. Security boundary — permissions
   и OS sandbox.

Критерий приёмки: типичный обход `echo > file` блокируется до process
artifacts; read-only `git status 2>&1` не блокируется.

## P7 — regression tests Harness

Статус: реализовано 2026-12-09. CI — `harness-gate.yml` три selftest-job
(`gate-selftest`, `process-gate-selftest`, `skill-router-selftest`;
реальный прогон — `verified` 2026-12-10, `harness-gate #1`). Платформенный
раннер —
`scripts/platform-scenarios.py` (драйвер `devin acp`: `devin -p` не умеет
plan-режим и мульти-промпт в одной сессии), документация и поднятие стенда
— `docs/platform-scenarios.md` (`--init` создаёт фикстуру с нуля).
Первый прогон на `/tmp/harness-stand`: 5/5 сценариев pass — S1 полный
цикл до `done` (mutation-block 1, stop-block 1, reviewer evidence),
S2 plan → `done-with-explicit-pending` без мутаций, S4 classify off,
S5 оба override. Pending: `trigger=auto` (автокомпакция) не
воспроизведена; реальная доставка PostCompaction — строка-наблюдение,
не блокер (`needs_restore` ставится промоцией `compaction_pending` на
UserPromptSubmit, S3 проверяет `compaction-promoted`); метрики
false-positive/token-cost — не автоматизированы, снимаются ручным
прогоном при изменении гейтов.

Сценарии (спека — `docs/platform-scenarios.md`, таблица сценариев):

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

## P8 — rollout и миграция проектов

Статус 2026-12-10: **закрыт**. `v1.0.0` — baseline enforcing (major по
решению при P8): merge `harness-reworked` → `main` через PR #2
(`5765a06`), release-коммит `aba8620`, тег `v1.0.0` запушен.
Changelog `[1.0.0]` — BREAKING/поведение, overrides как escape hatch,
legacy-миграция. Явный `activation.class` во всех 95 skills (хвост P2).
Rollout verified на реальном UPM-проекте (sandbox: re-resolve →
`Devin → Update` → +process-story/process-verify → перезапуск → smoke —
полный цикл до `done`). Полевые замечания и остатки (branch protection
«Not enforced» на free-репо, lint-флажок activation, роутинг видит
только свой плагин в git-subdir) — реестр, раздел P8.

1. Версия `1.0.0` — baseline enforcing.
2. Обновление проекта: UPM re-resolve → `Devin → Update` → перезапуск сессии.
3. `Devin → Update` обновляет managed AGENTS block, не трогая проектные
   правила вне managed block.
4. Для существующих проектов миграция должна быть явной в changelog: strict
   hooks могут заблокировать привычный порядок правок.
5. Escape hatch документируется, но каждое использование видно в state/events.

## P9 — self-enforcement репозитория и защита гейтов

Предыдущие фазы покрывают enforcement внутри потребляющих проектов.
По REQ-02/REQ-06/REQ-07 инварианты самого репозитория и целостность
enforcement-механизмов — обязательная часть системы.

### Repo invariants → gates

Инварианты корневого `AGENTS.md` входят в реестр в первой итерации:

| Инвариант | Предикат | Гейт | Уровень |
|---|---|---|---|
| `.meta` для каждого нового файла, уникальный GUID | `audit.py validate` | Запись нового файла разрешена; `.meta` генерируется скриптом; до её появления следующие непроцессные mutations блокируются — порядок как у checkpoint-gate (блокировать создание файла из-за отсутствия `.meta` нельзя: `.meta` для несуществующего файла не создать, блокировка была бы недостижимой) | 2 + 5 |
| Запрет ручной правки/удаления `.meta` | удаление — orphan/missing в `audit.py validate`; правка — diff-предикат: `.meta` изменён при неизменном target-файле или нестабильный GUID (`audit.py` правку не детектирует) | `deny Write(**/*.meta)` на канале edit/write; exec-канал (`sed -i`) покрывает только дубль на уровне 5 | 3 + 5 |
| `audit.py validate` перед коммитом | exit 0 | `PreToolUse` на exec: git-вызов с подкомандой `commit` (парсинг по P6.3, не подстрока) запускает audit и блокирует при ошибках; `Stop` при незакоммиченных изменениях прогоняет audit — файл без `.meta`, оставшийся незакоммиченным, иначе не ловится до CI | 2 + 5 |
| Запрет бампа версии в рабочих ветках | diff поля `version` в `package.json` vs merge-base | `PreToolUse` на edit/write `package.json` — проверяет, что правка затрагивает поле `version` (не блокировать любые правки файла); дубль в commit-gate и CI: `sed -i` через exec минует tool-гейт | 2 + 5 |
| Трейлеры/подписи инструментов в сообщениях коммитов | regex на commit message | `PreToolUse` на `git commit` + CI-проверка message | 2 + 5 |

### Защита гейтов

Protected surface — не только исполнители гейтов, но и файлы, через которые
гейт отключается: `plugins/*/hooks.json`, `plugins/*/hooks/*`,
`.devin/hooks.v1.json`, `scripts/audit.py`, CI-манифесты, конфиги прав
`.devin/config.json` и `.devin/config.local.json` (там живут deny-правила)
и state/events-файлы гейта (`.devin/process-state.json`,
`.devin/process-gate-state.json`, `.devin/process-events.jsonl`,
`.devin/skill-activation.json`).

- `deny Write(...)` на весь protected surface в `.devin/config.json`
  репозитория и в managed-части устанавливаемого пакета — как
  вспомогательный слой, не как основной. Эмпирически (реестр §A,
  2026-12-07): deny держится только в `normal`-режиме, игнорируется
  auto-approve режимами (accept-edits/dangerous) и перебивается allow из
  `config.local.json` (local > project). Первичная защита — hook-блок
  `PreToolUse` (уровень 2): срабатывает во всех режимах, канарейкой
  подтверждён в `dangerous`. Deny остаётся дублём для normal-режима и
  кандидатом на org-level там, где org-конфигурация доступна.
  Hooks пишут state/events собственным процессом — Write-deny им не
  мешает. Легитимные изменения — только через PR с review;
- hooks/config, созданные после старта сессии, не применяются до
  перезапуска (discovery один раз в setup, реестр §A): канарейки гейтов
  проверяются в новой или headless-сессии, не в порождающей;
- CODEOWNERS/required reviewers на protected surface в репозитории;
- self-test в CI: pipeline запускает канареечные нарушения (коммит без
  `.meta`, прямая правка `.meta`, бамп версии в ветке) и падает, если
  гейт не сработал; отсутствие или отключение гейта = провал сборки;
- уровень 4 (OS sandbox) для инвариантов репозитория не достижим:
  edit/write-инструменты работают вне песочницы даже в Autonomous.
  Для exec-канала sandbox ограничивает запись, но не покрывает весь путь —
  опора на уровни 3 и 5;
- при включении существующих гейтов в список критичных их команды
  переводятся на fail-closed: `|| true` в текущих командах
  `plugins/process-story/hooks.json` (все P0-гейты) убирается — иначе
  падение скрипта превращается в молчаливый exit 0.

### Уровень 5 (граница репозитория)

Локальные hooks — не security boundary: агент с `exec` может обойти любой
tool-level гейт. Каждый критичный инвариант дублируется в CI:

- job `harness-audit`: `python3 scripts/audit.py validate` на каждый PR;
- job `gate-selftest`: канареечные нарушения против активных гейтов;
- локальный гейт и CI-проверка — один и тот же код (один скрипт, два
  места запуска), иначе контракты разъедутся;
- consuming projects: пакет поставляет рекомендованный CI-манифест как
  opt-in через `Devin → Update`; harness не может навязать CI проекту —
  отсутствие установленного CI-gate фиксируется явным
  `pending(ci-gate-not-installed)`, а не молчаливым пропуском.

## Не цели

- Harness не должен имитировать выполненное ревью без reviewer.
- Harness не должен записывать содержательный checkpoint вместо агента и
  выдавать его за полноценный.
- Harness не должен обходить org/user permissions или включать subagents,
  отключённые политикой.
- Harness не должен превращать Plan/Ask в скрытый write mode.

## Текущий следующий шаг

P1 закрыт (2026-12-07): содержательная валидация артефактов вместо mtime,
`process-events.jsonl`, state machine в `process-state.json`. P1
platform-верифицирован на стенде 2026-12-07 (requiredPlugins → hooks →
events/state, stop-block, pending-отчёт — см. реестр); остатки —
pre-block на распознанном канале (только script-level) и
control-plane файлы защищены только hook-блоком — deny/CI на стороне
consuming project не установлены.

P2 закрыт (2026-12-07): declarative activation metadata +
deterministic router (session-scan → `.devin/skill-activation.json`,
prompt route → top-3 compressed guidance, check-paths по реальным
путям/символам, детерминированный conflict resolution, 5 различимых
evidence-состояний; `skill` invocation наблюдаем — `full-invoked`
verified). Остатки P2: метаданные ~25 непилотных плагинов, предикат
«модель учла guidance» — только observable outcome.

P3 закрыт (2026-12-07): детерминированная verdict-цепочка с `matched_rule`
в events закрыла оба стенд-промаха («создай файл» → `mutation-intent`,
«никаких лишних шагов» → `override:no-harness`); единый словарь
`OVERRIDE_RES`, режимы `process:strict`/`process:manual`, merge
override-only промптов в текущую задачу, неоднозначные промты —
fail-closed с `classify-ambiguous`. LLM-классификатор не реализован —
prompt-hooks на `UserPromptSubmit` платформенно не имеют эффекта
(verified, см. реестр).

P4 закрыт (2026-12-08): evidence разделён по профилям точным матчем
(`explore`/`reviewer`/`plan_reviewer` — каждый вид закрывает только свой
gate, self-review и unrelated-субагент мимо), записи `calls[]` привязаны
к задаче (session/prompt/task_epoch — вызов из другой задачи/сессии не
засчитывается), отказ по disabled-сигнатуре → `pending(subagents-disabled)`
с реальной причиной (на стенде «no API providers» оказался стабильным
per-profile отказом, не транзиентом), fanout-лимит advisory +
пользовательское расширение, background → статус `launched` (response —
ack запуска, исход не наблюдается — residual). Платформенная верификация —
реестр. Следующие фазы — P6 (shell coverage), P7 (regression).

P7 закрыт (2026-12-09): оба product-selftest в CI-манифесте
(`process-gate-selftest`, `skill-router-selftest` рядом с `gate-selftest`;
прогон в CI — `verified` 2026-12-10, `harness-gate #1`) и платформенный
раннер
`scripts/platform-scenarios.py` — 5/5 сценариев pass на стенде
(`/tmp/harness-stand`, драйвер `devin acp`; S1 — полный цикл с
mutation-block и stop-block до `done`). Остаток: PostCompaction через
`/compact` в ACP не доставлен — наблюдение, не блокер (с 2026-12-10
recovery стоит на `compaction_pending` → промоция на UserPromptSubmit);
метрики из спеки (false-positive rate, token cost, время до done) —
не автоматизированы.

Параллельный workstream — P9: репо-инварианты и защита гейтов реализованы
(P9.1/P9.2: реестр, repo-gate.py, hooks.v1.json, CODEOWNERS, CI-манифест,
gate-selftest). Остаток — CI-diff версии (прогоны CI-jobs verified
2026-12-10 на push `harness-reworked`).

P8 закрыт (2026-12-10): merge в `main` (PR #2), `v1.0.0` — baseline
enforcing с тегом, changelog-миграция, явные `activation.class` во всех
skills, rollout verified на реальном UPM-проекте — полный enforcing-цикл
до `done` на установленной из UPM версии. Открытые pendings — реестр
(раздел P8): branch protection «Not enforced» на free-репо, lint-флажок
отсутствующего activation, роутинг только своего плагина в
git-subdir-установке, CI-diff версии.
