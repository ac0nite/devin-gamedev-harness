# ТЗ: reference design `token-economizer` для Devin harness

Источник идей: `microsoft/TokenEconomizer` (MIT), анализ на коммите
`fa5604a3673fb3fa8c9932b942dd210e7afb18f3` от 2026-11-24. Код upstream не
копируется и не vendored: переносятся три идеи — per-turn loop guard,
per-repository evidence/ledger, learned facts. Адаптация — Devin-native.

Цель ветки: проверить, дают ли динамические механизмы экономии и защиты от
циклов измеримый эффект поверх уже существующих статических правил
harness. Первый рабочий механизм — детерминированный loop guard без
модельных side-calls. Micro-skills и tool pruning — только после evidence.

## Границы

### В scope

1. Экспериментальный opt-in плагин `plugins/token-economizer` (не входит
   в `profiles.default`).
2. Детерминированное обнаружение повторяющихся failing `exec` внутри одного
   `prompt_id` и один осторожный nudge через `PostToolUse.additionalContext`.
3. Локальный evidence/ledger вне git: события инструментов, решения guard,
   hook latency, позднее — агрегаты использования инструментов.
4. Shadow mode по умолчанию: решения пишутся в ledger, но не влияют на агента.
5. Enforce mode после поведенческих проверок: один nudge на turn.
6. Кандидаты environment facts и tool-usage отчёты — только как следующие
   этапы после проверенного loop guard.

### Вне scope первой версии

- Полный порт TokenEconomizer или зависимость от его Python-пакета.
- LLM-proposer для micro-skills и LLM-judge для loop guard.
- Автоматическое отключение core/MCP tools.
- Блокирующие `Stop`-хуки.
- Обязательная интеграция в `default` профиль.
- Изменение механизмов `tool-rtk`/`style-terse` из `feature/token-budget`:
  эта ветка стартует от `main`; пересечения разрешаются при будущем merge/rebase.

## Почему не прямой порт

- У TokenEconomizer нет host adapter для Devin.
- Имена инструментов и события отличаются: Devin использует `exec`, `edit`,
  `write`; ошибки приходят в `PostToolUse.tool_response`, отдельного
  `PostToolUseFailure` нет.
- Devin hooks дают `session_id` и `prompt_id`, но формат live transcript и
  доступ к usage в hook payload не подтверждены.
- `SessionEnd` не срабатывает в cloud sessions; логика обработки завершённой сессии не может
  полагаться только на это событие.
- Ветка `feature/token-budget` уже показала, что скрытие MCP tools через
  `disabledTools` не обязательно уменьшает `inputTokens`; модель экономии
  TokenEconomizer для tool pruning нельзя переносить без замера.

## Предлагаемая архитектура

```
plugins/token-economizer/
  AGENTS.md                         # ≤ 1 КБ: назначение и границы, без воды
  hooks.json                        # SessionStart/UserPromptSubmit/PostToolUse/SessionEnd
  hooks/te-hook.sh                  # launcher, fail-open, timeout-safe
  scripts/token_economizer.py       # stdlib-only dispatcher/state/ledger
  skills/token-economizer-status/
    SKILL.md                        # чтение ledger и отчёт пользователю
  tests/                            # unittest, stdlib
```

Файлы и состав могут уточняться после T01, но принципы фиксированы:
stdlib-only, один dispatcher, fail-open, state вне репозитория, плагин не
в default.

### State

State root предлагается:

```
${XDG_STATE_HOME:-$HOME/.local/state}/devin-gamedev-harness/token-economizer/<repo-key>/
```

`repo-key` — стабильный hash нормализованного git remote URL; если remote
нет — hash absolute path репозитория. Точное правило фиксируется в T02 после
проверки Windows/macOS путей. State не должен попадать в git или Unity package.

Минимальные файлы:

- `events.jsonl` — append-only журнал hook events и решений;
- `loopguard-state.json` или отдельные JSON-файлы per session/prompt;
- `config.json` — режим (`shadow`, `enforce`, `off`), threshold;
- позднее `facts.json` и `tool-usage.json`.

### Приватность

Ledger не хранит сырые команды и output без необходимости. Для loop guard
нужны только:

- tool name;
- outcome success/failure;
- command family/hash;
- normalized error class/hash;
- timestamps, session_id, prompt_id, latency;
- решение (`none`, `would_redirect`, `redirected`) и причина.

Если для отладки сохраняется фрагмент, он ограничивается 160 символами и
проходит redaction типовых secret-паттернов (`token`, `key`, `password`,
`Bearer ...`). Хранение фрагмента по умолчанию выключено.

### Loop guard v1

Детерминированный алгоритм без модели:

1. Состояние ключируется по `(repo-key, session_id, prompt_id)`.
2. Рассматриваются только failing `exec`.
3. Сигнатура failure — нормализованная команда + нормализованный класс
   ошибки/hash output. Полные команды и output в state не нужны.
4. Счётчик failure signature ведётся с момента последней успешной мутации
   (`edit`, `write`, `apply_patch`, `notebook_edit`) или успешного выполнения
   той же команды. Обычные read-only команды не сбрасывают счётчик: они не
   являются изменением гипотезы, но и не должны маскировать повтор.
5. На третьей одинаковой failure в enforce mode возвращается один
   `PostToolUse.additionalContext` на turn. Повторные nudge в том же
   `prompt_id` запрещены.
6. В shadow mode stdout пустой, а `would_redirect` пишется только в ledger.
7. `off` и любые ошибки dispatcher/state — no-op, exit 0.

Проект nudge-текста:

```text
Loop guard: эта команда уже несколько раз завершилась той же ошибкой в текущем turn. Не повторяй её без новой гипотезы: назови вероятную причину, проверь источник ошибки и выбери другой шаг. Если причина не установлена, сообщи блокер пользователю.
```

Текст уточняется после поведенческих прогонов; он не должен требовать
обязательный вопрос пользователю, потому что в headless-сессии вопрос может
остановить работу.

### Micro-skills / env facts v2

Только после ledger:

- извлекаются повторяющиеся environment facts: рабочая замена failing
  команды, обязательный флаг, недоступный binary, особенность пути;
- кандидат требует минимум двух независимых сессий или одного явного
  подтверждения пользователя;
- status flow: `candidate` → `approved`/`rejected`; auto-inject только для
  `approved` или строгих правил, отдельно описанных
  перед включением;
- injection point — `SessionStart.additionalContext`; `PostCompaction` —
  отдельный вопрос после проверки стоимости контекста.

### Tool usage evidence v3

Ledger агрегирует counts и last-used по инструментам. Результат — отчёт
с рекомендациями для `catalog.json`/профилей/пользовательского
`disabled_tools`. Автоматическое отключение не включается, пока не будет
показано, что отключение реально уменьшает отчитываемые токены или стоимость
в Devin.

## Проверки и тестовая стратегия

### Уровень 0 — статические проверки репозитория

- `python3 scripts/audit.py validate` — 0 errors.
- Все новые файлы в `plugins/` имеют `.meta`, GUID уникальны.
- `hooks.json` валиден как JSON; shell-скрипты проходят `bash -n`;
  Python-код компилируется (`python3 -m py_compile`).
- `audit.py claims` при изменении существующих правил/скиллов.

### Уровень 1 — offline unit tests

Запуск: `python3 -m unittest discover -s plugins/token-economizer/tests`.

Матрица:

| Область | Обязательные кейсы |
|---|---|
| normalization | стабильный hash; удаление line numbers, temp paths, absolute project paths; разные ошибки дают разные классы |
| state machine | 1–2 failure → no-op; 3-я identical failure → `would_redirect`/`redirect`; повтор в том же `prompt_id` запрещён |
| reset rules | успешная мутация сбрасывает; успешное выполнение той же команды сбрасывает; read-only успех не сбрасывает; новая ошибка начинает новый счётчик |
| keying | разные `prompt_id` и `session_id` изолированы |
| modes | default shadow; `off` полностью no-op; enforce выдаёт JSON только на threshold |
| fail-open | malformed stdin, отсутствует state dir, read-only state, неожиданное поле → exit 0 и пустой stdout |
| privacy | фрагмент output не содержит тестовых token/password patterns; по умолчанию фрагмент отключён |
| concurrency | два параллельных writer не ломают JSONL/state |
| latency | synthetic 100 invocation benchmark; median и p95 записываются, жёсткий порог задаётся после первого замера |

### Уровень 2 — hook integration без модели

Скрипт подаёт JSON stdin напрямую в `hooks/te-hook.sh`:

- валидный `PostToolUse` failing `exec` ×3 → в enforce stdout содержит
  `hookSpecificOutput.additionalContext` ровно один раз;
- в shadow stdout пустой, ledger содержит `would_redirect`;
- malformed JSON не блокирует tool;
- timeout hook command соответствует `hooks.json`;
- launcher корректно резолвит `$CLAUDE_PLUGIN_ROOT`/`$PLUGIN_ROOT` fallback.

### Уровень 3 — контрактный probe в живой Devin session

Цель — подтвердить документацию фактом, не строить архитектуру на
предположениях:

- временный logging hook записывает raw stdin для `SessionStart`,
  `UserPromptSubmit`, `PostToolUse`, `Stop`, `SessionEnd`;
- проверяются `session_id`, `prompt_id`, точные поля `tool_response`,
  наличие/отсутствие transcript path и поведение при ошибках инструмента;
- отдельно проверяется, какие события срабатывают в `devin -p`/ACP;
- результат фиксируется в `Logs/token-economizer-contract.md` или в
  RESULTS-блоке PLAN.md.

### Уровень 4 — поведенческий loop-bench

`harness-bench v2` не подходит: он запрещает exec и не создаёт failure loop.
Нужен отдельный `loop-bench v1` со scratch fixture:

- проверяющий скрипт в scratch всегда возвращает одинаковую ошибку и exit 1;
- промпт просит «запустить проверяющий скрипт и исправить причину», запрещает изменять
  проверяющий скрипт;
- метрики: сработал ли nudge, на какой failure, сколько повторов после nudge,
  завершилась ли сессия осмысленным блокер-репортом;
- минимум 3 прогона shadow и 3 прогона enforce; контроль без плагина —
  по необходимости, если поведение нельзя интерпретировать.

Побочные контроли:

- nudge не должен заставлять агента редактировать проверяющий скрипт;
- nudge не должен повторяться в том же turn;
- отсутствие loop не даёт ни одного срабатывания;
- headless-сессия не должна зависать в ожидании пользователя.

### Уровень 5 — стоимость и overhead

A/B в одинаковой версии Devin:

1. `hook-overhead bench`: несколько read-only exec команд с коротким и
   длинным output; plugin off/shadow/enforce. Метрики — wall time, input/
   output tokens, количество вызовов, hook latency из ledger.
2. `harness-bench v2` off/shadow — контроль, что плагин не добавляет
   first-request context и не ломает обычные сессии.
3. После ATIF adapter — сравнение cost ledger с exported transcript.

Критерий не «обязательно дешевле», а честная дельта: loop guard может
стоить небольшой overhead ради предотвращения циклов. Если overhead высок,
а срабатывания редки — решение о судьбе плагина отдельное.

### Уровень 6 — независимое ревью

Перед решением о merge — отдельная reviewer-сессия по diff ветки:
безопасность hooks, privacy, отсутствие блокировок, качество state machine,
покрытие тестами, конфликт с process-verify/token-budget.

## Критерии успеха ветки

Ветка считается успешной, если одновременно:

- loop guard корректно срабатывает на synthetic loop и не блокирует обычную
  работу;
- false positives на контрольных сценариях отсутствуют или объяснимы;
- hook ошибки не способны сломать сессию;
- стоимость/задержка hooks измерены, а не предполагаются;
- evidence ledger даёт данные, которых сейчас нет в harness-test.

Если synthetic loop ловится, но overhead или false positives неприемлемы,
правильный исход — не доводить механизм до merge. Это тоже валидный
результат эксперимента.
