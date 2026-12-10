---
name: unity-game-patterns
description: >
  Карта «проблема → паттерн» для Unity-проектов. Использовать при выборе
  архитектурного решения для спавна, событий, состояний, конфигурации данных,
  UI, зависимостей и при поиске анти-паттернов в существующем коде.
  Не навязывает конкретную архитектуру — это меню вариантов, а не стандарт.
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

# Unity Game Patterns

Карта типовых задач Unity-разработки на паттерны. Правила применения:

- Сначала сформулируйте проблему, затем выбирайте паттерн — не наоборот.
- Паттерн — инструмент, не цель. Простое решение лучше паттерна ради паттерна.
- Доменные типы ниже — условные примеры; привязывайтесь к домену проекта.
- Готовые минимальные реализации — в `references/` рядом с этим файлом;
  используйте их как образец, адаптируя под домен проекта, а не копируя дословно.

## Задача → паттерн

| Задача | Паттерн | Unity-реализация |
|---|---|---|
| Создание объектов в рантайме (враги, пули, UI-элементы) | **Factory + Object Pool** | `IObjectPool<T>` (UnityEngine.Pool) для MonoBehaviour-префабов; фабрика инкапсулирует инъекцию зависимостей и сброс состояния. `Instantiate`/`Destroy` в горячем пути — анти-паттерн |
| Конфигурация множества похожих сущностей (виды врагов, оружие, карты) | **Type Object + ScriptableObject** | `Definition : ScriptableObject` с данными (статы, prefab, ссылки на профили). Новые сущности — ассеты, не подклассы. Сотни вариантов без новых классов |
| Много подписчиков на события игры (UI, звук, ачивки) | **Observer** | `event Action`/`UnityEvent` или типизированный event-bus. События — после успешного перехода состояния, подписки снимаются в `Dispose`/`OnDestroy` |
| Ветвящееся поведение (ИИ, состояния игры/окон) | **State** | Класс на состояние или state-machine SO. Для 2–3 состояний достаточно `if` — State вводить по сложности переходов, не по числу состояний |
| Сменные алгоритмы (движение, генерация, скоринг) | **Strategy** | `IBehavior`-интерфейс или `Profile : ScriptableObject` с `Create(context)` → plain C# стратегия на активацию. Неизменяемые данные в SO, runtime-состояние в стратегии |
| UI с логикой | **MVP** | Пассивная View (MonoBehaviour) + plain C# Presenter (тестируем в EditMode). Бизнес-логика в UI-классах — анти-паттерн |
| Зависимости между системами | **Composition Root / DI** | Явный composition root (контейнер или конструкторная инъекция); `FindObjectsByType` и ad-hoc `.Instance` — анти-паттерны. Service Locator — по необходимости, не по умолчанию |
| Отложенные/сложные операции (undo, input queue, способности) | **Command** | `ICommand.Execute()/Undo()` — для истории, очередей, повторов |
| Дорогие объекты, разделяемые данные | **Flyweight** | Разделяемые immutable-данные вынести в SO/структуры; per-instance — только вариативное |
| Повторяющиеся почти одинаковые объекты | **Prototype** | `Instantiate(prefab)` — встроен; для SO-конфигов — `ScriptableObject.Instantiate` для runtime-копий |
| Engine-facing сервис (audio, save, scene loader) | **Singleton** | Только для точки входа в engine; бизнес-логика — через инъекцию. См. `references/singleton.md` |
| Организация GameObject без god-компонента | **Component** | Маленькие одноответственные компоненты + `RequireComponent`/`GetComponent` в `Awake` |
| События с контролируемым порядком/без реентрантности | **Event Queue** | Очередь вместо мгновенного вызова — детерминизм, replay |
| Глобальный поиск сервисов без DI-фреймворка | **Service Locator** | Типизированный реестр вместо `.Instance`; осознанный компромисс |
| Пересчёт только при изменении | **Dirty Flag** | Флаг на записи → пересчёт по требованию, не каждый кадр |
| Симуляция, где новое состояние зависит от старого | **Double Buffer** | Читаем current, пишем next, swap; GPU/многопоточность |
| Понимание Update/FixedUpdate/LateUpdate | **Game Loop** | Фазы цикла; детерминированная симуляция в FixedUpdate/accumulator |
| Опрос состояния раз в кадр | **Update Method** | Только для реально пер-кадрового; редкое — события/очередь |
| Поведение как данные (скриптинг, редакторы) | **Bytecode** | `Instruction[]` + интерпретатор; моды, replay, ноды |
| Общий каркас + точки расширения | **Subclass Sandbox** | abstract/virtual-методы в базе; в Unity — `SO + abstract` |
| Поиск ближайших/пересечений | **Spatial Partition** | Uniform grid / quadtree / BVH; в Unity — Physics/NavMesh |
| Тысячи объектов в горячем цикле | **Data Locality** | SoA-массивы, `NativeArray`, `TransformAccessArray`, Burst |
| Длинные операции в Editor/рантайме без блокировки | **Coroutine / async-await** | Для логики кадров — `IEnumerator`; для IO/API — `async`/`Task` с `await` (проверять `await` на main thread через `Awaitable`/`UnitySynchronizationContext`) |

Библиотеки и фреймворки — каталог «встроенное → зрелая замена» в
`references/libraries.md`: UniTask, DOTween/PrimeTween, VContainer,
R3, MemoryPack, Netcode/Mirror, Addressables, Cinemachine, Animancer,
NaughtyAttributes, ZLogger и пр. — с пометками, когда built-in достаточно.

Анти-паттерны — полный разбор в `references/anti-patterns.md`:
архитектурные, Unity API, производительность C#, сериализация, стиль,
тестирование. Сводная таблица «анти-паттерн → признак → лекарство».

Реализации (все в `references/`):
`factory-pool.md`, `observer.md`, `state.md`, `strategy-so.md`, `mvp.md`,
`type-object-so.md`, `command.md`, `flyweight.md`, `prototype.md`,
`singleton.md`, `component.md`, `event-queue.md`, `service-locator.md`,
`dirty-flag.md`, `double-buffer.md`, `game-loop.md`, `update-method.md`,
`bytecode.md`, `subclass-sandbox.md`, `spatial-partition.md`,
`data-locality.md`.

## Анти-паттерны (проверять при ревью)

- **God object** — `GameManager`, через который ходит всё. Делите по подсистемам.
- **`.Instance` singleton'ы везде** — скрывают зависимости, ломают тесты и порядок инициализации. Допустимы точечно для engine-facing сервисов.
- **`FindObjectsByType`/`FindFirstObjectByType` в рантайм-логике** — зависимости через инъекцию или ссылки в инспекторе.
- **Магические числа** — параметры в `*Config`/SO, не в коде.
- **`[FormerlySerializedAs]`** — при переименовании сериализованных полей переносите данные через Editor API.
- **Логика в Update, которая нужна редко** — события и dirty-флаги вместо пер-кадровых проверок.
- **Бизнес-логика в MonoBehaviour-View** — выносить в plain C# (тестируемость).

## Выбор архитектуры

- Небольшой проект: компоненты + SO-конфиги + события — без фреймворков.
- Средний: добавить Composition Root/DI, MVP для UI, Strategy для вариативного поведения.
- Большой/командный: DI-контейнер (VContainer/Reflex/Zenject), asmdef-слои, возможно DOD/ECS — отдельный разговор (см. `unity-dod-architecture` при явном запросе).
