# Библиотеки и фреймворки: встроенное → зрелая замена

Каталог «что использовать вместо встроенного/наивного решения».
Правило: библиотека вводится за решённую проблему, а не «на будущее» —
каждая зависимость увеличивает сборку, время импорта и поверхность багов.

## Асинхронность и тайминги

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| async-операции | `Task`/`Task.Run` | **UniTask** (`Cysharp/UniTask`) | нет GC-аллокаций на await, `PlayerLoopTiming` вместо тредов, `UniTask.WhenAll`, отмена через `PlayerLoop` — идеология Unity, не .NET-threads |
| простые await | `Task` | `Awaitable` (Unity 6, встроено) | лёгкая замена UniTask для базовых случаев без зависимости |
| корутины | `StartCoroutine` | UniTask или DOTween | корутины не отменяются без костылей и не возвращают значение |
| анимации/твины | ручной lerp/`Update` | **PrimeTween** или **DOTween** | аллокаций меньше, чем у корутин+lerp; chaining, easing, без GC. PrimeTween — современная замена DOTween |
| таймеры/кулдауны | `yield WaitForSeconds` | `UniTask.Delay` / DOTween `DOVirtual.DelayedCall` | не нужен MonoBehaviour-хост для таймера |

## DI и архитектура

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| Composition root | ручной Bootstrap | **VContainer** (`hadashiA/VContainer`) | scoping (Lifetime), `ITickable`/`IStartable`, asmdef-friendly, быстрее Zenject; Reflex — лёгкая альтернатива |
| Service Locator | `.Instance`/statics | VContainer scopes | явные зависимости, мокаемо |
| MVP/MVC | ручной | **MVVM (UI Toolkit)** или `R3` + Presenter | data-binding, reactive подписки без ручного -= |

## Реактивность

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| события/стримы | `event Action` | **R3** (`Cysharp/R3`) | наследник UniRx: меньше аллокаций, `Observable`, `Subject`, throttling — для UI-binding и стримов данных. UniRx deprecated → R3 |
| простые события | `Action`/`UnityEvent` | `Action` остаётся достаточным | R3 нужен для цепочек/throttle/combine, не для пары подписок |

## Сериализация

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| бинарная сериализация | ручной `BinaryWriter` | **MemoryPack** (`Cysharp/MemoryPack`) | source-gen, zero-copy, быстрее MessagePack; для реплеев/сейвов |
| MessagePack | — | **MessagePack-CSharp** | mature fallback, шире поддержка платформ чем MemoryPack |
| JSON | `JsonUtility` | JsonUtility для Unity-совместимых типов; **Newtonsoft.Json** для сложных | JsonUtility быстрее и легче, но не умеет Dictionary/поля public-полей; Newtonsoft — для сложных структур, но тяжёлый |
| бинарные сейвы | `JsonUtility` | **MemoryPack** | компактнее и быстрее, version tolerance |

## Сетевой код

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| Netcode | UNet (удалён) | **Netcode for GameObjects** (Unity official) | официальный, ECS-совместимость, server-authoritative |
| более mature альтернатива | — | **Mirror** | community, больше фич, меньше ограничений, проще |
| низкоуровневый транспорт | `UdpClient` | **LiteNetLib** или **Fish-Net** | RUDP, channels, reliability — готовый транспорт |
| dedicated servers | — | **Unity Multiplay/Game Server Hosting** | managed hosting для Netcode |

## Ввод и камера

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| ввод | `Input.GetKey` | **Input System** (`com.unity.inputsystem`) | ремаппинг, геймпады, rebind, actions — не raw polling |
| камера | ручной follow-скрипт | **Cinemachine** | procedural rigs, blending, noise — не писать камеру руками |

## UI

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| инспектор-атрибуты | ручные `CustomEditor` | **NaughtyAttributes** или **Odin Inspector** | `ShowIf`, `Button`, валидация — без editor-кода на каждый чих |
| сложный UI | uGUI | **UI Toolkit** | web-style layout, USS, ретаргетинг на рантайм+editor; для простого HUD uGUI остаётся проще |
| текст | `Text` | **TextMeshPro** (`com.unity.textmeshpro`) | встроено, шрифты SDF — обязателен |

## Анимация

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| Animator | ручные состояния | **Animancer** (`Kybernetik/Animancer`) | код-дривен анимации без .controller, blending, события — для сложных FSM проще, чем Animator Graph |
| простые | Animator Controller | Animator остаётся | встроенный state machine достаточен для базовых переходов |

## Ассеты и загрузка

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| ассеты | `Resources.Load` | **Addressables** (`com.unity.addressables`) | async, DLC, референс-каунтинг, remote; Resources — только прототип |
| пулы | ручной pool | `UnityEngine.Pool` (встроено, Unity 2021+) | встроенное достаточно, сторонние pool-фреймворки излишни |

## Сборки и утилиты

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| коллекции без GC | `List<T>`/`Dictionary` | `NativeArray`/`NativeList`/`NativeHashMap` + `CollectionsMarshal` | Burst-совместимость, value-семантика, no GC |
| LINQ без аллокаций | LINQ | **ZLinq** или `Span<T>`/`for` | source-gen LINQ без аллокаций; для горячего пути — `for` надёжнее |
| логирование | `Debug.Log` | **ZLogger** (`Cysharp/ZLogger`) | zero-alloc, source-gen форматирование, фильтры |
| математика | ручной math | `Unity.Mathematics` | Burst-оптимизированные float3, quaternion |
| поиск по проекту | `FindObjectOfType` | `AssetDatabase.FindAssets` (editor) / кэширование | — |

## Тестирование

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| моки | ручные классы | **NSubstitute** или **Moq** | стандарт для EditMode-тестов |
| property-based | ручные кейсы | **FsCheck** | генерация кейсов для граничных условий |

## Локализация

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| строки | хардкод | **Unity Localization** (`com.unity.localization`) | таблицы, плюрали, смарт-строки — не своя система |

## Аудио

| Задача | Встроенное | Рекомендуемое | Почему |
|---|---|---|---|
| звук | `AudioSource` | **FMOD** или **Wwise** | adaptive audio, банки, микширование — для коммерческих проектов; для прототипа AudioSource + mixer достаточно |

## Когда НЕ нужен фреймворк

- Прототип/маленький проект: `Action` + `ObjectPool` + `JsonUtility` + `Input System` хватит — не вводите UniTask/DI/R3 ради одного await.
- Фреймворк вводится за фичу: `UniTask` — за GC-free async цепочки, `VContainer` — за scoping/lifecycle, `R3` — за reactive streams, `Addressables` — за remote loading.
- «Unity built-in достаточно» > «популярная библиотека», если проблемы нет.

## Сводная таблица

| Вместо | Использовать | Когда |
|---|---|---|
| `Task`/корутины | UniTask | GC-free async, PlayerLoop |
| `Coroutine` для твинов | PrimeTween/DOTween | цепочки, easing, no-alloc |
| `.Instance`/statics | VContainer | DI со scoping |
| `event Action` для стримов | R3 | reactive binding, throttle |
| `BinaryWriter` | MemoryPack | source-gen, zero-copy сейвы |
| `JsonUtility` для сложного | Newtonsoft | Dictionary/глубокие структуры |
| `UNet`/ручной UDP | Netcode/Mirror | сетевой код |
| `Input.GetKey` | Input System | ремаппинг, геймпады |
| ручная камера | Cinemachine | procedural следование |
| `Resources.Load` | Addressables | async, DLC, remote |
| `Debug.Log` в проде | ZLogger | zero-alloc логирование |
| `.controller` FSM | Animancer | код-дривен анимация |
| `Text` | TextMeshPro | встроено, SDF |
| ручной CustomEditor | NaughtyAttributes/Odin | декларативные атрибуты |
| `List<T>` в горячем пути | NativeArray + Burst | SoA, zero-GC |
