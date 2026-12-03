# CodeNav — навигация по индексу кода (tools-codenav)

Семантическая навигация по C# без живого IDE. Единственная точка входа —
read-only wrapper `scripts/codenav_cli.py` (выбирает живой бэкенд,
отсекает destructive). MCP не регистрируется; прямые вызовы бинарей
бэкендов запрещены.

## Иерархия

`rider_nav.py` (живой Rider + ide-rider) → `codenav_cli.py` (живой
индекс) → grep. `mcp__rider__*` — не baseline.

## Правила

- `--project` обязателен (abs path); inference по cwd запрещён.
- Перед переименованием/удалением символа — `usages` по иерархии, а не
  только grep.
- «Сколько» — count-форма операции; файлы ради числа не читать.
- «0 usages» ≠ мёртвый код: UnityEvent/SerializeField/сцены/рефлексия/
  DI-регистрации (`builder.Register<T>()` у `LifetimeScope`) вне индекса.
- Freshness: stale/partial/pending или отсутствие полей — запрет вывода
  о мёртвом коде. Индекс не заменяет сборку.
- `unsupported` — нет операции у бэкенда; не обходить прямым вызовом.

Процедуры: `/tools-codenav:codenav-navigating`,
`/tools-codenav:codenav-setup`.
