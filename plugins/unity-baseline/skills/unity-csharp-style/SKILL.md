---
name: unity-csharp-style
description: >
  Стиль и правила C# для Unity-проектов: эталон Rider Full Cleanup, форматирование
  (Allman, margin 120, usings), syntax style, naming (`_camelCase`, `PascalCase`),
  отклонения от дефолтов Rider (block-scoped namespace, `{}` у одиночных
  операторов), Unity-ограничения (`[SerializeField]`, vendored код). Читать
  перед созданием или правкой `.cs`-файлов.
activation:
  class: reference
  priority: 0
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Стиль C#

Эталон — код после прогона Rider Code Cleanup с дефолтными настройками
(схема "Default" + профиль "Built-in: Full Cleanup"): новый файл пишется
так, будто cleanup по нему уже прошёл, и повторный прогон не даёт diff
(с учётом отклонений ниже). Основа — Microsoft C# Coding Conventions;
правила применяются к runtime-коду и тестам, сторонние пакеты и шаблонные
Unity-скрипты не переписываются.

- Если в корне проекта нет `.editorconfig` — предложить установить шаблон
  `unity-baseline/templates/.editorconfig`: он фиксирует отклонения от
  дефолтов Rider для Rider/VS/`dotnet format`; остальное совпадает с
  дефолтами Rider и в файле не дублируется. Опционально — полный экспорт
  схемы Rider в `.editorconfig` из настроек IDE.
- CSharpier `.editorconfig` не читает — рядом кладётся шаблон
  `unity-baseline/templates/.csharpierrc` (`printWidth: 120`); без него
  `csharp-format.sh` форматирует с `--print-width 120`.

## Форматирование

- Отступы — 4 пробела без табов; Allman-скобки (открывающая на новой
  строке) для типов, членов и блоков.
- Не более одной пустой строки подряд; перенос длинных строк, margin 120.
- Usings: `System.*` первыми по алфавиту со второго слова, затем остальные
  по алфавиту; неиспользуемые удалить. File header не добавлять.

## Syntax style (Full Cleanup применяет массово)

- `var` — когда тип очевиден из инициализатора, иначе явный тип;
  target-typed `new()` — когда тип очевиден.
- Явные модификаторы доступа везде, включая `private`/`internal`; члены
  интерфейсов — `public`; дефолтный порядок модификаторов Rider.
- Без `this.`; встроенные типы через keyword (`int`/`string`, не
  `Int32`/`String`); expression-bodied члены — по дефолтному стилю Rider.
- Без избыточного, которое cleanup удаляет: лишние скобки, квалификаторы,
  `else` после return, касты, недостижимый код, redundant `set` у
  авто-свойств.
- `readonly` на полях, которые только читаются; тривиальная пара
  property+backing field — авто-свойство; авто-свойство без записи —
  get-only.
- Порядок членов — дефолтный file layout Rider: поля, конструкторы,
  свойства, методы, вложенные типы.

## Naming (в cleanup не входит, но обязательно)

- `PascalCase`: типы, методы, свойства, события, публичные поля,
  константы, enum-члены; `IPascalCase` — интерфейсы, `TPascalCase` —
  generic-параметры.
- Приватные instance-поля — `_camelCase` (включая `[SerializeField]`);
  параметры и локальные — `camelCase`.

## Отклонения от дефолтов Rider (осознанные)

- Namespaces — block-scoped. Дефолт Rider предпочитает file-scoped; Unity
  генерирует код блоковым стилем, проекты держат block-scoped.
- Одиночные вложенные операторы — всегда в `{}` (if/else, циклы, using и
  т.п.); дефолт Rider их не трогает, харнесс требует.

## Unity-ограничения поверх правила

- `[SerializeField]`-поля остаются полями, `readonly` на них не ставить —
  сериализация Unity зависит от полей.
- Vendored код (`Assets/Mirror` и подобное) не переформатировывать и не
  считать образцом стиля.

## Прочие правила

- Не использовать `[FormerlySerializedAs]`; при переименовании
  сериализованных полей переносить данные через Editor API.
- Один публичный тип — один файл; namespace проекта — `<Project>.<подсистема>`.
- `ArgumentNullException.ThrowIfNull` не использовать — его нет в профиле
  .NET Standard 2.1; `?? throw new ArgumentNullException(...)`.
- Namespace не называть как типы `UnityEngine.*` (`X.Physics`, `X.Debug`):
  коллизия заставляет писать полный квалификатор повсюду.
