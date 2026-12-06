# Cookbook

Какой инструмент под какую задачу: короткие рецепты для скиллов, агентов
и хуков harness. Установку и состав плагинов см. в [README](README.md).

Скиллы вызываются как `/плагин:имя` (например `/process-verify:verify`)
или срабатывают по описанию. Агенты запускаются как субагенты по имени.
Хуки работают сами после подключения плагина.

## Задача → инструмент

| Хочу… | Инструмент |
|---|---|
| Создать новый Unity-проект | `/unity-baseline:new-unity-project` |
| Действия через Unity CLI / Editor | `/unity-baseline:unity-cli`, `unity-cli-live-workflow` |
| Сгенерить фичу (код + asmdef + тесты) | `/unity-workflow:unity-feature-scaffold` |
| Прогнать тесты из сессии | `/unity-workflow:unity-test-runner` |
| Жизненный цикл задачи (готовность → реализация → done) | `/process-story:story-loop` |
| Design-док по фиче | `/process-story:design-lite` (lite) или `design-docs` (полный набор) |
| Спека о внешней системе (реверс, библиотека) | `/process-verify:claim-check` + матрица `source-evidence.md` |
| Проверить спеку против источника | `/process-verify:review-gate` реверс-режим |
| Сохранить состояние перед clear/компакцией | `/process-story:checkpoint`, продолжить — `/process-story:restore` |
| Переполнение контекста / перенос в новую сессию | `/process-story:session-handoff` — состояние + готовый промт |
| Доказать, что изменение работает | `/process-verify:verify` |
| Закоммитить в конвенции проекта | `/process-verify:commit` |
| Понять, почему происходит баг | `/process-verify:trace` |
| Независимое ревью законченного этапа | агент `reviewer` (`/process-verify:review-gate`) |
| Сверить готовый дифф с планом | агент `plan-reviewer` |
| Визуальное изменение — проверено глазами | `/process-verify:evidence-check` |
| Почистить раздутый код без смены поведения | `/process-verify:ai-slop-cleaner` |
| Мутационная проверка тестов | `/process-verify:mutation-check` |
| Выбрать паттерн под проблему | `/game-patterns:unity-game-patterns` |
| Архитектура мультиплеера | `/netcode-patterns:unity-netcode-patterns` |
| Аудит netcode-диффа на уязвимости | `netcode-patterns/security-checklist.md` (читает `reviewer` при netcode-диффе) |
| Ответ по Unity API | `unity-knowledge` skills (26 штук по областям) |
| Библиотека X — как применять | `lib-*` skills (UniTask, VContainer, Mirror…) |
| Навигация по коду (usages, implementations, символы по индексу IDE) | `/ide-rider:rider-navigating` — простые count/list-запросы через `rider_nav.py`, без MCP discovery; работает и в dormant-режиме |
| Семантический рефакторинг C# (rename, extract, move — все ссылки разом) | `/ide-rider:rider-refactoring` — после активации MCP |
| Отладка через IDE (attach к Unity Editor, брейкпоинты, стек) | `/ide-rider:rider-debugging` — после активации MCP |
| Найти существующие тесты класса/метода | `/ide-rider:rider-finding-tests` — после активации MCP |
| Профилирование Unity через Rider | `/ide-rider:unity-profiler` — после активации MCP |
| Активировать Rider MCP / недоступен / сменился порт | `/ide-rider:rider-connect` |
| Гайд «что вызывать» под подключённые плагины | `/harness-guide:general-guideline` |
| Тратить меньше токенов | раздел «Экономия токенов» в гайде `general-guideline` (модель под задачу, сессии, `/compact`, `/usage`, субагенты) |
| Гайд по liveops-ритму под подключённые плагины | `/harness-guide:liveops-guidelines` |
| Обновить harness в проекте | re-resolve UPM-пакета → `Devin → Update` → перезапуск сессии Devin |
| Замер ресурсов сессии (A/B: плагин вкл/выкл) | `/harness-test` |

Плагин `ide-rider` устроен dormant-by-default: сервер `rider` пишется
в `.devin/mcp_config.local.json` с `"disabled": true`, схемы
`mcp__rider__*` не входят в контекст сессии, и Rider почти ничего не
стоит, пока не нужен. Read-only навигация доступна и в dormant-режиме:
`rider_nav.py` ходит в Rider по HTTP напрямую (явный `--project`/`--root`,
прямой `tools/call` без `mcp_list_tools`/`tools/list`, дублирующийся
MCP-response схлопывается в один компактный JSON). Тяжёлые скиллы
(рефакторинг, отладка, тесты, профайлер) требуют активации:
`devin mcp enable rider` → инструменты появятся в новой сессии
(горячей перезагрузки нет), плюс запущенный Rider с включённым MCP и
открытым проиндексированным солюшеном. `rider-connect` — активация,
диагностика и синхронизация порта в одной точке; живой MCP ему не нужен.
После rider-задач — `devin mcp disable rider`, возврат в dormant.
Без живого Rider скиллы сами падают на grep/текстовые правки/логи.

## Комбинированные сценарии

**Баг по-взрослому.**
1. `/process-verify:trace <симптом>` — найти причину.
2. Фикс (падающий тест сначала).
3. `/process-verify:verify` — доказать.
4. `/process-verify:commit` — закоммитить.

**Фича из размытого запроса.**
1. `/process-story:design-lite` или готовая история → `story-loop`.
2. Реализация по этапам; существенные — `reviewer` gate, затем
   `plan-reviewer` сверяет дифф с планом.
3. Визуал — `/process-verify:evidence-check`.
4. `/process-verify:verify` → `/process-verify:commit`.

**Архитектурный/design-разбор GDD/TDD/Core.**
1. `/process-story:story-loop` — readiness verdict и источник истины.
2. `/process-story:checkpoint` + `/process-story:stage-log` до любых mutations.
3. Веерное чтение документов и независимая сверка противоречий — через
   read-only `run_subagent`/explore, не весь сырой текст в основной контекст.
4. Перед approval — `/process-verify:review-gate` reviewer/plan-reviewer.
5. Финал — `.devin/workflow-log.md` с проверками и pending. Plan/Ask:
   выполняются только read-only gates; недоступные mutation/subagent gates
   явно остаются pending, а не пропускаются.

**Реверс/фактологический документ.**
1. Документ + evidence-матрица по `source-evidence.md`; каждое число —
   замер/артефакт инструмента, неизвестное — UNKNOWN с зондом
   (`/process-verify:claim-check`).
2. `/process-verify:review-gate` реверс-режим — независимая выборочная
   проверка спеки против первоисточника до Approved.
3. Только после этого — реализация по обычному story-loop.

**Длинная сессия.**
- Перед `/clear`/компакцией: `/process-story:checkpoint`.
- Новая сессия: `/process-story:restore` — сводка + drift-check.

**Чужой/свежесгенерированный код перед ревью.**
1. `/process-verify:ai-slop-cleaner <пути>`.
2. `reviewer` на дифф; netcode/ввод/секреты — пристальнее.

## Хуки

| Хук | Срабатывает | Делает |
|---|---|---|
| session-start | старт сессии | git-контекст, workflow-log (размер + флаг ротации), checkpoint-подсказка, обязательный runtime contract |
| process-gate prompt | UserPromptSubmit | классифицирует нетривиальную задачу и инжектирует обязательный порядок |
| process-gate pre | edit/write/exec/run_subagent | блокирует project mutation до свежих CHECKPOINT.md + .devin/stage-log.md; учитывает доказательства субагентов |
| process-gate stop | Stop | один раз блокирует молчаливое завершение с missing gates; дальше требует явный pending-отчёт |
| pre-compact | перед компакцией | напоминание + минимальный аварийный checkpoint, если полноценный не сохранён |
| post-compact | после компакции | напоминание перечитать workflow-log / CHECKPOINT.md / emergency-checkpoint |
| read-guard | read больших md | warn на большие чтения |
| commit-guard | exec git commit | warn на staged .env/ключи, TODO, битый JSON |
| exec-guard | любой exec | warn на деструктивный git в составных командах |
| unity-files-guard | edit/write/exec | warn на правку .meta/.csproj/.sln, Library/Temp/obj/UserSettings; сгенерированный код |

Guard-хуки `process-verify` advisory по умолчанию: approve с
предупреждением, не блокируют. Для их блокирующего режима — те же скрипты
без `--warn` в `.devin/hooks.v1.json` consumer-проекта. `process-gate` —
отдельный enforcing-слой порядка процесса: он не доказывает качество
артефактов, но не даёт silently skip обязательные этапы.
