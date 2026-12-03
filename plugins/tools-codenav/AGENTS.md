# CodeNav — навигация по индексу кода (tools-codenav)

Дешёвая семантическая навигация по C# в сессиях без живого IDE.
Единственная точка входа — read-only wrapper
`scripts/codenav_cli.py`: он сам выбирает живой бэкенд, транслирует
операцию в CLI бэкенда и отсекает destructive-подкоманды конструктивно.
MCP не регистрируется ни для одного бэкенда — только CLI.

## Иерархия навигации

1. `ide-rider` `rider_nav.py` — при живом Rider и включённом плагине.
2. `codenav_cli.py` — при живом индексе хотя бы одного бэкенда.
3. grep — когда ничего не живо; `mcp__rider__*` не baseline навигации.

Прямые вызовы бинарей бэкендов (`gortex`, `code-cortex-mcp`,
`graphify-csharp`, `roslyn-nav`, `code-index`) запрещены — только wrapper.

## Правила

- `--project` обязателен и явен (абсолютный путь); inference по cwd
  запрещён — cwd сессии это корень harness, а не целевой проект.
- «Сколько usages/implementations» — сначала count-форма операции, файлы
  ради числа не читать; точечное чтение — по строкам после координат.
- «0 usages» не доказывает мёртвый код: связи через `.unity`/`.prefab`/
  `.asset`, `UnityEvent` из инспектора, `[SerializeField]`, строковые
  `SendMessage`/`Invoke`, рефлексия — вне индекса.
- DI (VContainer и аналоги): точки входа искать в регистрациях
  `builder.Register<T>()` у наследников `LifetimeScope`.
- Freshness-дисциплина: перед удалением/ренеймом по мотивам «нет usages»
  проверить freshness/trust-поля ответа; stale/partial/pending или их
  отсутствие — вывод о мёртвом коде запрещён. Индекс не заменяет сборку:
  после правок — `unity`/build.
- Бэкенд без операции (`blast`, `chain`, `source` — зависит от бэкенда)
  даёт понятную ошибку `unsupported` — не обходить прямым вызовом бинаря.

Процедуры: `/tools-codenav:codenav-navigating` (вопрос → вызов),
`/tools-codenav:codenav-setup` (установка и диагностика бэкендов).
