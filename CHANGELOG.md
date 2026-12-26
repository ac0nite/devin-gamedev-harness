# Changelog

## [1.0.1] — 2026-12-26

### Добавлено

- `style-terse:style-plain` — skill простых финальных ответов:
  короткие предложения, термины при первом употреблении, вывод первым,
  стоп-листы канцелярита и вложенности. Область — только ответы
  в чате; код, комментарии и проектные документы (GDD/TDD/ADR) вне
  scope. Контрактные форматы (вердикты гейтов, строгие финалы
  скиллов, шаблоны отчётов, file:line) предписано сохранять дословно.
  Активация — `class: manual`: платформенный discovery по триггерам
  в description («объясни просто», «простыми словами»,
  «переформулируй») и явный вызов `/style-terse:style-plain`;
  детерминированной инъекции роутером нет (task_type `explain`
  требует правки protected `skill-router.py` вне агентной сессии).

## [1.0.0] — 2026-12-10 — baseline enforcing

Первая версия с enforceable process: если в проекте включён плагин
`process-story`, обязательный порядок работы проверяется runtime-hooks,
а не только текстом AGENTS.md.

### BREAKING — поведение в consuming-проектах

- **Мутации до артефактов блокируются.** В нетривиальной задаче правка
  project-файлов (`edit`/`write`/`apply_patch`, mutating-команды shell)
  блокируется до валидных `CHECKPOINT.md` и `.devin/stage-log.md`.
  Привычный порядок «сначала код, документы потом» сломается:
  checkpoint и stage-log пишутся до правок. Блок называет недостающее
  поле артефакта — пустой или шаблонный файл gate не закрывает.
- **Завершение требует reviewer и журнал.** `Stop` один раз блокирует
  молчаливое завершение без evidence независимого ревью
  (`process-verify:reviewer`/`plan-reviewer`) и записи в
  `.devin/workflow-log.md`; повторный stop требует явный список
  `gate=pending` с причинами.
- **Компакция ставит restore-требование.** После `/compact`/auto-compaction
  hook пишет `.devin/emergency-checkpoint.md` и выставляет
  `needs_restore`: до следующей project-мутации обязателен
  restore-протокол (сверка checkpoint с `git status`, затем валидный
  `CHECKPOINT.md` или `/process-story:restore`).

### Новые файлы в проекте

Пишутся только hooks; агентская запись в них блокируется:

- `.devin/process-state.json` — state machine задачи, gates, evidence;
- `.devin/process-events.jsonl` — append-only журнал всех срабатываний
  hooks (решения, причины, matched invariant);
- `.devin/skill-activation.json` — snapshot skill-routes проекта
  (session-scan);
- `.devin/emergency-checkpoint.md` — аварийный snapshot при компакции.

Агентские артефакты (пишет агент, валидируют hooks):
`CHECKPOINT.md`, `.devin/stage-log.md`, `.devin/workflow-log.md`.

### Escape hatch — пользовательские overrides

Каждый override записывается в state и виден в
`.devin/process-events.jsonl` — использование не анонимно:

- `без harness`, `без лишних шагов/документов`, `просто сделай`,
  `quick answer` — процесс выключен для промпта;
- `без субагентов` — subagent gate не требуется;
- `без ревью` — review gate не требуется;
- `process:strict` — все gates обязательны, pending не принимаются;
- `process:manual` — напоминания без блокировок; финал помечается
  `done-with-explicit-pending`.

Overrides действуют только на process gates: hook-owned файлы,
запись events и fail-closed команды hooks не отключаются ничем.

### Миграция с 0.1.x

1. UPM re-resolve пакета → `Devin → Update` → перезапуск сессии Devin.
   Update обновляет managed-блок AGENTS.md (runtime contract) и sha-пины
   `requiredPlugins`, не трогая правила проекта вне managed-блока.
2. `process-story` и `process-verify` не входят в профиль `default` и не
   добавляются автоматически — включить через `Devin → Configure`.
   Без них runtime contract остаётся advisory-текстом без блокировок.
3. Существующие артефакты читаются: `CHECKPOINT.md` без frontmatter —
   warning в events, не блок; state-файлы старых версий мигрируются при
   чтении.
4. Настройки trust: каталог проекта должен быть в trusted workspaces —
   headless-сессия в untrusted-каталоге падает до загрузки hooks.

### Ограничения enforcement

- Hook-гейт — процессный уровень, не security boundary: residual
  exec-каналы (`python -c`, интерактивный ввод) не блокируются, но пишут
  событие `exec-unrecognized` в events. Реальная граница — deny-правила
  и CI на стороне проекта (opt-in).
- Subagents, отключённые политикой/настройками, не silently skip:
  gate фиксирует `pending(subagents-disabled)` с причиной отказа.
- События hooks, созданные после старта сессии, применяются только
  после перезапуска — поэтому обновление требует новой сессии.
- При установке плагинов через `git-subdir` skill-router видит только
  skills самого `process-story` (plugins_cache кладёт каждый плагин в
  свою директорию): route-инъекции lib-*/unity-* skills в UPM-установке
  не активируются. Роутинг по всем плагинам работает при
  `source: local` (плагины как соседние каталоги).

## [0.1.60] — 2026-12-06

P0-минимум enforcing: runtime contract в AGENTS.md потребляющего проекта,
классификация нетривиальных задач на UserPromptSubmit, блок `edit`/`write`
и очевидных shell-мутаций до `CHECKPOINT.md` + `.devin/stage-log.md`,
одноразовый Stop-блок, PreCompact emergency-checkpoint (проверка по
mtime, до введения валидаторов в 1.0.0).
