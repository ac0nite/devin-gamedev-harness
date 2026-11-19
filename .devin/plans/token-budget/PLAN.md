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
   - AC задачи проверены фактическим запуском, вывод в `Logs/`;
   - замеры (если есть в задаче) — в RESULTS.md;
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
| T01 | `audit.py budget` | — | TODO |
| T02 | Исходный замер | T01 | TODO |
| T03 | Сократить `unity-baseline/AGENTS.md` | T02 | TODO |
| T04 | Сократить `ide-rider`, `lib-mirror`, `process-story` AGENTS.md | T03 | TODO |
| T05 | Лимит `description` + переписать длинные | T04 | TODO |
| T06 | `model: swe` для ревьюеров + раздел об экономии | T05 | TODO |
| T07 | MCP (Rider, Unity) и Mirror | T06 | TODO |
| T08 | Плагин `tool-rtk` (эксперимент) | T07 | TODO |
| T09 | Плагин `style-terse` (эксперимент) | T08 | TODO |
| T10 | Итоговый замер, ревью, решение о merge | T09 | TODO |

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
- AC: AC-1. `unity-baseline/AGENTS.md` = 10 021 байт, сумма `description`
  по всем = 25 705 символов, max = 869 (`unity-dod-architecture`).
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
  не запушена — через git её содержимое проект не увидит.
- Подключение к ветке (механизм уже есть в `Editor/DevinConfigIO.cs`,
  `ResolvePluginPin` → `PluginPin.Local`): убрать git-зависимость harness
  из `manifest.json`, положить symlink
  `UnityProject/Packages/com.ac0nite.devin-harness` →
  `/Users/andrey.sachuk/!/devin-gamedev-harness-project`, нажать Apply в меню
  `Devin →` — `requiredPlugins` станут `source: local` на рабочую копию ветки.
  Возврат после T10 — обратная замена.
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
  `docs/subagents.mdx` Devin CLI, строки 71, 233).
- Проверить: `swe` разрешён в организации (иначе Devin молча берёт
  дефолт команды — см. `subagents.mdx`, строка 83). Запустить
  `/process-verify:review-gate` на маленьком диффе, модель видна в
  `/session-stats` или транскрипте.
- Раздел «Экономия токенов» в `plugins/harness-guide` (скилл — выяснить
  подходящий) и строка в `COOKBOOK.md`: выбор модели (Fusion / `swe` /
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
    сервера (`disabledTools` — `docs/extensibility/mcp/configuration.mdx`,
    строка 135);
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
  её откатит; в `mirror-docs` — рекомендация `disabledTools` для DeepWiki.
- Списки скрываемых инструментов согласовать с пользователем до коммита.
- Замер: `/harness-test` ×3 `P-rider`. Для Mirror — `budget` до/после;
  динамический замер нужен проект с Mirror (ZooWorld его не использует) —
  иначе `pending`.
- AC: AC-6.

### T08. Плагин `tool-rtk` (эксперимент)

Решение пользователя 2026-11-19: максимально автоматизировать установку
и подключение rtk.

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
     плагине, `SOURCE.md` + лицензия) с `RTK_VERSION=v1.2.0
     RTK_EDITION=oss`; скрипт из сети не скачивается, скачиваются только
     ассет и `checksums.txt` релиза;
   - Windows: C# скачивает `rtk-oss-x86_64-pc-windows-msvc.zip` и
     `checksums.txt`, сверяет SHA-256, распаковывает в
     `%LOCALAPPDATA%/devin-harness/bin`. Хук на Windows (Git Bash + jq) —
     `pending`, пока не проверен.
4. Проверка: `rtk --version` = 1.2.0; `rtk gain` работает (на crates.io
   есть другой проект `rtk`); `rtk rewrite "git status"` → код 0.
   Телеметрию не включать.
5. Плагин попадает в `requiredPlugins` как остальные. Меню показывает
   строку статуса: путь, версия, «доступно обновление» (пин в
   `catalog.json` новее установленного).
6. Обновление пина — мейнтейнер меняет версию в `catalog.json`;
   `audit.py freshness` сверяет её с тегами `rtk-ai/rtk`.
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
попросить агента выполнить `git commit --dry-run --allow-empty -m test`
(без побочного эффекта, но совпадает с `Exec(git commit)`) — должен быть
отказ по deny. Если deny обходится — хук подменяет только команды из
белого списка read-only (`git status/diff/log/show`, `ls`, `tree`, `grep`,
`find`, `dotnet test`) и не трогает команды из `deny`/`ask` проекта.

- Запись в `catalog.json` (`plugins` + блок версии rtk), не в `default`.
- Замер: `harness-bench v2` запрещает exec — нужна отдельная бенч-задача с
  exec (`git log`, `git diff`, длинный вывод). Текст согласовать с
  пользователем до прогонов; метки `rtk-off-1..3` / `rtk-on-1..3`;
  дополнительно `rtk gain --format json` после `rtk-on`.
- AC: AC-7; deny-тест выше пройден; установка с нуля на macOS — одно
  подтверждение, без ручных команд; AC-8.

### T09. Плагин `style-terse` (эксперимент)

- `plugins/style-terse/`: `AGENTS.md` на русском, ≤ 1 500 байт: ответ
  первым, без вводных и пересказа, код/команды/ошибки дословно, без
  собственных правил коммитов. Основа — правила `skills/caveman/SKILL.md`
  из `JuliusBrussee/caveman` (Apache-2.0): `LICENSE`/`SOURCE.md` с
  указанием авторства, как в `process-story/skills/design-docs`.
- Запись в `catalog.json`, не в `default`.
- Замер: `/harness-test` ×3 `P-default` с плагином и без; смотреть
  output-токены.
- AC: AC-8.

### T10. Итог

- `budget` + `/harness-test` ×3 на `P-default`, `P-rider`, `P-full`.
- RESULTS.md: сводная таблица «исходно → итог» по каждому профилю,
  вердикт по каждой задаче (эффект / шум / откат).
- `/process-verify:review-gate` по диффу `main...feature/token-budget`.
- При merge в `main` — один раз поднять patch-версию в `package.json`.
- AC: AC-9, AC-10. Решение о merge и о судьбе `tool-rtk`/`style-terse` —
  пользователь.
