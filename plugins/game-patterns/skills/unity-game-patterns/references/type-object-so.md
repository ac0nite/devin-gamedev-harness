# Type Object + ScriptableObject Definition

Сотни похожих сущностей (виды, предметы, карты) как данные-ассеты, не классы.

## Definition

```csharp
[CreateAssetMenu(menuName = "Game/Enemy Definition")]
public sealed class EnemyDefinition : ScriptableObject
{
    [SerializeField] private string _id;
    [SerializeField] private Enemy _prefab;
    [SerializeField] private int _maxHealth = 10;
    [SerializeField] private MovementProfile _movement;
    [SerializeField] private InteractionProfile _interaction; // см. ниже

    public string Id => _id;
    public Enemy Prefab => _prefab;
    public int MaxHealth => _maxHealth;
    public MovementProfile Movement => _movement;
    public InteractionProfile Interaction => _interaction;
}
```

## Поведение через профили (не наследование)

```csharp
[CreateAssetMenu(menuName = "Game/Interaction Profile")]
public sealed class InteractionProfile : ScriptableObject
{
    [SerializeField] private InteractionCategory _category;
    [SerializeField] private InteractionCategory[] _preysOn; // кого может атаковать

    public bool CanAttack(InteractionProfile other)
    {
        return System.Array.IndexOf(_preysOn, other._category) >= 0;
    }
}
```

## Runtime-объект — тонкая обёртка

```csharp
public sealed class Enemy : MonoBehaviour
{
    private EnemyDefinition _definition;
    private IMovementStrategy _strategy;
    private int _health;

    public void Construct(EnemyDefinition definition)
    {
        _definition = definition;
        _health = definition.MaxHealth;
        _strategy = definition.Movement.CreateStrategy(new MovementContext { Transform = transform });
    }

    public EnemyDefinition Definition => _definition;
    public int Health => _health;
}
```

## Правила

- Новый «вид» = новый ассет `EnemyDefinition`, а не новый подкласс `Enemy`.
- Комбинация поведения — набором профилей (`Movement`, `Interaction`), не иерархией наследования.
- Definition неизменяем в рантайме; per-instance состояние (HP, таймеры) — в `Enemy`/стратегии.
- Каталог: `EnemyDefinition[]` в `Resources`/Addressables/`DefinitionsCatalog` (SO), выборка по `Id`.
