---
name: codenav-navigating
description: >
  Навигация по C# через локальный индекс символов (CLI, без MCP): usages,
  callers, символы, сигнатуры в Unity-проекте без живого Rider. Использовать
  перед чтением файлов «веером», при трассировке вызовов и поиске точек
  использования метода/поля/типа. Единственная точка входа —
  codenav_cli.py; без живого индекса и Rider — grep.
triggers:
  - user
  - model
allowed-tools:
  - exec
---

# Navigating Code (code index)

Helper: `<base directory of this skill>/../../scripts/codenav_cli.py` —
использовать реальный base directory скилла, не cwd. `--project` —
абсолютный путь корня целевого проекта (для Unity — каталог с `Assets/`
или родитель `UnityProject/`); обязателен, inference по cwd запрещён.

```bash
python3 "<skill-base>/../../scripts/codenav_cli.py" --project /path/to/project usages MyClass.MyMethod
python3 "<skill-base>/../../scripts/codenav_cli.py" --project /path/to/project callers MyClass.MyMethod --limit 30
python3 "<skill-base>/../../scripts/codenav_cli.py" --project /path/to/project symbol MyClass
python3 "<skill-base>/../../scripts/codenav_cli.py" --project /path/to/project overview
python3 "<skill-base>/../../scripts/codenav_cli.py" --project /path/to/project detect   # какие бэкенды живы
```

## Операции → вызовы

| Вопрос | Операция | Аргументы |
|---|---|---|
| Что есть в проекте / что проиндексировано | `overview` | — |
| Где объявлен символ | `symbol <имя>` | имя/подстрока; `--kind` для roslyn-nav |
| Кто использует (references) | `usages <символ>` | `Type.Member`, `Namespace.Type` |
| Кто вызывает | `callers <символ>` | то же |
| Что вызывает символ | `calls <символ>` | то же |
| Цепочка вызовов A→B | `chain <from> <to>` | два символа; не все бэкенды |
| Транзитивные callers (blast radius) | `blast <символ>` | только gortex; `--depth` не поддержан |
| Сигнатура/место объявления | `signature <символ>` | |
| Исходник символа | `source <символ>` | |

Бэкенд выбирается автоматически (приоритет: graphify-csharp →
roslyn-nav → code-index → code-cortex → gortex — сначала живые
Roslyn/MSBuild, затем tree-sitter); override — `--backend <name>`.
`--sln` задаёт solution явно, если авто-поиск не находит. Авто-поиск
сам предпочитает `.sln` без `*.Player.csproj`-дублей (Unity генерирует
их с совпадающими display-именами — Roslyn-бэкенды такой файл
отклоняют); фильтрованную копию делать по codenav-setup.

## Правила

1. «Сколько» — сначала `detect`/`overview` и count-семантика ответа
   (`total`/`returned`/`has_more`/`more`), файлы ради числа не читать.
   Усечение массивов помечено `_codenav.truncation`; при `has_more`/
   `more=true` сузить `--limit`/`--path`, а не читать всё.
2. Ошибка `unsupported` — у бэкенда нет операции; не вызывать бинарь
   напрямую, взять ближайший аналог (`callers` вместо `blast`) или grep.
3. Freshness перед деструктивными выводами: `stale`/`partial`/`pending`,
   `coverage_incomplete`/`likely_unused`/`possible_extraction_gap`
   (gortex), `truncated`/`project_note` (code-cortex) — ответ не полный;
   «0 usages» ≠ мёртвый код (UnityEvent, SerializeField, сцены,
   SendMessage, рефлексия, DI-регистрации `builder.Register<T>()`).
4. После правок по мотивам индекса — проверка сборкой; индекс не
   компилятор.
5. Нет живого индекса — тихий fallback на grep; иерархия:
   `rider_nav.py` (живой Rider) → `codenav_cli.py` → grep.
