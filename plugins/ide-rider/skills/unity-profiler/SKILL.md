---
name: unity-profiler
description: >
  Профайлинг Unity через Rider MCP: данные Unity Profiler из живой связки Rider + Editor —
  тайминги кадров, GC-аллокации, горячие точки, стек вызовов, агрегация по кадрам. Триггер:
  «тормозит», «фризы», «кадр долгий», «что аллоцирует», «профилируй». Требуются активированный rider MCP (devin mcp enable rider), живой Rider
  с солюшеном и подключённый Editor с кадрами в Profiler; без них данных нет —
  ответы по коду (unity-performance).
triggers:
  - user
allowed-tools:
  - read
  - grep
  - mcp__rider__unity_profiler_overview
  - mcp__rider__unity_profiler_frame
  - mcp__rider__unity_profiler_analyze
activation:
  class: manual
  priority: 40
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Unity Profiler via Rider MCP

Три инструмента сервера `rider` отдают данные Unity Profiler, собранные в связке
Rider + Unity Editor (плагин Rider Unity). Это реальные замеры, а не рассуждения
по коду: сначала смотреть данные, потом делать выводы.

Предусловия: Rider запущен с открытым проиндексированным солюшеном, Unity Editor
подключён к Rider, в окне Profiler записаны кадры (Play Mode с включённой записью).
Без связки инструменты вернут пустой результат — тогда отвечать по коду и ссылаться
на `unity-performance` для методики оптимизации.

## Выбор инструмента

| Вопрос | Инструмент | Ключевые аргументы |
|---|---|---|
| Какие кадры худшие? Общая картина сессии? | `unity_profiler_overview` | `thresholdMs`, `sortBy`, `limit` |
| Что дорого в конкретном кадре? | `unity_profiler_frame` | `frameIndex`, `threadName`, `limit` |
| Стек вызовов конкретной функции в кадре | `unity_profiler_frame` + `focusOn` | `focusOn="PlayerLoop/Update/EnemyManager.Update"` |
| Что дорого стабильно по многим кадрам? | `unity_profiler_analyze` | `startFrame`, `limit`, `snapshotLimit` |
| Кто аллоцирует? | любой из трёх с `sortBy="memory"` | — |

Всем инструментам передавать `rootFolder` — каталог с `.sln`.

## Пайплайн

1. `unity_profiler_overview(sortBy="duration")` — перцентили p50/p95/p99 приходят
   инлайном; в ответе также `filePath` (TSV с детализацией по кадрам),
   `startFrameId` и `framesWritten`. Валидные индексы кадров —
   диапазон `[startFrameId, startFrameId + framesWritten - 1]`. Читать TSV через
   `read(file_path=<filePath>, limit=200)`; `grep` — чтобы найти самые тяжёлые
   строки по колонке длительности. Худший `frameIndex` из TSV — вход для шага 2.
2. `unity_profiler_frame(frameIndex=<индекс из TSV>)` — метаданные кадра и топ
   хотспотов по имени функции; у каждого хотспота есть полный путь стека.
3. `unity_profiler_frame(frameIndex=..., focusOn=<функция или путь из шага 2>)` —
   стек конкретной функции: предки от корня к цели и её непосредственные дети.
4. `unity_profiler_analyze()` — только для steady-state вопросов («какой скрипт
   дороже всех суммарно»): самый тяжёлый инструмент, тянет до `snapshotLimit`
   полных снапшотов кадров из Editor. Снизить `snapshotLimit`/`limit` или поднять
   `timeout`, если пришло `timedOut: true`.

## Правила

- Выводы о производительности — только по возвращённым данным: указывать
  конкретные ms, frameId и пути стека из ответа.
- `sortBy="memory"` — для охоты за аллокациями (GC): переключает сортировку
  хотспотов и overview на наибольшие аллокаторы.
- `focusOn` принимает имя функции (`EnemyManager.Update`) или полный путь из
  хотспота — путь точнее при перегрузках и одноимённых методах.
- Таймаут отменяет операцию и возвращает `timedOut: true` с пустыми данными —
  это не «нет данных»: повторить с большим `timeout` или меньшим объёмом.
- Связать находку с кодом через `rider-navigating` (`search_symbol` /
  `find_usages` по имени функции), а не ручным поиском.
- Оптимизационные рекомендации давать по `unity-performance`; этот скилл —
  только про сбор и чтение данных профайлера.
