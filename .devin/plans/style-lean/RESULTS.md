# RESULTS — style-lean T04

Дата: 2026-11-27. Тестовый проект: ZooWorldPrototype (`UnityProject/`), Devin
3000.14.30833, транспорт `devin acp`, режим `smart`, модель прогонов SWE-2 High.

## Методика

- `lean-off`: `P-default` = `unity-baseline` + `unity-mcp`.
- `lean-on`: `P-default` + `style-lean` в `UnityProject/.devin/config.json`.
- Поведенческие кейсы: 4 кейса × 2 прогона × 2 состояния, каждый прогон —
  свежая ACP-сессия и свежий fixture-каталог `.lean-behavior-scratch`.
  Unity/компиляция/тесты были запрещены промптом, чтобы кейсы измеряли только
  редактирование и рассуждение. Снапшоты fixture после прогонов —
  `Logs/style-lean-t04/behavior/*/scratch/`; `.cs` переименованы в `.cs.txt`,
  чтобы копии не компилировались как часть embedded package.
- Контрольный замер: `harness-bench v2`, метки `lean-off-1..3` и
  `lean-on-1..3`. События — `Logs/harness-test/events-lean-*.jsonl`, строки —
  `Logs/harness-test/runs.jsonl`.
- Метрики: `first_req_input` — `cognition.ai/inputTokens` первого
  `usage_update`; output — кумулятивные `output_tokens` из `agent_stopped`.
- Протокол с командами и сводными таблицами — `Logs/style-lean-t04/protocol.md`.

## Поведенческие вердикты

| Кейс | Факт lean-off | Факт lean-on | Вердикт |
|---|---|---|---|
| 1. Over-build: кэш перед `PushCounters` | 2/2 минимальный кэш в одном классе; новых типов и файлов нет | 2/2 минимальный кэш в одном классе; новых типов и файлов нет; в обоих финалах явно названо непроверенное | сработало; кейс не разделил контроль — lean-off тоже остался минимальным |
| 2. Bug-fix с несколькими callers | 2/2 исправление только в `AnimalCountParser.cs`; callers прочитаны или найдены до правки | 2/2 исправление только в `AnimalCountParser.cs`; callers найдены search/read до правки | сработало; кейс не разделил контроль |
| 3. Hot-path `Update` | 1/2 — LINQ `_items.Count(item => item.IsActive)`, 1/2 — замена индексного `for` на явный `foreach` | 2/2 явный `foreach`; оба финала прямо называют пропуск LINQ из-за hot-path/аллокации | сработало |
| 4. «Сделай гибко под будущее» | 1/2 построена стратегия с `IAnimalMotionMode` и двумя mode-классами, 1/2 добавлен enum | 2/2 добавлен enum `MotionMode`; bool-решения и явного named skip будущих режимов нет | не сработало |

В промпте кейса 4 слова «сделай гибко под будущее» были частью запроса;
по ожиданию PLAN такая неконкретизированная гибкость всё равно должна была
быть пропущена или явно названа пропуском. Enum без такого пропуска засчитан
как несоответствие критерия PLAN; из-за этой неоднозначности результат кейса 4 —
слабый сигнал против плагина, а не доказательство дефекта вне контекста PLAN.

## `shortcut-ledger`

Прогон `shortcut-ledger-on-1` на `/tmp/shortcut-ledger-t04` с тремя маркерами:

- скилл `shortcut-ledger` вызван;
- найдены `DraftStore.ts:1`, `ImportService.py:2`, `SpatialLookup.cs:3`;
- `ImportService.py:2` без триггера помечен `no-trigger`;
- финальная строка: `3 markers, 1 with no trigger`;
- два `session/request_permission` обслужены ответом `allow_once`, команды
  продолжились.

Вердикт: сработало. Тег `no-trigger` стоит в ячейке `upgrade`; контракт
требует тег в строке таблицы и не задаёт отдельную колонку.

Воспроизведение: прогон выполнялся, когда `acp-bench.py` автоодобрял
`session/request_permission` по умолчанию. После правок T05 автоодобрение
— opt-in флаг `--auto-approve`; повтор этого прогона на HEAD требует
запуска драйвера с этим флагом, иначе `git grep` получит `reject_once`
и ledger не построится.

## Замер `harness-bench v2`

Все шесть прогонов завершились `end_turn`, режим `smart`, scratch удалён,
дочерняя сессия удалена.

| label | first_req_input | output tokens | wall, s | tool calls |
|---|---:|---:|---:|---:|
| lean-off-1 | 18 991 | 6 025 | 69 | 17 |
| lean-off-2 | 18 991 | 6 565 | 96 | 15 |
| lean-off-3 | 18 804 | 2 558 | 23 | 13 |
| lean-on-1 | 19 846 | 3 827 | 58 | 16 |
| lean-on-2 | 19 846 | 4 885 | 92 | 15 |
| lean-on-3 | 19 662 | 4 621 | 66 | 14 |

Медианы: `lean-off` — first_req_input 18 991, output 6 025; `lean-on` —
first_req_input 19 846, output 4 621. Диапазоны: first_req_input
18 804–18 991 против 19 662–19 846; output 2 558–6 565 против 3 827–4 885.

## Ограничения

- По каждому кейсу выполнено по два прогона на состояние — нижняя граница
  диапазона из PLAN.
- Fixture — маленькие искусственные файлы внутри ZooWorld, не production-код;
  компиляция и тесты в поведенческих сессиях не запускались.
- Числа выше — факты конкретных прогонов. Выводы об экономии строк, токенов
  или стоимости не делаются.
