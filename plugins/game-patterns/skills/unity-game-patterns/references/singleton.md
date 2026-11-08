# Singleton — только для engine-facing сервисов

## Правило

Singleton — разрешённый компромисс для точки входа в engine (audio manager,
scene loader, save system), не для бизнес-логики. Зависимости внутри
систем — через инъекцию, не через `.Instance`.

## Базовый MonoBehaviour-синглтон

```csharp
public abstract class MonoSingleton<T> : MonoBehaviour where T : MonoSingleton<T>
{
    private static T _instance;

    public static T Instance
    {
        get
        {
            if (_instance == null)
            {
                _instance = FindAnyObjectByType<T>();
                if (_instance == null)
                {
                    Debug.LogError($"No {typeof(T).Name} in scene");
                }
            }
            return _instance;
        }
    }

    protected virtual void Awake()
    {
        if (_instance != null && _instance != this)
        {
            Destroy(gameObject); // защита от дублей
            return;
        }
        _instance = (T)this;
    }
}
```

## Persistent-вариант (DontDestroyOnLoad)

```csharp
protected virtual void Awake()
{
    if (_instance != null && _instance != this)
    {
        Destroy(gameObject);
        return;
    }
    _instance = (T)this;
    DontDestroyOnLoad(gameObject);
}
```

## Альтернативы (предпочтительнее)

- **SO-сервис**: `Settings : ScriptableObject` — глобальные данные без синглтона.
- **Composition root**: один bootstrap-класс, передающий зависимости вниз.
- **Static class** (не MonoBehaviour) для stateless-утилит.

## Анти-паттерны

- `.Instance` в бизнес-логике → скрытые зависимости, невозможно мокать.
- Singleton для модели данных (`GameState.Instance`) — данные принадлежат composition root'у.
