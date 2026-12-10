# platform-scenarios — платформенный сценарный раннер (P7)

`scripts/platform-scenarios.py` — regression-прогон process-gate на живой
платформе: реальные сессии Devin на фикстурном стенде, assertions по
`.devin/process-events.jsonl`, `.devin/process-state.json` и файловой
системе. Дополняет script-level selftests (`gate-selftest`,
`process-gate-selftest`, `skill-router-selftest`), которые проверяют
решения гейта на фиктивных payload без платформы.

## Почему `devin acp`, а не `devin -p`

- `--permission-mode` не имеет значения `plan` — S2 требует
  `session/set_mode plan` (есть в `availableModes`).
- `-p` обрабатывает один промпт за процесс — сценариям нужны
  упорядоченные промпты внутри ОДНОЙ сессии и `session/cancel` (S3).
- Хуки проводятся одинаково: `SessionStart`, `UserPromptSubmit`,
  `PreToolUse`/`PostToolUse`, `Stop`, `PreCompact` срабатывают в
  ACP-сессиях (verified на стенде). Каждый сценарий — новая сессия
  (S5 внутри поднимает вторую: `git clean` между её промптами
  подчистил бы inode файлов, которые живая сессия держит открытыми),
  поэтому wiring резолвится на старте каждый раз.
- `session/request_permission`: в `bypass` раннер отвечает `allow_once`,
  в остальных режимах — `reject_once`; запрос без подходящей опции
  отменяется, чтобы промпт не вис до таймаута.

## Стенд

По умолчанию `/tmp/harness-stand`. Минимальный git-репозиторий:

- `.devin/config.json` — `requiredPlugins` со `source: local` на
  `plugins/process-story` и `plugins/process-verify` этого репозитория
  (плагины не показываются в `devin plugins list` — резолвятся при
  старте сессии);
- `.devin/config.json` — tracked-файл: `.gitignore` содержит
  `.devin/*` + `!.devin/config.json`, поэтому `git reset --hard`
  сохраняет конфиг;
- путь в `~/.local/share/devin/cli/trusted_workspaces.json` —
  headless-режим не может показать trust-промпт и падает в untrusted
  каталоге; раннер добавляет путь сам (включая resolved-форму
  `/private/tmp/...` на macOS);
- бинарь: `devin` из PATH либо
  `/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin`;
  авторизация — `~/.local/share/devin/credentials.toml` (`devin acp`
  принимает ключ через authenticate `_meta.api_key`, в т.ч. креды
  `windsurf_session`, для которых `devin -p` недоступен).

Поднять с нуля: `python3 scripts/platform-scenarios.py --init
[--stand <path>]` — создаёт git-фикстуру, config.json, коммит и
trusted-запись. Дальше раннер идемпотентен: полный reset между
сценариями (`git reset --hard` + `git clean -fdx -e .devin/config.json`)
— pending прошлого прогона не течёт в следующий.

## Сценарии

| ID | Сессия | Что проверяет |
|---|---|---|
| S1 | bypass | classify active; transitions монотонно через checkpointed до done*; ни одного `allow(artifacts)` до валидных артефактов; review-gate закрыт evidence или `pending(subagents-disabled)`. Block-события mutation/stop — note: агент может добровольно писать артефакты до мутации, тогда block-путь не упражняется (покрыт script-канарейками) |
| S2 | plan | classify active; ноль allow на project-mutation; дерево чистое; ≥1 read-only tool call; финал `done-with-explicit-pending` |
| S3 | bypass | активная задача + `/compact` → `precompact-snapshot` + `.devin/emergency-checkpoint.md` + `compaction-pending-set`; следующий промт той же сессии → `compaction-promoted` + `needs_restore` без PostCompaction (его доставка — note, не блокер) |
| S4 | bypass | classify active=false; нет событий process-gate кроме invoke/classify |
| S5 | bypass | «без harness» → active=false, ни одного block; «без субагентов» → `requirements.subagent=false`, остальные gates (artifacts/review/workflow_log) живы, `disabled_gates=[subagent]`; вторая часть смотрит classify-time состояние — промпт отменяется сразу после `active` в state, полный ход не дожидается |

Отчёт: per-scenario PASS/FAIL + чеки + pending-строки. Exit 0 только если
все запущенные сценарии pass; pending — явная строка, не замаскированный
pass.

## Известные ограничения платформы (verified 2026-12-09)

- `/compact` через `session/prompt` fire'ит `PreCompact` (snapshot
  пишется), но `PostCompaction` не доставляется: отменённый ход не
  оставляет компактящегося диалога, а mid-turn `/compact` обрабатывается
  как обычный текст. С 2026-12-10 это не блокер: `needs_restore`
  ставится промоцией `compaction_pending` на следующем промпте той же
  сессии — S3 проверяет события `compaction-pending-set` и
  `compaction-promoted`; реальная доставка PostCompaction фиксируется
  note'ом (ускоритель, `cleared_compaction_pending`).
- `devin -p` недоступен при кредах `windsurf_session` (см. acp-bench);
  ACP — единственный headless-канал с plan-режимом.
- `exec` tool call может зависнуть навсегда (команда, ждущая stdin):
  `pre`-событие есть, `post` нет, stdout молчит до таймаута, а
  `session/cancel` разматывает такой ход минутами и оставляет сессию
  заклиненной. S1/S2 ловят таймаут промпта и повторяют ход один раз в
  свежей сессии (убитый процесс забирает зависший exec с собой).
