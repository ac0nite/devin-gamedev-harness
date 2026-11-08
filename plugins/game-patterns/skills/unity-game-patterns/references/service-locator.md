# Service Locator — глобальный реестр сервисов

Глобальная точка поиска сервиса вместо `.Instance`-синглтонов.
Осознанный компромисс: проще DI-фреймворка, но скрывает зависимости.

```csharp
public static class Services
{
    private static readonly Dictionary<Type, object> _map = new Dictionary<Type, object>();

    public static void Register<T>(T service) where T : class
    {
        _map[typeof(T)] = service;
    }

    public static T Get<T>() where T : class
    {
        if (_map.TryGetValue(typeof(T), out var s)) return (T)s;
        throw new InvalidOperationException($"Service {typeof(T).Name} not registered");
    }
}
```

```csharp
// composition root — единственное место регистрации
Services.Register<IAudioService>(new AudioService());
Services.Register<ISaveService>(new SaveService());

// использование
Services.Get<IAudioService>().Play("click");
```

## Сравнение с альтернативами

| Подход | Плюс | Минус |
|---|---|---|
| `.Instance` | просто | скрытые зависимости, нет интерфейса |
| Service Locator | один реестр, типизированный | всё равно глобальное состояние |
| Constructor injection | явные зависимости, тесты | нужен composition root |
| DI-контейнер (VContainer) | lifecycle, scoping | зависимость + сложность |

## Когда

- Небольшой/средний проект, DI-фреймворк не нужен, но `.Instance` хочется убрать.
- В серьёзных проектах — только как фасад к реальному контейнеру, не как постоянное решение.
