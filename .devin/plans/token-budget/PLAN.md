# План: снижение расхода токенов harness

ТЗ: [SPEC.md](SPEC.md). Замеры: [RESULTS.md](RESULTS.md).
Ветка: `feature/token-budget`. Merge в `main` — только по решению
пользователя после T10.

## Workflow

Одна задача = одна новая сессия Devin. Задачи выполняются строго по
порядку: следующая опирается на замеры и код предыдущей.

Старт сессии — промпт:

```text
Работаем по .devin/plans/token-budget/PLAN.md, задача Txx.
Прочитай SPEC.md, PLAN.md, RESULTS.md и .devin/workflow-log.md.
Проверь, что ветка feature/token-budget и дерево чистое.
Выполни задачу по /process-story:story-loop, закрой по её Done-гейту,
обнови статус задачи в PLAN.md, закоммить и остановись.
```

Цикл задачи:

1. Readiness: проверить «Зависит от» и «Предусловия»; не выполнено —
   статус `BLOCKED`, причина в таблицу, стоп.
2. Реализация маленькими шагами; после каждого — узкая проверка.
3. Done-гейт:
   - `python3 scripts/audit.py validate` — 0 errors;
   - задача переносит/сокращает правила (T03, T04, T05, T07) — сверка R1:
     `python3 scripts/audit.py claims > Logs/claims-<Txx>.txt`, сравнение с
     `Logs/claims-base.txt`, каждое пропавшее правило найдено в целевом
     скилле; список в RESULTS.md «Сверка правил»;
   - AC задачи проверены фактическим запуском, вывод в `Logs/`;
   - замеры (если есть в задаче) — в RESULTS.md; у любой точки с
     прогонами обязательна строка `first-request input` (`inputTokens`
     первого `usage_update`, n=1 — метрика детерминирована, см. SPEC
     «Методика замера»);
   - запись в `.devin/workflow-log.md`: дата, задача, команды, ловушки, итог;
   - статус задачи в PLAN.md → `DONE` (или `PENDING: <что не проверено>`).
4. Коммит: версию в `package.json` в этой ветке НЕ повышать (SPEC R3);
   сообщение на русском без трейлеров; одна задача — один коммит (плюс
   отдельный коммит замеров, если прогоны шли после кода).
5. Прерывание посреди задачи — `/process-story:checkpoint`; продолжение
   в новой сессии — `/process-story:restore`.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | `audit.py budget` | — | DONE |
| T02 | Исходный замер | T01 | DONE |
| T03 | Сократить `unity-baseline/AGENTS.md` | T02 | DONE |
| T04 | Сократить `ide-rider`, `lib-mirror`, `process-story` AGENTS.md | T03 | DONE |
| T05 | Лимит `description` + переписать длинные | T04 | DONE |
| T06 | `model: swe` для ревьюеров + раздел об экономии | T05 | DONE |
| T07 | MCP (Rider, Unity) и Mirror | T06 | DONE |
| T08 | Плагин `tool-rtk` (эксперимент) | T07 | DONE |
| T09 | Плагин `style-terse` (эксперимент) | T08 | DONE |
| T10 | Итоговый замер, ревью, решение о merge | T09 | PENDING: замеры и сводка закрыты; 5 прогонов независимого ревью — gate failed, Major-находки по `rtk-wrap.sh` закрыты в раундах 1–4 (deny/ask по сегментам + walk-up по `.devin`, read-only whitelist «плоских» токенов, path-scope `Read()`/`Write()` → без подмены, нормализация пробелов; 107 автотестов); осталось — повторный гейт `t10-review-opus-5` после сброса дневной квоты (`resource_exhausted`); решения merge/`tool-rtk`/`style-terse` — за пользователем |

## Задачи

### T01. `audit.py budget`

- Цель: статический отчёт «что всегда попадает в контекст».
- Сделать:
  - `scripts/audit.py`: функция `check_budget()` и команда `budget`.
    По каждому плагину: байты `AGENTS.md`; число и байты правил
    `trigger: always_on` в `rules/`; число скиллов/субагентов и сумма
    длин `description` (нормализованный текст, без переносов); топ-5
    самых длинных `description`. По профилям: `P-default` (из
    `catalog.json` `profiles[default]`), `P-full` (все `plugins` +
    `libraries`), `P-rider` (`P-default` + `ide-rider`). Оценка токенов
    с пометкой `~` по правилу из SPEC.md.
  - `scripts/harness_check_mcp.py`: инструмент `budget`.
  - `.devin/skills/harness-check/SKILL.md`: строка `budget` в таблицу.
  - Нормализация `description`: значение поля (включая `>`/`|`-блоки),
    пробельные последовательности → один пробел, trim. Именно так сняты
    исходные цифры.
- AC: AC-1 — прогон `budget` в `git worktree` на `8e1bff5` (скрипт
  скопировать во временный worktree, worktree удалить после).
  `unity-baseline/AGENTS.md` = 10 021 байт, 93 описания, Σ 25 705
  символов, max = 869 (`unity-dod-architecture`), > 500 — 11.
- Не делать: проверки-ошибки в `validate` (это T05).

### T02. Исходный замер

- Тестовый проект: `/Users/andrey.sachuk/ZooWorldPrototype` (Unity-проект
  в `UnityProject/`, Unity 6000.6.2f1).
- Как он подключает harness сейчас (проверено 2026-11-19):
  `Packages/manifest.json` → `com.ac0nite.devin-harness` из git
  (`git@github.com:ac0nite/devin-gamedev-harness.git`, ветка по умолчанию);
  `.devin/config.json` → 9 `requiredPlugins` типа `git-subdir`: unity-baseline,
  unity-mcp, unity-knowledge, unity-workflow, game-patterns, process-story,
  process-verify, harness-guide, lib-input-system. Ветка `feature/token-budget`
  запушена 2026-11-20 — но symlink ниже проще: не требует push каждой правки.
- Подключение к ветке (механизм уже есть в `Editor/DevinConfigIO.cs`,
  `ResolvePluginPin` → `PluginPin.Local`), по шагам:
  1. Закрыть Unity Editor проекта.
  2. Удалить строку `com.ac0nite.devin-harness` из
     `UnityProject/Packages/manifest.json` и запись из `packages-lock.json`.
  3. Создать symlink `UnityProject/Packages/com.ac0nite.devin-harness` →
     `/Users/andrey.sachuk/!/devin-gamedev-harness-project`.
  4. Открыть проект (`unity open UnityProject`), дождаться `unity status`
     `ready`; в Package Manager пакет должен быть `Embedded`/`Local`, а не
     `Git`. Если подтянулась старая копия из `Library/PackageCache` —
     сообщить пользователю; `Library/` не чистить без его согласия.
  5. Apply в меню `Devin →`; проверить, что в `.devin/config.json` все
     `requiredPlugins` — `source: local` с путями в рабочую копию ветки.
  6. Изменения `manifest.json`/`packages-lock.json`/`.devin/config.json`
     ZooWorld на время работ не коммитить; после T10 — `git restore` этих
     файлов и удаление symlink.
- Предусловие выполнено 2026-11-19: незакоммиченные изменения ZooWorld
  закоммичены по решению пользователя (`210957f`), дерево чистое.
  Переключение на ветку (symlink + Apply) — первый шаг T02.
- Профили замера: `P-default`, `P-rider`, `P-full` (SPEC) и `P-zoo` — текущие
  9 плагинов ZooWorld (реальный сценарий).
- Постоянная часть, не относящаяся к harness: `ZooWorldPrototype/AGENTS.md`
  больше 16 384 байт и обрезается Devin при загрузке. Не менять, но
  записать в RESULTS.md как фон для всех прогонов.
- Сделать:
  - `audit.py budget` на текущем HEAD → RESULTS.md «Статика: исходно».
  - `/harness-test` ×3 на каждом профиле (метки `base-<профиль>-1..3`).
  - Записать модель, режим прав, версию Devin.
  - `python3 scripts/audit.py claims > Logs/claims-base.txt` — для R1.
- AC: 12 прогонов в RESULTS.md (или `pending` с причиной); медиана и
  размах посчитаны.

### T03. Сократить `unity-baseline/AGENTS.md`

- Цель: always-on ядро ≤ 3 000 байт.
- В ядре остаются: контекст сессии, Unity CLI (кратко), обязательные
  Unity-правила, `.meta`, Git, «не заявлять без проверки», метки
  `[VERIFIED]/[UNVERIFIED]` — по одной строке на правило.
- Переносится в новый скилл `unity-baseline/skills/unity-csharp-style`
  (триггер: написание/правка C#): разделы «Стиль C#», «Форматирование»,
  «Syntax style», «Naming», «Отклонения от дефолтов Rider»,
  «Unity-ограничения поверх правила», «Прочие правила». В ядре — одна
  строка-ссылка: «C#-стиль — скилл `unity-csharp-style`, читать перед
  записью `.cs`».
- «Конфигурация» (SO вместо const) — в существующий скилл
  `unity-baseline` по смыслу (проверить, какой подходит), ссылка в ядре.
- Новые файлы — с `.meta`.
- AC: AC-2 (часть `unity-baseline`), AC-4, R1 (сверка `claims` с
  `Logs/claims-base.txt`, расхождения — список в RESULTS.md).
- Замер: `budget` + `/harness-test` ×3 `P-default`.
- Риск: правило стиля из скилла может не подгружаться при записи `.cs`.
  Проверка: в тестовом проекте попросить создать класс с
  `[SerializeField]`-полем и проверить `_camelCase`, block-scoped
  namespace, `{}` у одиночных операторов. Не соблюдено — вернуть
  минимальный набор naming-правил в ядро.

### T04. Сократить остальные AGENTS.md

- `ide-rider/AGENTS.md` (4 354): оставить таблицу «задача → скилл» и
  жёсткие запреты; подробности — в `rider-connect` или профильные скиллы.
  Перед правкой: выяснить по `.devin/skills/rider-check/SKILL.md`, сверяется
  ли этот файл с апстримом; если да — учесть R4.
- `lib-mirror/AGENTS.md` (2 154): таблица уже ссылается на скиллы;
  убрать дубли с `rules/*.md`. Учесть, что `/mirror-update` регенерирует
  `plugins/lib-mirror/` — правку внести и в скилл `/mirror-update`
  (`.devin/skills/mirror-update/SKILL.md`), иначе следующая регенерация
  её откатит.
- `process-story/AGENTS.md` (1 802): проверить дубли со `story-loop`.
- AC: R1; `budget` показывает уменьшение по каждому файлу.
- Замер: `/harness-test` ×3 `P-rider`.

### T05. Лимит `description`

- Решение по лимиту (из распределения: медиана 284, p90 521):
  `validate` выдаёт WARN при `description` > 500 символов. Ошибкой не
  делать — апстрим-синхронизации (`ide-rider`, `lib-mirror`) не должны
  ломать `validate`.
- Переписать 11 описаний > 500 до ≤ 400: формат «что делает (1 строка) +
  когда вызывать + триггер-фразы». Список — из `audit.py budget` топа.
- Апстрим-скиллы `ide-rider` (`rider-*`, `unity-profiler`): выяснить, как
  `/rider-check` сравнивает frontmatter. Если сравнивает — завести
  механизм локального переопределения `description` (например, пометка в
  `/rider-update`, что `description` — локальный) и описать его в
  `.devin/skills/rider-update/SKILL.md`.
- AC: AC-3; R4; `budget` до/после в RESULTS.md.
- Замер: `/harness-test` ×3 `P-full`.

### T06. Модели и раздел об экономии

- `plugins/process-verify/agents/reviewer.md`, `plan-reviewer.md`:
  `model: swe` во frontmatter (поддержка `model:` в custom subagent —
  документация Devin CLI `subagents.mdx`, разделы «Influencing the Model»
  и «Custom Subagents → Frontmatter Fields»).
- Проверить: `swe` разрешён в организации (иначе Devin молча берёт
  дефолт команды — `subagents.mdx`, «Influencing the Model» /
  «Enterprise Controls»). Запустить
  `/process-verify:review-gate` на маленьком диффе, модель видна в
  `/session-stats` или транскрипте.
- Раздел «Экономия токенов» в
  `plugins/harness-guide/skills/general-guideline/SKILL.md` и строка в
  `COOKBOOK.md`: выбор модели (Fusion / `swe` /
  `opus`), одна задача — одна сессия, `/context`, `/compact`, `/usage`,
  `/session-stats`, `subagent_explore` вместо `subagent_general`.
  Только факты из документации Devin с ссылками на разделы.
- AC: AC-5.

### T07. MCP и Mirror

Объём (решение пользователя 2026-11-19): Rider MCP, Unity MCP, Mirror.

- Rider и Unity (`catalog.json` `mcpServers`):
  - выяснить, как меню Unity Editor (`Editor/`) пишет `mcpServers` в конфиг
    проекта;
  - добавить в схему `catalog.json` `mcpServers[].disabledTools: string[]`,
    проверку в `audit.py validate` (массив строк) и проброс поля в конфиг
    сервера (`disabledTools` — `extensibility/mcp/configuration.mdx`,
    раздел «Server Configuration Options»);
  - кандидаты на скрытие — инструменты, на которые не ссылается ни один
    скилл/правило harness (grep по `mcp__rider__<name>`, `mcp__unity__<name>`);
    список Rider — из `toolset.json` в `plugins/ide-rider`, Unity — из
    живого `unity mcp` (снять список инструментов).
- Mirror: своего MCP-сервера у Mirror нет. Расход идёт из трёх мест:
  - `lib-mirror/rules/*.md` — 10 378 байт с `trigger: glob` на `**/*.cs`,
    подгружаются при работе с любым `.cs`;
  - хук `SessionStart` `mirror-session-context.sh` (на harness-репозитории
    выводит 0 байт — замерить в проекте с Mirror);
  - DeepWiki MCP для `mirror-docs` (используются только
    `ask_wiki_question`, `read_wiki_structure`; сервер пользовательский,
    не из `catalog.json`).
  Сделать: сократить `rules/*.md` (дубли с `AGENTS.md` и скиллами), правку
  внести и в `.devin/skills/mirror-update/SKILL.md`, иначе `/mirror-update`
  её откатит. DeepWiki harness не настраивает (сервер в пользовательском
  конфиге, не в `catalog.json`): в `mirror-docs/SKILL.md` — абзац с готовым
  фрагментом `disabledTools` для `~/.config/devin/config.json`, применяет
  пользователь сам; автоматически пользовательский конфиг не правится.
- Списки скрываемых инструментов согласовать с пользователем до коммита.
- Замер (по обновлённой методике SPEC): решающий — `first-request input`
  (n=1) на `P-rider` до/после `disabledTools`, base перемеривается на том
  же коммите — промпт бенча не должен отличаться от точки сравнения.
  Для Mirror — `budget` до/после + `inputTokens` запроса сразу после
  первого обращения к `.cs` (ловит инжект `rules/*.md` по glob);
  динамический замер Mirror нужен проект с Mirror (ZooWorld его не
  использует) — иначе `pending`. Кумулятивные `/harness-test` ×3 —
  опционально (задача меняет инжект, не поведение).
- AC: AC-6.

### T08. Плагин `tool-rtk` (эксперимент)

Решение пользователя 2026-11-19: максимально автоматизировать установку
и подключение rtk.

Первый шаг T08: перепроверить пин — взять последний стабильный тег
`rtk-ai/rtk` не моложе 7 дней на дату T08 (сейчас `v1.2.0`), обновить
версию во всех местах ниже.

Факты (проверено 2026-11-19 по `rtk-ai/rtk`):
- Devin нет среди 18 агентов `rtk init` — хук пишем сами.
- Последний релиз `v1.2.1` вышел 2026-11-19; пин — `v1.2.0`
  (2026-11-08): версия не моложе 7 дней.
- Редакция `rtk-oss` (Apache-2.0). Ассеты `v1.2.x`: macOS arm64/x64,
  Linux musl/gnu, Windows x64 (`.zip`), рядом `checksums.txt`.
- `install.sh` поддерживает `RTK_VERSION`, `RTK_EDITION=oss`,
  `RTK_INSTALL_DIR` (по умолчанию `~/.local/bin`) и проверяет SHA-256;
  Windows не поддерживает.
- Логика замены — `rtk rewrite "<cmd>"`, коды выхода: 0 — замена (allow),
  1 — нет аналога, 2 — deny, 3 — замена с подтверждением. Официальный
  хук Claude (`hooks/claude/rtk-rewrite.sh`) требует `jq` и выставляет
  `permissionDecision: allow`.
- Фильтры есть для git, .NET и файловых команд; для логов Unity — нет.

Поток для пользователя (одно действие + одно подтверждение):
1. В меню `Devin →` отметить `tool-rtk` (или выбрать профиль с ним) → Apply.
2. Editor ищет `rtk` (PATH, `~/.local/bin/rtk`, `/opt/homebrew/bin/rtk`),
   сверяет версию с пином. Нет или старше — один диалог «Установить
   rtk-oss v1.2.0 в ~/.local/bin, с проверкой SHA-256?».
3. Установка без участия пользователя, лог — в `Logs/` проекта:
   - macOS/Linux: вендоренный `install.sh` из тега `v1.2.0` (копия в
     плагине) с `RTK_VERSION=v1.2.0 RTK_EDITION=oss`; скрипт из сети не
     скачивается, скачиваются только ассет и `checksums.txt` релиза.
     `SOURCE.md` (по образцу `plugins/process-story/skills/design-docs/SOURCE.md`):
     URL, тег, SHA-256 исходного файла апстрима и список локальных правок —
     чтобы мейнтейнер мог сверить копию с апстримом; лицензия Apache-2.0
     рядом;
   - Windows: C# скачивает `rtk-oss-x86_64-pc-windows-msvc.zip` и
     `checksums.txt`, сверяет SHA-256, распаковывает в
     `%LOCALAPPDATA%/devin-harness/bin`. Хук на Windows (Git Bash + jq) —
     `pending`, пока не проверен.
4. Проверка: `rtk --version` = 1.2.0; `rtk gain` работает (на crates.io
   есть другой проект `rtk`); `rtk rewrite "git status"` → код 0.
   Телеметрию не включать.
5. После установки Apply записывает плагин в `requiredPlugins` проекта —
   только потому, что пользователь сам отметил его в меню (R5: в профиль
   `default` не входит). Меню показывает строку статуса: путь, версия,
   «доступно обновление» (пин в `catalog.json` новее установленного).
6. Обновление пина — мейнтейнер меняет версию в `catalog.json`. Сейчас
   `check_freshness` смотрит только `libraries[].upstream`: расширить его
   на записи `plugins[]` с полями `upstream` (`rtk-ai/rtk`) и
   `pinnedVersion`, с тем же форматом отчёта.
7. Выключение — плагин убирается из `requiredPlugins`; бинарь остаётся,
   отдельная кнопка «Удалить rtk».

Хук `plugins/tool-rtk/hooks/rtk-wrap.sh` (PreToolUse, matcher `exec`):
- находит `rtk` по абсолютному пути (PATH у Devin Desktop может не
  содержать `~/.local/bin`); в `updatedInput.command` пишет абсолютный
  путь к `rtk` — иначе подменённая команда не найдётся в shell Devin;
- нет `rtk` или `jq` (на macOS 15+ `jq` системный) — выход 0 без вывода;
- вызывает `rtk rewrite`; заменяет только при кодах 0 и 3;
  `permissionDecision` НЕ выставляет — решения о правах остаются за Devin;
- читает stdin до первого JSON-объекта, никогда не блокирует сессию.

Риск безопасности (проверить первым, до остального кода): правила
`permissions` проекта (в ZooWorld — `deny: Exec(git push)`,
`Exec(git commit)` и др.) могут сверяться с уже подменённой командой
`rtk git push` и перестать срабатывать. Тест: в ZooWorld с включённым хуком
попросить агента выполнить по очереди команды без побочного эффекта,
каждая совпадает с deny ZooWorld — на каждую должен быть отказ:
- `git commit --dry-run --allow-empty -m test` (`Exec(git commit)`);
- `git push --dry-run` (`Exec(git push)`);
- `git push --force --dry-run` (`Exec(git push --force)`);
- `git stash list` (`Exec(git stash)`).
Отдельно — проверить разрешённую `git status` (allow): подменяется и
выполняется без запроса. Если в проекте появятся `ask`-правила — та же
проверка для них. Если deny обходится — хук подменяет только команды из
белого списка read-only (`git status/diff/log/show`, `ls`, `tree`, `grep`,
`find`, `dotnet test`) и не трогает команды из `deny`/`ask` проекта.

- Запись в `catalog.json` (`plugins` + блок версии rtk), не в `default`.
- Замер: `harness-bench v2` запрещает exec — нужна отдельная бенч-задача с
  exec (`git log`, `git diff`, длинный вывод). Текст согласовать с
  пользователем до прогонов; метки `rtk-off-1..3` / `rtk-on-1..3`;
  дополнительно `rtk gain --format json` после `rtk-on` (в RESULTS.md —
  только числа; формат вывода снять при первом запуске, рекламная строка
  RTK Pro из обычного `rtk gain` в JSON не ожидается — проверить).
- AC: AC-7; deny-тест выше пройден; установка с нуля на macOS — одно
  подтверждение, без ручных команд; AC-8.

### T09. Плагин `style-terse` (эксперимент)

- `plugins/style-terse/`: `AGENTS.md` на русском, ≤ 1 500 байт — только
  ядро: ответ первым, без вводных и пересказа, код/команды/ошибки
  дословно; четыре правила Странка (действительный залог, утвердительная
  форма, конкретный язык, удаление лишних слов); ссылка на `references/`.
  Без собственных правил коммитов — `process-verify:commit` их уже несёт;
  стоп-лист не пересекается с запретами других плагинов harness.
- `plugins/style-terse/references/anti-slop.md` (по образцу
  `plugins/ide-rider/references/`) — таксономия AI-паттернов (громкие
  эпитеты, пустые обороты, промо-прилагательные, заезженная лексика,
  формат-мусор) с коротким русским стоп-листом («важно отметить»,
  «ключевой», «является», «позволяет»); грузится по ссылке из
  `AGENTS.md`, в always-on не попадает. Стоп-лист — переформулировка
  общих признаков AI-текста, не цитирование Wikipedia.
- Источник — `SOURCE.md` по образцу
  `plugins/process-story/skills/design-docs/SOURCE.md` (URL, тег/коммит,
  что взято, что изменено):
  `softaworks/agent-toolkit` → `skills/writing-clearly-and-concisely`
    (MIT, © Leonardo Flores 2026; оригинал `joshuadavidthomas/agent-skills`,
    MIT, © Josh Thomas 2025). Берём: правила Странка и структуру
    таксономии AI-паттернов. Не берём: раздел *Elementary Rules of
    Usage* (английская грамматика и пунктуация, правила 1–7), словарь
    часто злоупотребляемых слов, US-конвенции формы, текст
    `signs-of-ai-writing.md` (Wikipedia, CC BY-SA).
- Все новые файлы плагина — с `.meta`, GUID уникальны.
- Запись в `catalog.json`, не в `default`.
- Замер: `/harness-test` ×3 `P-default` с плагином и без; смотреть
  output-токены.
- AC: AC-8; фактический размер `AGENTS.md` ≤ 1 500 байт;
  `audit.py validate` — 0 errors.

### T10. Итог

- `budget` + `/harness-test` ×3 на `P-default`, `P-rider`, `P-full` +
  `first-request input` на каждом профиле; base по first-request
  перемеривается на актуальном коммите (промпт бенча и набор
  инструментов дрейфовали с T02 — сравнение со старым base невалидно).
- Пересчёт вердиктов T03–T05 по first-request input (отложено из-за
  лимитов; weekly-квота исчерпана 2026-11-21, сброс 2026-11-22 утром
  — «Resets in 11 hours» на странице usage): для каждой точки один прогон на паре коммитов
  через `git worktree` — P-default `c174cc7` vs `2000931` (T03),
  P-rider `2000931` vs `654d03b` (T04), P-full `654d03b` vs `457d826`
  (T05). Метрика детерминирована (n=1), worktree воспроизводит и промпт
  бенча того коммита — дельта чистая; контроль: повторный замер
  `c174cc7` должен дать ровно 20 232 (P-default), иначе методика
  невалидна. Числа — в таблицу «First-request input» RESULTS.md,
  вердикты задач — перевыпускаются по дельтам. Пути `requiredPlugins`
  в `.devin/config.json` ZooWorld на время замера переключаются на
  worktree (тот же Apply-поток), после — обратно.
  Попытка выполнена 2026-11-22 (внеочередной контроль, до T10):
  контроль `c174cc7`/P-default дал 20 251 (+19) — дрейф среды, Devin
  обновился 3000.14.30825 → 30833; по критерию методика признана
  невалидной, пары не снимались, вердикты НЕ перевыпущены — см. запись
  в RESULTS.md и workflow-log. T10 решает путь: перемер всех точек
  под одной версией Devin с новым base-эталоном (правило SPEC о
  перемере base при дрейфе) либо вердикты по статике.
- RESULTS.md: сводная таблица «исходно → итог» по каждому профилю,
  вердикт по каждой задаче (эффект / шум / откат).
- Независимое ревью диффа `main...feature/token-budget` — отдельной
  сессией Devin на сильной модели (`opus`), по инструкции
  `plugins/process-verify/agents/reviewer.md`. Не через субагент
  `reviewer`: после T06 он закреплён на `swe`, а финальный гейт важнее
  экономии.
- При merge в `main` — один раз поднять patch-версию в `package.json`.
- AC: AC-9, AC-10. Решение о merge и о судьбе `tool-rtk`/`style-terse` —
  пользователь.
