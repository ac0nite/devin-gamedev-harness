# Замеры: снижение расхода токенов harness

Методика — [SPEC.md](SPEC.md#методика-замера-обязательна-для-всех-задач).
Пустая ячейка = `pending`. Цифры — только из реальных прогонов.

## Окружение

| Поле | Значение |
|---|---|
| Тестовый проект | `/Users/andrey.sachuk/ZooWorldPrototype` (`UnityProject/`, Unity 6000.6.2f1) |
| Подключение harness | symlink `UnityProject/Packages/com.ac0nite.devin-harness` → рабочая копия `feature/token-budget`; пакет `Embedded`; `requiredPlugins` — `source: local` (Apply через `DevinConfigWindow.Apply` в живом Editor) |
| Версия Devin | `devin 3000.14.30825 (7954ab9c3b54)` |
| Модель | SWE-2 High (`swe-2-high`), одинаково во всех прогонах |
| Режим прав | `smart` (`session/set_mode`), одинаково во всех прогонах |
| Способ прогона | `devin acp` + authenticate (`meta.api_key`), а не `devin -p`: CLI не принимает `windsurf_session`-креды этого аккаунта («not on a Devin deployment»). Метрики — `_cognition.ai/agent_stopped` `responseDimensions` (кумулятивные input/output без кэша) и последний запрос `usage` |

Фон, не относящийся к harness: `ZooWorldPrototype/AGENTS.md` = 57 591 байт
(> 16 384) — обрезается Devin при загрузке. Не меняется, одинаков во всех
прогонах.

## Статика (`audit.py budget`)

| Точка | Коммит | P-default always-on, байт | P-rider, байт | P-full, байт | Σ description, симв. |
|---|---|---|---|---|---|
| Исходно (T02) | c174cc7 | 10 021 | 14 375 | 18 331 | 25 705 (93 описания, >500 — 11) |

P-zoo (9 плагинов ZooWorld): always-on 11 823 байт
(`unity-baseline` 10 021 + `process-story` 1 802); 59 описаний,
Σ 19 373 символа. Полный вывод: `Logs/budget-t02-head.txt`.

## Динамика (`/harness-test`, медиана [min–max])

input/output/total — кумулятивные токены сессии без кэша
(`responseDimensions`); `ctx` — контекст последнего запроса
(`result.usage.inputTokens`, ближайший аналог «размер контекста»);
`cached` — кумулятивные cached read tokens. По 3 прогона на точку,
логи `Logs/harness-test/`, все прогоны завершились `DONE`.

| Точка | Профиль | input | output | total | время, с | tool calls |
|---|---|---|---|---|---|---|
| base | P-default | 20 788 [5 883–43 610] | 3 627 [2 991–4 379] | 24 415 [8 874–47 237] | 39 [25–41] | 13 [13–16] |
| base | P-rider | 16 108 [8 512–28 073] | 4 931 [3 299–7 502] | 21 039 [11 811–35 575] | 56 [27–72] | 22 [17–23] |
| base | P-full | 14 470 [13 045–34 095] | 7 285 [6 879–7 421] | 21 755 [19 924–40 974] | 87 [56–91] | 22 [21–23] |
| base | P-zoo | 21 088 [3 144–34 795] | 4 995 [3 877–7 286] | 26 083 [7 021–42 081] | 35 [29–68] | 13 [12–16] |

Дополнительные метрики (медиана [min–max]):

| Точка | Профиль | ctx, токены | cached input, токены |
|---|---|---|---|
| base | P-default | 26 227 [25 928–28 209] | 132 480 [73 216–152 512] |
| base | P-rider | 34 724 [30 110–38 924] | 200 576 [196 416–401 856] |
| base | P-full | 51 259 [50 991–52 829] | 432 704 [430 272–458 432] |
| base | P-zoo | 36 876 [35 856–41 152] | 195 264 [148 800–222 976] |

Замечания к прогонам: в P-rider и P-full агент реально вызывал
`mcp__rider__rename_refactoring` для шага 4; вызовы возвращали
`ok:false`/`no_renamable_symbol` (scratch-файлы не входят в открытый
у Rider solution), но сами вызовы и их контекст засчитаны в замере.
Все 12 сессий удалены после прогонов, scratch и артефакты убраны.

## Сверка правил (R1)

pending

## Вердикты

| Задача | Эффект | Решение |
|---|---|---|
