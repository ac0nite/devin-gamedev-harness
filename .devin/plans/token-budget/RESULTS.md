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
| T03 | be7bdbb + правки по ревью | 2 996 | 7 350 | 11 306 | 26 053 (94 описания, >500 — 11) |
| T04 | ce249f9 + правки по ревью | 2 996 | 6 102 | 9 542 | 26 053 (94 описания, >500 — 11) |
| T05 | рабочее дерево | 2 996 | 6 102 | 9 542 | 23 324 (94 описания, >500 — 0) |
| T06 | рабочее дерево | 2 996 | 6 102 | 9 542 | 23 331 (94 описания, >500 — 0; +7 к T05 — ревью-правка 457d826 к `unity-dod-architecture`, не T06) |

P-zoo исходно (9 плагинов ZooWorld): always-on 11 823 байт
(`unity-baseline` 10 021 + `process-story` 1 802); 59 описаний,
Σ 19 373 символа. Полный вывод: `Logs/budget-t02-head.txt`.

P-zoo после T03: always-on 4 798 байт
(`unity-baseline` 2 996 + `process-story` 1 802); 60 описаний,
Σ 19 721 символа. Полный вывод: `Logs/budget-t03-head.txt`.

P-zoo после T04: always-on 4 509 байт
(`unity-baseline` 2 996 + `process-story` 1 513); описания без
изменений. Полный вывод: `Logs/budget-t04-head.txt`.

P-zoo после T05: always-on без изменений (4 509 байт); Σ описаний
снизилась пропорционально переписанным — полный вывод:
`Logs/budget-t05-head.txt`.

T05 переписаны до ≤ 400 символов (было > 500): `unity-dod-architecture`
869 → 375, `rider-refactoring` 855 → 398, `rider-debugging` 770 → 373,
`ui-toolkit-binder` 648 → 367, `rider-finding-tests` 549 → 393,
`rider-connect` 534 → 352, `unity-so-architecture` 531 → 370,
`rider-navigating` 529 → 397, `unity-feature-scaffold` 522 → 350,
`unity-profiler` 521 → 381, `unity-game-feel` 510 → 353. `audit.py
validate` выдаёт WARN при description > 500 (не error — апстрим-
синхронизации не должны ломать проверку); формат новых описаний —
«что делает + когда вызывать + триггер-фразы». AC-3 выполнен.

Размеры AGENTS.md после T04 (с правками по ревью): `ide-rider`
4 354 → 3 106, `lib-mirror` 2 154 → 1 927, `process-story`
1 802 → 1 513.

T06: `model: swe` во frontmatter `process-verify/agents/reviewer.md`
и `plan-reviewer.md` (поле — subagents.mdx, «Custom Subagents →
Frontmatter Fields»). В `general-guideline` добавлен предписанный
раздел гайда «5. Экономия токенов» — выбор модели (Fusion/`swe`/`opus`),
одна задача — одна сессия, `/context`, `/compact`, `/usage`,
`/session-stats`, `subagent_explore` вместо `subagent_general`;
только факты со ссылками на разделы docs.devin.ai/cli. Строка
добавлена в таблицу COOKBOOK.md. Always-on статика не изменилась:
пины живут во frontmatter агентов (не в descriptions), раздел — в
теле скилла (грузится только при вызове).

AC-5 (T06): `swe` разрешён в организации — `/model swe` в ACP-сессии
резолвится в `swe-2-high` без ошибки (currentValue в
`config_option_update`). Прогон `t06-review-2` (P-zoo, smart,
review-gate на диффе HEAD `210957f` ZooWorld): субагент
`process-verify:reviewer` спавнился и отработал, вердикт `gate
passed`; событие `subagent_started` несёт `"model": "SWE-2 High"` —
лейбл резолюции `swe`, совпадает с моделью родителя, поэтому
`/session-stats` их не разделяет (одна строка Model). Доказательство
самого пина: пробный прогон `t06-review-pin` с временным
`model: swe-1-7-medium` → `subagent_started.model` = `"SWE-1.7
Medium"` (логи `Logs/harness-test/events-t06-review-{2,pin}.jsonl`,
сессии удалены). Побочка: `t06-review-pin` умер на
`resource_exhausted` — недельная квота аккаунта исчерпана посреди
ревью; метрика добыта до падения.

T07: `catalog.json mcpServers[]` получил поле `disabledTools`
(массив строк; проверка в `audit.py validate`, проброс через
`WriteUrlMcpServer`/`WriteUnityMcpServer` в
`.devin/mcp_config.local.json` с сохранением машинно-локального url и
чужих полей; 4 новых EditMode-теста, `DevinHarness` — 43 passed, лог
`Logs/test-editmode-t07.txt`). Rider: записано 49 имён (UE/CMake/
dotTrace, VCS-in-IDE, низкоуровневая отладка, роутер `execute_tool`,
файловые дубли, прочее без ссылок из скиллов) — живой список 97 → 48.
Unity не изменён (решение пользователя: не трогать). Mirror:
glob-инжект на `*.cs` 10 378 → 5 268 Б (−49%): `mirror-conventions.md`
4 065 → 3 829 (дедуп двух строк с `mirror-security.md`),
`mirror-security.md` 1 339 → 1 439 (+слитая sender-фраза), таблица
deprecated API (4 974 Б) сжата до 4 861 Б и перенесена из
glob-правила в `skills/mirror-migrate/references/deprecated-api.md` —
читается по требованию скилла и по ссылке из PostToolUse-хука; запрет
остался always-on строкой в `AGENTS.md` (1 927 → 1 933 Б, обновление
путей). Ссылки обновлены в `AGENTS.md`, обоих хуках, `mirror`,
`mirror-migrate`, `mirror-docs`, `mirror-components`; контракт
`.devin/skills/mirror-update` правлен — таблица живёт в references,
регенерация её не вернёт в `rules/*.md`. В `mirror-docs` — готовый
фрагмент `disabledTools` для пользовательского DeepWiki-конфига
(применяет пользователь сам, сервер не из `catalog.json`). Вывод
`audit.py budget` — `Logs/budget-t07-head.txt`; glob-правила budget
не считает (метрика — прямые байты файлов выше).

T09: новый плагин `style-terse` (эксперимент, не в `default`) —
`AGENTS.md` 1 488 Б (лимит ≤ 1 500), `references/anti-slop.md`
(таксономия AI-паттернов + стоп-лист, по ссылке из AGENTS.md),
`SOURCE.md` (источник — `softaworks/agent-toolkit` @ 3027f20, MIT,
скилл `writing-clearly-and-concisely`; взяты правила Странка §10–13 и
структура таксономии, стоп-лист написан заново на русском —
`signs-of-ai-writing.md` под CC BY-SA не брали). Запись в
`catalog.json`; профиль `P-terse` = `P-default` + `style-terse`
добавлен в `acp-bench.py`. Always-on `P-default`/`P-rider` не
изменились; `P-full` вырос до 13 376 Б (с `tool-rtk` и `style-terse`),
вывод `audit.py budget` — `Logs/budget-t09-head.txt`.

Правки по ревью bf16fa7: `P-full` в `acp-bench.py` собирается из
`catalog.json` (plugins + libraries) — определение совпадает с
`audit.py budget`; до правки список был захардкожен без `tool-rtk`
и `style-terse`. Добавлена метрика `first_req_input` (`inputTokens`
первого `usage_update`) — в сводке прогона строка «ctx первого
запроса»; прогонов после правки не было, цифры точек не менялись.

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
| t03 | P-default | 5 046 [4 142–21 356] | 5 672 [2 245–6 121] | 10 718 [10 263–23 601] | 35 [16–44] | 14 [13–15] |
| t04 | P-rider | 28 541 [20 337–47 665] | 7 520 [5 575–8 537] | 37 078 [25 912–55 185] | 63 [38–65] | 22 [20–22] |
| t05 | P-full | 41 786 [17 164–111 356] | 7 522 [6 697–7 660] | 49 308 [23 861–119 016] | 53 [36–54] | 25 [23–26] |
| t08 rtk-off | P-default | 24 162 [14 081–33 490] | 1 056 [840–1 192] | 25 218 [15 273–34 330] | 9 [9–11] | 6 [6–6] |
| t08 rtk-on | P-rtk | 13 243 [6 220–23 731] | 1 059 [1 051–1 701] | 14 302 [7 921–24 782] | 21 [12–30] | 5 [5–9] |
| t09 style-off | P-default | 16 429 [13 655–38 851] | 3 814 [3 600–6 242] | 22 671 [17 469–42 451] | 31 [26–49] | 14 [13–15] |
| t09 style-on | P-terse | 7 135 [6 824–23 681] | 2 845 [2 500–3 545] | 10 680 [9 669–26 181] | 19 [18–22] | 14 [13–14] |

Дополнительные метрики (медиана [min–max]):

| Точка | Профиль | ctx, токены | cached input, токены |
|---|---|---|---|
| base | P-default | 26 227 [25 928–28 209] | 132 480 [73 216–152 512] |
| base | P-rider | 34 724 [30 110–38 924] | 200 576 [196 416–401 856] |
| base | P-full | 51 259 [50 991–52 829] | 432 704 [430 272–458 432] |
| base | P-zoo | 36 876 [35 856–41 152] | 195 264 [148 800–222 976] |
| t03 | P-default | 28 363 [23 507–28 446] | 116 800 [83 584–139 584] |
| t04 | P-rider | 41 731 [33 852–41 973] | 346 944 [203 712–400 448] |
| t05 | P-full | 54 770 [54 680–55 006] | 493 312 [415 424–519 168] |
| t08 rtk-off | P-default | 24 419 [24 379–24 757] | 60 416 [52 736–115 328] |
| t08 rtk-on | P-rtk | 23 669 [23 067–23 727] | 78 016 [18 176–113 792] |
| t09 style-off | P-default | 26 619 [26 124–28 621] | 124 160 [97 536–131 648] |
| t09 style-on | P-terse | 25 240 [24 258–25 991] | 104 640 [82 432–105 664] |

First-request input (`inputTokens` первого `usage_update`, метрика
детерминирована — разброс между прогонами точки = 0, поэтому одно
значение на точку):

| Точка | Профиль | first-req input, токены |
|---|---|---|
| base | P-default | 20 232 |
| base | P-rider | 19 539 |
| base | P-full | 32 199 |
| base | P-zoo | 29 681 |
| t03 | P-default | 18 801 |
| t04 | P-rider | 21 273 |
| t05 | P-full | 33 084 |
| t07 disabledTools off | P-rider | 20 817 |
| t07 disabledTools on | P-rider | 20 817 |
| t08 rtk-off | P-default | 18 349 |
| t08 rtk-on | P-rtk | 18 840 |
| t09 style-off | P-default | 18 804 |
| t09 style-on | P-terse | 19 209 |
| wt-контроль (c174cc7) | P-default | 20 251 |

Контроль методики 2026-11-22 (`wt-t03-base`, worktree c174cc7,
P-default): замер дал 20 251 вместо ровно 20 232 (+19) — по критерию
T10 методика признана невалидной, пары T03–T05 не снимались, вердикты
не перевыпущены (решение пользователя: стоп). Воспроизведение
контекста точное: набор команд и их описания в
`available_commands_update` идентичны прогону `base-P-default-1`,
контент P-default на c174cc7 равен контенту на момент T02 (T01/T02
плагинов профиля не меняли). Смещение +19 — дрейф среды, а не
контекста: Devin обновился 3000.14.30825 → 3000.14.30833 между
замерами; вторая возможная причина — промпт исходного драйвера
`/tmp/harness-bench-run.py` мог отличаться от `BENCH_PROMPT`
`acp-bench.py` (файл удалён, проверить нельзя). Сдвиг равномерный
для всех прогонов одной среды — парные дельты он формально не портит,
но критерий контроля требовал точного совпадения. Лог —
`Logs/harness-test/events-wt-t03-base.jsonl`.

Оговорка о валидности: точки сняты на разных коммитах и под разными
версиями Devin; промпт бенча и набор инжектируемых инструментов между
base и t04/t05 дрейфовали (см. сверку claims) — дельты к старому
base смешивают эффект задачи с дрейфом бенча и среды. t03 P-default
18 801 против base 20 232 (−1 431) согласуется со статикой
(−7 025 Б), но содержит тот же дрейф. Вердикт-пересчёт по этой
метрике остаётся `pending`: рабочий вариант для T10 — перемер всех
точек заново под одной версией Devin с новым эталоном base (правило
SPEC: при дрейфе base перемеривается на актуальном коммите).

Замечания к прогонам: в P-rider и P-full агент реально вызывал
`mcp__rider__rename_refactoring` для шага 4; вызовы возвращали
`ok:false`/`no_renamable_symbol` (scratch-файлы не входят в открытый
у Rider solution), но сами вызовы и их контекст засчитаны в замере.
Все 12 сессий удалены после прогонов, scratch и артефакты убраны.

T03: 3 прогона `t03-default-1..3` (P-default, rider off), все `DONE`,
сессии и scratch удалены; логи `Logs/harness-test/events-t03-*.jsonl`.
Риск-проверка стиля — отдельная сессия `t03-style` (тот же движок,
кастомный промпт: MonoBehaviour с `[SerializeField]` без подсказок по
стилю): агент вызвал скилл `unity-csharp-style` до записи файла и
выдал `_camelCase`-поля, block-scoped namespace, `{}` у одиночного
`if`, Allman-скобки, явные модификаторы — правила из скилла
подгружаются при записи `.cs`.

T04: 3 прогона `t04-rider-1..3` (P-rider, живой Rider MCP
2026.3.0.1), все `DONE`, сессии и scratch удалены; логи
`Logs/harness-test/events-t04-*.jsonl`. Агент реально вызывал
`mcp__rider__rename_refactoring`/`move_type_to_namespace` в прогонах
1 и 3 (как в base: scratch вне открытого солюшена → `ok:false`),
в прогоне 2 — текстовые правки (вызова rider-инструмента не было);
диапазон t04 [20 337–47 665] перекрывает base [8 512–28 073] —
«в пределах шума», дельта статики −1 558 Б недостижима по критерию.

T05: 3 прогона `t05-full-1..3` (P-full, живой Rider MCP), все `DONE`,
сессии и scratch удалены; логи `Logs/harness-test/events-t05-*.jsonl`.
Rider-инструменты реально вызывались во всех трёх прогонах
(`rename_refactoring`, в прогоне 1 — и `move_type_to_namespace`).
Диапазон input t05 [17 164–111 356] перекрывает base [13 045–34 095] —
«в пределах шума»; дельта статики описаний −2 729 симв.
(~−700 ток) недостижима по критерию.

T07: прогоны `t07-rider-base` и `t07-rider-disabled` (P-rider, живой
Rider MCP 2026.3.0.1, один коммит и одна среда — дрейф исключён),
оба `DONE`, сессии и scratch удалены; логи
`Logs/harness-test/events-t07-*.jsonl`. First-request input
одинаков: 20 817 = 20 817 — сокрытие 49 инструментов (≈93.6 КБ
tool-list схем) не меняет отчитываемый `inputTokens`: MCP-схемы в
него не входят (в `available_commands_update` — только
скиллы/команды, идентичны в обоих прогонах; скрытие доказано
независимо — см. AC-6 ниже). AC-6 выполнен: probe-сессия
`t07-ac6-probe` — `mcp_list_tools` по rider вернул ровно 48 имён
(ни одного скрытого), прямой вызов `mcp__rider__execute_tool`
отклонён с `Tool 'execute_tool' is disabled on server 'rider'`,
контрольный `mcp__rider__search_text` отработал (`PROBE:
execute_tool=not_available search_text=ok`). Замер `inputTokens`
запроса после первого обращения к `.cs` в проекте с Mirror —
`pending`: ZooWorld Mirror не использует, подходящего проекта нет.

T08: задача `rtk-bench v1` (exec-only, шесть read-only команд с
длинным выводом; стандартный `harness-bench v2` запрещает exec и
для rtk бесполезен — текст согласован с пользователем 2026-11-23).
Профили `P-default` (off) и `P-rtk` (= P-default + `tool-rtk`, on)
через `acp-bench.py --prompt rtk-bench`, логи
`Logs/harness-test/events-rtk-{off,on}-*.jsonl`. Хук реально
срабатывает: в on-прогонах команды идут через абсолютный путь
`~/.local/bin/rtk` (видно в `rawInput`), цепочки `&&`/`|` частично
подменяются по сегментам — сегменты `find|wc` остаются сырыми, потому
что у rtk нет фильтра для `wc` (rewrite вернул не-rewrite; `wc` в
белом списке есть), `find|head` переписываются.

Эффект по сырым байтам tool-output (сумма `content[].text` по
вызовам прогона): off — 58 071 Б [56 361–66 228], on — 49 402 Б
[36 772–49 534], медианы −15%. Сам rtk за эти же команды отчитался
`rtk gain`: 32 команды, input 17.4K → output 12.9K токенов,
saved 4.5K (25.8%); JSON — `rtk gain --format json` (флага
`--json` в rtk 1.2.0 нет). По сессионным токенам дельты нет:
output-медианы равны (1 056 vs 1 059 — модельный вывод rtk не
сжимает, экономия только на tool-output → input), input и total
шумят в разы больше дельты (разброс ×3–4 на точке). First-request
input on − off = +491 токен — цена `AGENTS.md` + хук-обвязки
`tool-rtk` в каждой сессии: плагин отрабатывает свой контекст
только на задачах с большим exec-выводом; на rtk-bench v1
(~45–60 КБ tool-output) экономия ≈4.5K токенов input против
+491 постоянного — точка окупаемости реальная, но на малой задаче
уже в шуме.

Deny-риск по плану проверен первым (логи `events-t08-rtk-deny`,
`events-t08-push-force`, `events-t08-deny-probe`): первый вариант
хука обходил `Exec`-deny — Devin сверяет права с УЖЕ подменённой
командой (`rtk git push` не матчит `Exec(git push)` — Exec это
prefix-match), поэтому финальный хук подменяет только команды из
белого списка read-only; deny-команды проходят движок
неизменёнными и отклоняются как без хука (`git push --dry-run`,
`git commit --dry-run --allow-empty`, `git fetch --dry-run` —
denied). Обнаруженное побочно (не дефект плагина — воспроизводится
без хука): семантика `Exec()` Devin не покрывает часть форм —
`git push --force --dry-run` и `git config user.name` выполнились
без deny и без judge, несмотря на deny-правила `Exec(git push
--force)`/`Exec(git config)`; `git stash list` разрешён user-level
`allow: Exec(git stash)`, который перебивает repo-deny. Это
оговорка к repo-конфигу ZooWorld и user-конфигу, не к хуку —
флаг для отчёта.

Установка (одно подтверждение): `DevinRtk.Install` прогнан из
живого Editor `unity command eval` — вендоренный `install.sh`
скачал v1.2.0, проверил SHA-256, положил в `~/.local/bin`,
`Verify` (version + `gain` + `rewrite` коды 0/3) — OK; лог
`UnityProject/Logs/rtk-install-*.log`. Статус-строка и кнопка
«Удалить rtk» — в строке плагина меню; Windows-поток (zip +
checksums.txt, `%LOCALAPPDATA%/devin-harness/bin`) реализован,
проверку на Windows не снимал. AC-7 (нет rtk → no-op): хук выходит
0 без вывода при отсутствии `rtk`/`jq` — проверено локально
подменой путей. EditMode: 34/34 зелёные (в т.ч. новые
`DevinRtkTests`), живой `unity command eval`: `FindBinary` →
`~/.local/bin/rtk`, `verify=OK`.

T09: 3+3 прогона стандартного `harness-bench v2` (`style-off` =
P-default, `style-on` = P-terse = P-default + `style-terse`), один
коммит и одна версия Devin (3000.14.30833), логи
`Logs/harness-test/events-style-{off,on}-*.jsonl`. Решающая метрика —
output-токены: медиана 3 814 → 2 845 (−25%), диапазоны не
пересекаются (max on 3 545 < min off 3 600) — по критерию методики
эффект засчитан. First-request input 18 804 → 19 209 (+405 ток —
цена `AGENTS.md` 1 488 Б в каждой сессии). Кумулятивный input и total
— в шуме (диапазоны пересекаются); tool calls совпадают (14 ≈ 14);
ctx on ниже (медиана −1 379) согласуется с уменьшением output.
Подтверждение поведения по тексту агента (`agent_message_chunk`,
суммарные символы): off 143/358/509, on 133/303/67 — направление
совпадает, выборка мала. Видимый ответ бенча принудительно сведён к
«DONE», поэтому дельта — в основном промежуточная наррация и
tool-обвязка; эффект на прозу по этому бенчу недооценивается. AC-8:
A/B-результат записан; решение «в default / опционально / удалить»
остаётся за пользователем (R5 — плагин только в `catalog.json`).

## Сверка правил (R1)

### T03 (`Logs/claims-t03.txt` против `Logs/claims-base.txt`)

Убранные из `unity-baseline/AGENTS.md` claim'ы — где живут теперь
(скиллы указаны те, на которые ядро ссылается):

| Claim (строка base) | Теперь |
|---|---|
| «Всегда сначала `unity status`…» (:16) | ядро, укорочено; детали — `unity-cli-live-workflow` |
| «`readonly` на полях…» (:61) | `unity-csharp-style` дословно |
| «Одиночные вложенные операторы — всегда в `{}`» (:79) | `unity-csharp-style` дословно |
| «Не использовать `[FormerlySerializedAs]`…» (:91) | `unity-csharp-style` дословно |
| «`ThrowIfNull` не использовать…» (:94) | `unity-csharp-style` дословно |
| «Поля для Inspector — только `[SerializeField] private`…» (:103) | ядро дословно |
| «`LateUpdate` запрещены» (:107) | ядро (слито со строкой кэширования в `Awake`/`Start`) |
| «Только New Input System / `Input.GetKey*` не использовать» (:108–109) | ядро дословно |
| «Unity API — только из main thread; обращения из фоновых потоков запрещены» (:113–114) | ядро дословно (возвращено правкой по ревью) |
| «Visual Scripting для логики не использовать…» (:117) | ядро дословно |
| «Коммиты без трейлеров…» (:133) | ядро дословно |
| «Не заявлять о тестах/проверках…; вывод команд в `Logs/`» (:138) | ядро укорочено + `unity-cli-live-workflow`:50 |

Не-claim строки, убранные из ядра (CLAIM_RE их не считал, фиксирую
отдельно): раздел «Стиль C#» целиком (эталон cleanup, .editorconfig/
.csharpierrc, форматирование, syntax style, naming, отклонения,
Unity-ограничения) — в `unity-csharp-style` дословно; «Конфигурация»
(SO вместо `const`, скоуп, дефолты) — в `unity-so-architecture`
Rules на английском (подходит по смыслу; из скиллов unity-baseline
подходящего нет), в ядре — строка-ссылка с сутью правила;
«Физика/коллизии — PlayMode» — покрыто `unity-cli-live-workflow`:71,
`unity-test-runner`, `process-verify:verify`:37; перечень полей
`ProjectConfig.yaml` — опущен, ссылка на файл осталась.

Новые claim'ы: 4 дословных переноса в `unity-csharp-style` и
«Tunable behaviour constants…»/«Structural constants…» в
`unity-so-architecture`. Дрейф базы по `harness-test/SKILL.md`
(строки :153/:168/:234/:266) — следствие коммитов a0f5cd2/3bb06de
после снятия `claims-base.txt`, к T03 не относится.

### T04 (`Logs/claims-t04.txt` против `Logs/claims-base.txt`)

Claim-строки `ide-rider`, `lib-mirror`, `process-story` (в диффе
base→t04 фигурируют и убранные на T03 claim'ы unity-baseline — их
покрытие расписано в секции T03 выше):

| Claim (строка base) | Теперь |
|---|---|
| «передавать всегда: без него сервер отвечает `Unable to determine…`» (ide-rider :15) | ядро ide-rider, дословно сжато (`rootFolder` … передавать всегда) |
| «grep по идентификатору — только fallback…» (ide-rider :17) | ядро ide-rider, укорочено; условия фолбэка также в `rider-navigating` rules 1/3 |
| «заблокирован всегда, вызывать прямые инструменты по имени…» (ide-rider :37) | ядро ide-rider, укорочено; детали — `rider-navigating` rule 6 |
| «Не заявлять о тестах, ревью, профилировании…» (process-story :23) | ядро process-story, список явный (ревью-правка) |
| «Deprecated Mirror/UNet APIs are forbidden…» (lib-mirror :25) | ядро lib-mirror, дословно (та же строка, пунктуация) |

Не-claim строки, убранные из трёх AGENTS.md (фиксирую отдельно):
- ide-rider: таблицы инструментов навигации — в `rider-navigating`
  (таблица «Pick the tool»); списки readOnly/non-readOnly инструментов —
  в `references/toolset.json` (поле `readOnlyHint`, эталон живого
  сервера), в ядре — ссылка; развёрнутый разбор «Unable to determine
  the target project» — сжат до правила, процедура в `rider-connect`
  («Endpoint жив, но вызовы падают»; ревью-правка вернула в ядро
  явный шаг «rootFolder не передан → повторить с солюшеном»); «поиск
  текста — search_text/search_regex» — в ядре строкой (ревью-правка) +
  детали в `rider-navigating`; «не заменяет прогон тестов» —
  оставлено в ядре. В ядре новая таблица «задача → скилл».
- lib-mirror: «Docs source of truth» (llms.txt, `.md`-суффикс,
  DeepWiki) — в `mirror-docs` (шаги 1/3/5), в ядре — строка версионной
  семантики + ссылка; «Server-authoritative… validate all client
  input» — сжато, полный список в `rules/mirror-security.md`
  (glob-правило, грузится на `*.cs` само).
- process-story: «Создаётся при первой записи… проверить `.gitignore`»
  — в `story-loop` (:55–57); детали формата записей — `story-loop` /
  `stage-log`; «Читать перед продолжением…» — оставлено в ядре.

Новых claim'ов T04 не добавил (только переформулировки существующих);
итог 923 = база 923, но на 1 меньше T03 (924): свёртка трёх
ide-rider-правил в два. Рост до 924 на T03 — переформулировка
unity-baseline «LateUpdate»-строки, см. секцию T03.

Правки по ревью 2026-11-21: в `process-story` возвращён явный список
«тесты, ревью, профилирование» в правиле «не заявлять»; в `ide-rider`
возвращены правило текстового поиска (`search_text`/`search_regex`) и
шаг «`rootFolder` не передан → повторить с каталогом солюшена»; в
`mirror-update` контракт явно разрешает версионную политику в
`AGENTS.md` (она интерпретирует `≥96.x`-пометки всех артефактов).

Контракт регенерации lib-mirror обновлён в
`.devin/skills/mirror-update/SKILL.md` (`AGENTS.md` — без дублирования
`rules/*.md` и процедур скиллов, кроме версионной политики) — следующая
`/mirror-update` не вернёт дубли. Дрейф-сверка `/rider-check` покрывает
только `skills/*/metadata.json` — AGENTS.md repo-own, R4 не затронут.

### T05 (`Logs/claims-t05.txt` против `Logs/claims-base.txt`)

T05 переписывал только frontmatter `description` (тело скиллов не
трогалось). Расхождения — сжатые формулировки внутри описаний; строка
учитывается claims только если сама матчит CLAIM_RE:

| Claim (строка base) | Теперь |
|---|---|
| «настройках Rider или MCP только что включён» (rider-connect :7) | в описании: «сменился порт или MCP только что включён» |
| «порядок вызовов, контекст потока или факт дохода/недохода до выбранной строки — и это нельзя» (rider-debugging :6) | сжато в описании: «порядок вызовов, доход до строки — не выводится из кода и логов» |
| «MCP-сервер rider; без него — скилл unity-debugging с GameDebug-логами. Не использовать для» (rider-debugging :10) | в описании дословно-сжато; тело :78 даёт тот же фолбэк |
| «Триггер: только для продакшн-C# … при генерации новых тестов» (rider-finding-tests :5) | в описании: «Триггер: генерация новых тестов, добавление покрытия» + «только C#-символы» |
| «понимает только C#-символы» (rider-finding-tests :10) | в описании: «вызывать для не-C# языков — только C#-символы» |
| «Требуется живой MCP-сервер rider; без него — обычный grep. Не использовать для поиска текста» (rider-navigating :8) | в описании дословно-сжато (grep-фолбэк и не-текст-поиск сохранены) |
| «текстовые правки с пометкой о пропущенном IDE-шаге. Не использовать для перемещения файлов» (rider-refactoring :13) | в описании: «текстовые правки с пометкой. Не использовать для файлов, конфигов, строк, сгенерированного кода и правок без смены имён» — список сокращён, ключи конфигурации→«конфигов», строковые литералы→«строк», комментарии и логика-правки входят в «правки без смены имён» |
| «без них данных нет — ответы только по коду (см. knowledge-скилл unity-performance)» (unity-profiler :9) | в описании дословно-сжато (формулировка «данных нет» сохранена, claim не матчит CLAIM_RE — смысл тот же) |
| «Также при упоминании UXML, USS, ViewModel, UI bindings. Только для проектов» (ui-toolkit-binder :9) | в описании: «Только для UI Toolkit и смешанного UI — не для чистого UGUI» |

Не-claim детали, убранные из описаний (не считаются CLAIM_RE,
фиксирую отдельно): перечни trigger-фраз сокращены до 4–6
характерных; `unity-dod-architecture` — список ядерных классов
сокращён до 5, список терминов книги до 7 представительных;
`unity-profiler` — подробности связки Rider+Editor остались;
`unity-feature-scaffold` — «даже если пользователь просто называет
систему с нуля» опущено (смысл в «новая система»); `unity-so-architecture`
— примеры данных сокращены; `unity-game-feel` — перечень juice-эффектов
сокращён до 6; `ui-toolkit-binder` — перечень UI-экранов сокращён.
Перечень 11 переписанных — в разделе «Статика».

Claims: 923 → 919. Разница −4 = по одной сжатой claim-строке в
`rider-connect`, `rider-debugging`, `rider-finding-tests`,
`unity-profiler` (каждая — переформулировка в том же описании, см.
таблицу); новых claim'ов T05 не добавил. Остальные расхождения с
базой — уже расписанные правки T03–T04; дрейф `harness-test/SKILL.md`
(+2 строки :153/:168) — тот же, что в T03–T04.

### T07 (`Logs/claims-t07.txt` против `Logs/claims-t06.txt`)

Перенос и дедуп в `lib-mirror` (полный дифф к `claims-base` включает
уже расписанные правки T03–T06):

| Claim (строка t06) | Теперь |
|---|---|
| «Forbidden: deprecated Mirror/UNet APIs» + «Never generate or keep these…» (`rules/mirror-deprecated-api.md` :10/:12) | `skills/mirror-migrate/references/deprecated-api.md` :3/:5, дословно |
| «`requiresAuthority` demands extra validation; add optional `NetworkConnectionToClient sender = null`…» (`mirror-conventions.md` :30) | слито в `mirror-security.md` :16 — claim живёт там, sender-фраза сохранена |
| «Deprecated Mirror/UNet APIs are forbidden — see `rules/mirror-deprecated-api.md`…» (`AGENTS.md` :25) | та же строка в `AGENTS.md` :25, путь обновлён на references-файл |
| «Forbidden-API table: `rules/mirror-deprecated-api.md`» (`mirror-migrate` :22) | указатель на `references/deprecated-api.md` |

Вторая убранная строка (`mirror-conventions.md` :29, «Treat Command
parameters as untrusted input — validate on server») claim'ом не
считалась — её суть дублировала `mirror-security.md` :15. Claims
`lib-mirror`: 22 → 22; итого 920 → 920. Новый claim
`mirror-docs/SKILL.md` :54 («DeepWiki MCP в этом скилле нужен
только…») — осознанное добавление, фрагмент `disabledTools`.

### T06 (`Logs/claims-t06.txt` против `Logs/claims-t05.txt`)

T06 не в списке R7 (правил не переносил и не сокращал); сверка —
информационная. Claims: 919 → 920, +1 — новая императивная строка
в `general-guideline` («Этот раздел включай в гайд всегда — факты
про Devin CLI…»). Остальные диффы — сдвиги номеров строк
(`model: swe` в агентах, новый раздел), тексты без изменений.

## Вердикты

| Задача | Эффект | Решение |
|---|---|---|
| T03 | Статика: P-default always-on 10 021 → 2 996 Б (−70%, AC-2 пройден). Динамика смешанная: input/total медианы ниже (5 046 и 10 718), output-медиана выше (5 672 против 3 627), ctx пересекается — «в пределах шума»; критерий max(t03) < min(base) недостижим задним числом (21 356 > 5 883), добор до n=5 диапазоны только расширяет. Стиль-проверка пройдена: скилл вызывается, `_camelCase`/block-namespace/`{}` соблюдены. | Оставить сокращение ради статики — решение пользователя 2026-11-20. Откат возможен из истории до merge (T10). |
| T04 | Статика: P-rider always-on 7 350 → 6 102 Б (−17%), P-full 11 306 → 9 542 (−16%), P-zoo 4 798 → 4 509; по файлам — `ide-rider` 4 354 → 3 106, `lib-mirror` 2 154 → 1 927, `process-story` 1 802 → 1 513. Динамика P-rider «в шуме» (input-диапазоны пересекаются; rider-вызовы в прогонах 1/3, не во 2-м). R1: все claim'ы сохранены в ядрах или покрыты скиллами/rules, на которые ядра ссылаются; ревью-правки вернули три съеденных при сокращении правила. | Статика сокращена, R1 пройден — оставить; динамика в шуме как и на T03 (та же причина: дельта ≪ разброса). Решение об окончательном принятии — на T10. |
| T05 | Статика: Σ description 26 053 → 23 324 симв. (−10%), >500 — 11 → 0 (AC-3). `validate` получил WARN при description > 500 (не error — апстрим-синхронизации не должны ломать проверку). Динамика P-full «в шуме» (input-диапазоны пересекаются; rider-вызовы во всех трёх прогонах). R1: −4 claim-строки — переформулировки в тех же описаниях, таблица в разделе сверки. | Статика и контроль лимита — оставить; динамика в шуме как на T03/T04 (дельта ≪ разброса). Решение об окончательном принятии — на T10. |
| T06 | Ревьюеры закреплены на `model: swe` — детерминированная модель вместо выбора subagent-роутера; в текущей org `swe` → `swe-2-high`, совпадает с замерной моделью родителя, поэтому видимой дельты расхода нет. Механизм `model:` доказан пробным пином (`SWE-1.7 Medium` в `subagent_started.model`); боевой прогон — `subagent_started.model = "SWE-2 High"`, `gate passed`. Раздел «Экономия токенов» — в шаблоне `general-guideline` + строка в COOKBOOK. | Оставить; окончательное решение — на T10. |
| T07 | `disabledTools`: механизм + 49 скрытых имён rider — first-request input Δ0 (20 817 = 20 817): схемы MCP-инструментов в отчитываемый `inputTokens` не входят, метрической выгоды нет. AC-6 пройден (живой список 48, вызов скрытого отклонён — запрет `execute_tool` стал физическим). Mirror: glob-инжект на `*.cs` 10 378 → 5 268 Б (−49%), запрет deprecated API сохранён в `AGENTS.md` + PostToolUse-хуке, таблица читается по требованию; R1 пройден (920 → 920, все перенесённые claim'ы учтены). Динамический замер Mirror — pending (нет проекта с Mirror). | Mirror-сокращение оставить — реальная статическая экономия на каждое касание `.cs`. `disabledTools`-механизм и список rider оставить как опциональную декларативную возможность без метрической выгоды (плюс физический запрет `execute_tool`); окончательное решение — на T10. |
| T08 | `tool-rtk` реализован и замерен: хук-белый список не обходит deny (подтверждено живым deny-тестом; обход первого варианта устранён), no-op без rtk/jq, установка из меню — один диалог + проверка SHA-256 (прогнана из живого Editor). A/B `rtk-bench v1` 3+3: tool-output −15% по байтам, `rtk gain` −25.8% токенов на команду (4.5K на прогон), сессионные метрики в шуме; цена — +491 ток first-request input. Побочно найдена прореха семантики `Exec()`-deny Devin (flag-варианты и user-allow перебивают repo-deny — воспроизводится без хука, отдельная проблема конфигов, не плагина). Windows-поток реализован, не проверен. | Оставить как опциональный плагин — решение о «default/опционально/удалить» на T10 по AC-8; сырьё для решения зафиксировано. |
