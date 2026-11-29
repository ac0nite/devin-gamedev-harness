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
| Семантический рефакторинг C# (rename, extract, move — все ссылки разом) | `/ide-rider:rider-refactoring` |
| Навигация по коду (usages, implementations, символы по индексу IDE) | `/ide-rider:rider-navigating` — простые count/list-запросы через `rider_nav.py`, без MCP discovery |
| Отладка через IDE (attach к Unity Editor, брейкпоинты, стек) | `/ide-rider:rider-debugging` |
| Найти существующие тесты класса/метода | `/ide-rider:rider-finding-tests` |
| Профилирование Unity через Rider | `/ide-rider:unity-profiler` |
| Rider MCP недоступен / сменился порт | `/ide-rider:rider-connect` |
| Гайд «что вызывать» под подключённые плагины | `/harness-guide:general-guideline` |
| Тратить меньше токенов | раздел «Экономия токенов» в гайде `general-guideline` (модель под задачу, сессии, `/compact`, `/usage`, субагенты) |
| Гайд по liveops-ритму под подключённые плагины | `/harness-guide:liveops-guidelines` |
| Обновить harness в проекте | re-resolve UPM-пакета → `Devin → Update` → перезапуск сессии Devin |
| Замер ресурсов сессии (A/B: плагин вкл/выкл) | `/harness-test` |

Скиллы `/ide-rider:*` через MCP (все, кроме `rider-connect`) требуют
запущенный Rider с включённым MCP и открытым проиндексированным
солюшеном. `rider-connect` — диагностика и синхронизация порта, живой
MCP ему не нужен; после него `mcp__rider__*` появятся в следующей
сессии. Для простой read-only C#-навигации `rider-navigating` использует
`rider_nav.py` с явным `--project`/`--root`: прямой `tools/call` без
`mcp_list_tools`/`tools/list`, дублирующийся MCP-response схлопывается
в один компактный JSON. Без живого MCP остальные скиллы сами падают на
grep/текстовые правки/логи.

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

## Хуки (advisory по умолчанию)

| Хук | Срабатывает | Делает |
|---|---|---|
| session-start | старт сессии | git-контекст, workflow-log, checkpoint-подсказка |
| post-compact | после компакции | напоминание перечитать workflow-log / CHECKPOINT.md |
| read-guard | read больших md | warn на большие чтения |
| commit-guard | exec git commit | warn на staged .env/ключи, TODO, битый JSON |
| exec-guard | любой exec | warn на деструктивный git в составных командах |
| unity-files-guard | edit/write/exec | warn на правку .meta/.csproj/.sln, Library/Temp/obj/UserSettings; сгенерированный код |

Advisory = approve с предупреждением, не блокирует. Для блокирующего
режима — те же скрипты без `--warn` в `.devin/hooks.v1.json`
consumer-проекта (см. README → Process plugins).
