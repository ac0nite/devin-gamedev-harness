# План: reference design `token-economizer`

ТЗ: [SPEC.md](SPEC.md). Ветка: `feature/token-economizer`. Merge в `main` —
только по решению пользователя после T07. Ветка создана от `main`; полный
порт microsoft/TokenEconomizer не выполняется.

## Workflow

Одна задача = одна новая сессия Devin. Задачи по порядку.

Старт сессии — промпт:

```text
Работаем по .devin/plans/token-economizer/PLAN.md, задача Txx.
Прочитай SPEC.md, PLAN.md и .devin/workflow-log.md.
Проверь, что ветка feature/token-economizer и дерево не содержит чужих
несохранённых изменений, которые можно случайно закоммитить.
Выполни задачу по /process-story:story-loop, закрой по её Done-гейту,
обнови статус задачи в PLAN.md, закоммить и остановись.
```

Цикл задачи:

1. Readiness: проверить «Зависит от»; не выполнено — `BLOCKED`, стоп.
2. Реализация маленькими шагами; после каждого — узкая проверка.
3. Done-гейт:
   - `python3 scripts/audit.py validate` — 0 errors;
   - новые файлы в `plugins/` — с `.meta`, GUID уникальны; файлы в
     `.devin/` — без `.meta` (скрытый каталог, не Unity package);
   - задача правит AGENTS.md, `rules/`, `skills/` или `agents/` —
     `python3 scripts/audit.py claims > Logs/claims-token-economizer-<Txx>.txt`,
     сверка: правила не потеряны и не продублированы;
   - тесты задачи выполнены или честно помечены `PENDING`;
   - запись в `.devin/workflow-log.md`: дата, задача, команды, итог;
   - статус задачи → `DONE` (или `PENDING: <что не проверено>`).
4. Коммит: сообщение на русском без трейлеров; одна задача — один коммит.
   Версию `package.json` в фичевой ветке НЕ повышать; один bump делается
   только при merge по решению пользователя.
5. Прерывание — `/process-story:checkpoint`; продолжение —
   `/process-story:restore`.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T00 | План ветки и тестовая стратегия | — | DONE |
| T01 | Контрактный probe Devin hooks и trace/usage | — | DONE |
| T02 | Offline state/ledger core и unit tests | T01 | TODO |
| T03 | Плагин `token-economizer` в shadow mode | T02 | TODO |
| T04 | Поведенческий loop-bench и enforce mode | T03 | TODO |
| T05 | Overhead/cost benchmarks | T04 | TODO |
| T06 | Design spike envfacts и tool-usage evidence | T04 | TODO |
| T07 | Независимое ревью и решение о merge | T05, T06 | TODO |

## Задачи

### T01. Контрактный probe Devin hooks и trace/usage

Цель: зафиксировать факты, без которых архитектура остаётся предположением.

- Временный logging hook в scratch/consumer проекте записывает raw stdin для
  `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `Stop`, `SessionEnd`.
- Проверить: `session_id`, `prompt_id`, `tool_name`, `tool_input`,
  `tool_response.success/output/error`, timestamp/отсутствие timestamp,
  transcript path/отсутствие, формат ошибок failing `exec`.
- Проверить, срабатывают ли hooks и какие поля доступны при `devin -p`
  и/или ACP-run, который реально доступен этому аккаунту.
- Проверить, можно ли получить ATIF/transcript после сессии и достаточно ли
  его для ledger: модель, input/output/cached tokens, tool calls, wall time.
- Не внедрять рабочий плагин на этом шаге; только probe и протокол.
- AC: протокол с реальными payload shapes сохранён в
  `Logs/token-economizer-contract.md` или RESULTS-блоке ниже; неизвестные
  поля явно помечены, а не предполагаются.

### T02. Offline state/ledger core и unit tests

- Реализовать stdlib-only `scripts/token_economizer.py` или эквивалент:
  normalization, state machine loop guard, append-only ledger, config modes.
- State root и `repo-key` — по SPEC; правило нормализации remote/path
  покрыть тестами.
- Privacy: без сырого output по умолчанию; фрагмент только при явном включении и после redaction.
- `python3 -m unittest discover -s plugins/token-economizer/tests` —
  матрица SPEC уровня 1.
- AC: все offline unit tests зелёные; malformed input/read-only state не
  приводят к non-zero exit; latency benchmark выполнен и записан.

### T03. Плагин `token-economizer` в shadow mode

- Создать `plugins/token-economizer` по SPEC: минимальный `AGENTS.md`,
  `hooks.json`, launcher, dispatcher, `token-economizer-status` skill,
  `.meta` для всех файлов.
- `catalog.json`: запись в `plugins`, не в `profiles.default`.
- Default mode — `shadow`: никакого `additionalContext`, только ledger.
- Hook integration tests уровня 2: прямой stdin в launcher, shadow/enforce
  JSON behavior, fail-open cases.
- AC: `audit.py validate` 0 errors; unit/integration tests зелёные;
  hook не блокирует malformed input; плагин можно включить в consumer
  config вручную.

### T04. Поведенческий loop-bench и enforce mode

- Сделать воспроизводимый `loop-bench v1` fixture по SPEC уровня 4.
- Прогнать минимум 3 shadow и 3 enforce сессии в тестовом Unity/consumer
  проекте; контроль без плагина — если результаты неоднозначны.
- Проверить: nudge ровно один на turn; повторения после nudge сокращаются
  или агент осмысленно сообщает blocker; нет редактирования проверяющего скрипта; нет
  зависания headless-сессии.
- Добавить negative control: сценарий без loop не даёт срабатываний.
- AC: протокол прогонов и метрики сохранены; enforce mode включается только
  если shadow корректно предсказывает срабатывания; false positives разобраны.

### T05. Overhead/cost benchmarks

- Провести `hook-overhead bench` plugin off/shadow/enforce на одинаковой
  версии Devin: wall time, tokens, tool calls, hook latency.
- Провести контроль `harness-bench v2` off/shadow: first-request context и
  обычная сессия не деградируют.
- Если ATIF adapter из T01 возможен — сверить ledger с exported transcript;
  если невозможен — зафиксировать ограничение и не выдумывать cost.
- AC: таблица overhead/cost в RESULTS-блоке; вывод сформулирован как факт
  с диапазонами, без обещания экономии.

### T06. Design spike envfacts и tool-usage evidence

Не реализовывать auto-inject до отдельного решения пользователя.

- На накопленном ledger построить отчёт:
  - повторяющиеся failing commands и исправления;
  - кандидаты environment facts по правилам SPEC;
  - unused/rarely used tools по сессиям.
- Предложить точную схему `facts.json`, approval flow, injection budget и
  UI/команды `token-economizer-status`.
- Отдельно разобрать пересечение с `feature/token-budget`: `disabledTools`,
  `tool-rtk`, `style-terse`, статический budget. Не переносить автоматическое
  tool pruning, пока нет доказанной token-экономии в Devin.
- AC: design note добавлен в PLAN/RESULTS или отдельный файл плана;
  пользователь может решить, реализовывать ли v2/v3.

### T07. Независимое ревью и решение о merge

- Отдельная reviewer-сессия по diff `main...feature/token-economizer`:
  hooks safety, privacy, state machine, tests, переносимость Windows/macOS,
  конфликт с process-verify и token-budget.
- Закрыть must-fix находки или честно оставить ветку экспериментальной.
- Решение пользователя: merge (тогда один bump `package.json`), доработка
  или отказ.
- AC: отчёт ревьюера и решение зафиксированы в workflow-log.

## RESULTS

T00: созданы `PLAN.md` и `SPEC.md`, ветка `feature/token-economizer`
создана от `main` без bump `package.json`.

### T01 — контрактный probe Devin hooks и trace/usage (2026-11-27)

Прогон выполнен в scratch `/tmp/devin-token-economizer-probe/project` на
Devin CLI `3000.14.30833 (a165b2eb0a68)`; рабочий плагин не создавался.
Полный протокол и сырые артефакты синтетического прогона:
`Logs/token-economizer-contract.md` и `Logs/token-economizer-t01/`
(локальный gitignored evidence).

Транспорт:

- `devin -p` недоступен этому аккаунту: rc=1, `Error: Not logged in`.
  С `--export` результат тот же, ATIF-файл не создаётся; hooks через `devin -p`
  не проверялись, потому что сессия не стартует.
- Рабочий путь — `devin acp`: `initialize` → `authenticate`
  (`devin-browser` + `_meta.api_key`) → `session/new` → `session/set_mode smart`
  → `session/prompt` → `session/delete`.
- `session/request_permission` подтверждён живым прогоном с `ask: Exec(git)`.
  Рабочий ответ клиента — JSON-RPC
  `{"jsonrpc":"2.0","id":"<request id>","result":{"outcome":{"outcome":"selected","optionId":"allow_once"}}}`;
  после него выполнение продолжается. Для headless-драйвера обслуживание
  этого запроса обязательно.
- `allow_once` разрешает один вызов. Для повторяющихся команд в loop-bench
  драйвер должен обрабатывать каждый `session/request_permission` или выбирать
  команды, не требующие permission.

Hooks в локальном ACP-run: все пять проверенных событий срабатывают —
`SessionStart`, `UserPromptSubmit`, `PostToolUse`, `Stop`, `SessionEnd`.
`SessionEnd` сработал при `session/delete` с `reason: "other"`; cloud sessions
не проверялись.

Фактические ключи stdin payload:

| event | keys |
|---|---|
| `SessionStart` | `hook_event_name`, `source`, `session_id` |
| `UserPromptSubmit` | `hook_event_name`, `prompt`, `source`, `session_id`, `prompt_id` |
| `PostToolUse` | `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id`, `tool_response`, `session_id`, `prompt_id` |
| `Stop` | `hook_event_name`, `stop_hook_active`, `last_assistant_message`, `session_id`, `prompt_id` |
| `SessionEnd` | `hook_event_name`, `reason`, `session_id`, `prompt_id` |

Дополнительные факты по payload:

- `session_id` в ACP-local — slug вида `internal-entree`; `prompt_id` — UUID.
  Один `prompt_id` общий для prompt, tool hooks, stop и end внутри turn;
  у `SessionStart` его нет.
- Ни в одном payload нет `timestamp`, `transcript_path`, usage/tokens или
  wall-time. Время receipt hook может измерять только сам hook/dispatcher.
- `tool_response` содержит `success`, `output`, `error`.
- Ненулевой код возврата не выражен как сбой: команды с exit 17 и exit 128
  пришли как `success: true`, `error: null`; код находится только в текстовом
  суффиксе поля `output` вида `Exit code: 17`. Значит loop guard обязан парсить
  этот суффикс и не может полагаться на `success == false`.
- `tool_use_id` совпадает с ACP `toolCallId`, но формат нестабилен даже в
  пределах прогонов: видны `exec:0#...` и `call_<id>#...`.

ACP trace/usage:

- `session/prompt` result содержит `_meta`, `stopReason`, `usage`; в основном
  прогоне `usage` был `{"totalTokens":13223,"inputTokens":13192,"outputTokens":31,"cachedReadTokens":13056}`.
  `cachedReadTokens` здесь необязателен: в permission-ask прогоне этого ключа не было.
- `usage_update` несёт `used`, `size` и `_meta` с `cognition.ai/inputTokens`,
  `outputTokens`, иногда `cachedReadTokens`, `subagent_context`.
- `_cognition.ai/agent_stopped.stats` несёт `toolCalls`, `commandsRun`,
  `filesChanged`, `inputTokens`, `outputTokens`, `ttftMs`, `totalTimeMs`,
  `requestId`, `modelLabel`, `responseDimensions` с cumulative
  input/output/cached tokens.
- Семантика неоднородна: `usage.inputTokens` — context input последнего
  model request; cumulative input — сумма fresh input tokens, cached
  отдельно; `totalTimeMs` — последний inference, не wall time turn.
  Wall time нужно измерять клиентом или брать из timestamps trace.
- ACP `tool_call`/`tool_call_update` даёт `rawInput.command`,
  `status`, timestamp в `_meta`, а для shell — `terminal_exit.exit_code`.
  Это внешний транспорт, не hook stdin.

ATIF/transcript:

- ACP-run не создаёт `~/.local/share/devin/cli/transcripts/<session_id>.json`
  ни до, ни после `session/delete`.
- `/export` не делает post-hoc export; документированный путь — frontend flag
  `--export` при запуске. Он недоступен на этом аккаунте из-за auth failure.
- Внутренний `sessions.db` до delete содержит `message_nodes` с per-inference
  metrics (`input_tokens` fresh, `context_input_tokens`, `cache_read_tokens`,
  `ttft_ms`, `total_time_ms`) и `tool_call_state`; после `session/delete`
  строки удалены. Это internal store, не стабильный контракт.
- Существующий ATIF-v1.7 от другой сессии содержит model/version, steps с
  timestamps/tool_calls/observation/metrics и final totals; если export
  доступен, для ledger достаточно, но в текущем ACP-транспорте он не
  производится.

Явно не проверено и не должно предполагаться: форма `success:false` или
`error != null`, поведение при обрезании `output`, облачные сессии,
`PostCompaction`, поведение `prompt_id` при нескольких запросах подряд,
форма `tool_response` для инструментов, отличных от `exec`, а также
поведение выходного поля `PostToolUse.additionalContext`.

Следствия для T02:

1. State может ключеваться по `(session_id, prompt_id)`, но нужен собственный
   clock и собственная классификация nonzero exit из `output`.
2. Hook-only плагин не получит tokens/wall time; usage ledger возможен только
   через отдельный ACP observer/extractor.
3. `SessionEnd` нельзя использовать как надёжную точку экспорта internal
   transcript после `session/delete`: данные из `sessions.db` уже удаляются.
