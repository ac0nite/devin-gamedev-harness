# Strategy + ScriptableObject Profile

Сменные алгоритмы через типизированные SO-профили: данные — в ассете,
runtime-состояние — в созданной стратегии.

## Каркас

```csharp
public abstract class MovementProfile : ScriptableObject
{
    // SO неизменяем в рантайме: только данные + фабрика стратегии.
    public abstract IMovementStrategy CreateStrategy(MovementContext context);
}

public interface IMovementStrategy
{
    void Tick(MovementContext context, float deltaTime);
    // Таймеры, фаза, направление — приватные поля стратегии, не SO.
}

public struct MovementContext
{
    public Transform Transform;
    public float Speed;
}
```

## Пример конкретной стратегии

```csharp
[CreateAssetMenu(menuName = "Game/Movement/Hop")]
public sealed class HopProfile : MovementProfile
{
    [SerializeField] private float _hopHeight = 2f;
    [SerializeField] private float _interval = 1f;

    public override IMovementStrategy CreateStrategy(MovementContext context)
    {
        return new HopStrategy(_hopHeight, _interval);
    }
}

public sealed class HopStrategy : IMovementStrategy
{
    private readonly float _height;
    private readonly float _interval;
    private float _timer; // per-life состояние — здесь, не в SO

    public HopStrategy(float height, float interval)
    {
        _height = height;
        _interval = interval;
    }

    public void Tick(MovementContext context, float deltaTime)
    {
        _timer += deltaTime;
        // логика прыжков
    }
}
```

## Потребитель

```csharp
public sealed class Mover : MonoBehaviour
{
    [SerializeField] private MovementProfile _profile;

    private IMovementStrategy _strategy;

    private void OnEnable()
    {
        _strategy = _profile.CreateStrategy(new MovementContext { Transform = transform, Speed = 3f });
    }

    private void Update()
    {
        _strategy.Tick(default, Time.deltaTime);
    }
}
```

## Правила

- Новый алгоритм = новый класс-профиль + стратегия, без веток в общем коде.
- Смена профиля в рантайме = создать новую стратегию и сбросить её состояние.
- Не храните mutable-данные в SO — ассет общий для всех инстансов.
