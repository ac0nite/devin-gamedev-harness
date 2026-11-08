# Factory + Object Pool

Создание объектов в рантайме без `Instantiate`/`Destroy` в горячем пути.
`UnityEngine.Pool` — built-in с Unity 2021+.

## Минимальный пул MonoBehaviour

```csharp
using UnityEngine;
using UnityEngine.Pool;

public sealed class EnemyFactory
{
    private readonly Enemy _prefab;
    private readonly Transform _parent;
    private readonly IObjectPool<Enemy> _pool;

    public EnemyFactory(Enemy prefab, Transform parent)
    {
        _prefab = prefab;
        _parent = parent;
        _pool = new ObjectPool<Enemy>(
            createFunc: Create,
            actionOnGet: e => e.gameObject.SetActive(true),
            actionOnRelease: e => e.gameObject.SetActive(false),
            actionOnDestroy: e => Object.Destroy(e.gameObject),
            defaultCapacity: 16,
            maxSize: 128);
    }

    private Enemy Create()
    {
        var enemy = Object.Instantiate(_prefab, _parent);
        // Инъекция зависимостей один раз — при создании, не при каждом Get.
        enemy.Construct(_pool);
        return enemy;
    }

    public Enemy Spawn(Vector3 position)
    {
        var enemy = _pool.Get();
        enemy.transform.position = position;
        return enemy;
    }
}

public sealed class Enemy : MonoBehaviour
{
    private IObjectPool<Enemy> _pool;

    public void Construct(IObjectPool<Enemy> pool)
    {
        _pool = pool;
    }

    public void Die()
    {
        _pool.Release(this); // НЕ Destroy — возврат в пул
    }
}
```

## Правила

- Сброс per-life состояния (HP, флаги) — в `OnEnable`/`ResetState`, не в конструкторе.
- Подписки на события — в `OnEnable`/`OnDisable` парой, или `Dispose` при возврате.
- `defaultCapacity` — ожидаемый старт, `maxSize` — жёсткий лимит (лишние `Get` создают новые, `Release` сверх лимита уничтожает).
- Для plain C# объектов (не MonoBehaviour) — `ObjectPool<T>` напрямую без префабов.
