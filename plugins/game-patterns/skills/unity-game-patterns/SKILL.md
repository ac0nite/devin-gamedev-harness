---
name: unity-game-patterns
description: >
  Карта «проблема → паттерн» для Unity-проектов. Использовать при выборе
  архитектурного решения для спавна, событий, состояний, конфигурации данных,
  UI, зависимостей и при ревью кода на анти-паттерны. Не навязывает конкретную
  архитектуру — это меню вариантов, а не стандарт.
---

# Unity Game Patterns

Карта типовых задач Unity-разработки на паттерны. Правила применения:

- Сначала сформулируйте проблему, затем выбирайте паттерн — не наоборот.
- Паттерн — инструмент, не цель. Простое решение лучше паттерна ради паттерна.
- Доменные типы ниже — условные примеры; привязывайтесь к домену проекта.

## Задача → паттерн

| Задача | Паттерн | Unity-реализация |
|---|---|---|
| Создание объектов в рантайме (враги, пули, UI-элементы) | **Factory + Object Pool** | `IObjectPool<T>` (UnityEngine.Pool) для MonoBehaviour-префабов; фабрика инкапсулирует инъекцию зависимостей и сброс состояния. `Instantiate`/`Destroy` в горячем пути — анти-паттерн |
| Конфигурация множества похожих сущностей (виды врагов, оружие, карты) | **Type Object + ScriptableObject** | `Definition : ScriptableObject` с данными (статы, prefab, ссылки на профили). Новые сущности — ассеты, не подклассы. Сотни вариантов без новых классов |
| Много подписчиков на события игры (UI, звук, ачивки) | **Observer** | `event Action`/`UnityEvent` или типизированный event-bus. События — после успешного перехода состояния, подписки снимаются в `Dispose`/`OnDestroy` |
| Ветвящееся поведение (ИИ, состояния игры/окон) | **State** | Класс на состояние или state-machine SO. Для 2–3 состояний достаточно `if` — State вводить по сложности переходов, не по числу состояний |
| Сменные алгоритмы (движение, генерация, скоринг) | **Strategy** | `IBehavior`-интерфейс или `Profile : ScriptableObject` с `Create(context)` → plain C# стратегия на активацию. Неизменяемые данные в SO, runtime-состояние в стратегии |
| UI с логикой | **MVP** | Пассивная View (MonoBehaviour) + plain C# Presenter (тестируем в EditMode). Бизнес-логика в UI-классах — анти-паттерн |
| Зависимости между системами | **Composition Root / DI** | Явный composition root (контейнер или конструкторная инъекция); `FindObjectOfType` и ad-hoc `.Instance` — анти-паттерны. Service Locator — по необходимости, не по умолчанию |
| Отложенные/сложные операции (undo, input queue, способности) | **Command** | `ICommand.Execute()/Undo()` — для истории, очередей, повторов |
| Дорогие объекты, разделяемые данные | **Flyweight** | Разделяемые immutable-данные вынести в SO/структуры; per-instance — только вариативное |
| Длинные операции в Editor/рантайме без блокировки | **Coroutine / async-await** | Для логики кадров — `IEnumerator`; для IO/API — `async`/`Task` с `await` (проверять `await` на main thread через `Awaitable`/`UnitySynchronizationContext`) |

## Анти-паттерны (проверять при ревью)

- **God object** — `GameManager`, через который ходит всё. Делите по подсистемам.
- **`.Instance` singleton'ы везде** — скрывают зависимости, ломают тесты и порядок инициализации. Допустимы точечно для engine-facing сервисов.
- **`FindObjectOfType`/`FindAnyObjectByType` в рантайм-логике** — зависимости через инъекцию или ссылки в инспекторе.
- **Магические числа** — параметры в `*Config`/SO, не в коде.
- **`[FormerlySerializedAs]`** — при переименовании сериализованных полей переносите данные через Editor API.
- **Логика в Update, которая нужна редко** — события и dirty-флаги вместо пер-кадровых проверок.
- **Бизнес-логика в MonoBehaviour-View** — выносить в plain C# (тестируемость).

## Выбор архитектуры

- Небольшой проект: компоненты + SO-конфиги + события — без фреймворков.
- Средний: добавить Composition Root/DI, MVP для UI, Strategy для вариативного поведения.
- Большой/командный: DI-контейнер (VContainer/Reflex/Zenject), asmdef-слои, возможно DOD/ECS — отдельный разговор (см. `unity-dod-architecture` при явном запросе).

## Источники

- Unity Technologies, *Level up your code with game programming patterns* (ebook) и демо `Unity-Technologies/game-programming-patterns-demo` — Observer, State, Pooling, MVC/MVP, Factory, Command, SOLID.
- `Habrador/Unity-Programming-Patterns` — полный набор паттернов Nystrom с Unity-примерами и анти-паттернами.
- Robert Nystrom, *Game Programming Patterns* — канонические формулировки game-паттернов.
