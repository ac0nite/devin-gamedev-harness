# State — конечный автомат состояний

## Минимальный state machine

```csharp
public interface IState
{
    void Enter();
    void Exit();
    void Tick(float deltaTime); // не Update() — контролируемый вызов
}

public sealed class EnemyController : MonoBehaviour
{
    private IState _current;

    public void SwitchTo(IState next)
    {
        _current?.Exit();
        _current = next;
        _current.Enter();
    }

    private void Update()
    {
        _current?.Tick(Time.deltaTime);
    }
}

public sealed class ChaseState : IState
{
    private readonly EnemyController _owner;
    private readonly Transform _target;

    public ChaseState(EnemyController owner, Transform target)
    {
        _owner = owner;
        _target = target;
    }

    public void Enter() { }
    public void Exit() { }

    public void Tick(float deltaTime)
    {
        // логика преследования; если цель потеряна — _owner.SwitchTo(new IdleState())
    }
}
```

## Когда НЕ нужен State

2–3 состояния с простыми переходами (Alive/Dead, Open/Closed) — достаточно enum + `if`/`switch` в одном методе:

```csharp
private void Tick()
{
    switch (_phase)
    {
        case Phase.Idle: /* ... */ break;
        case Phase.Chase: /* ... */ break;
    }
}
```

State вводить когда: у состояний своё enter/exit-поведение, переходы ветвятся, состояния добавляются часто.

## SO-вариант (настраиваемые состояния в инспекторе)

```csharp
public abstract class StateProfile : ScriptableObject
{
    public abstract IState Create(StateContext context);
}
```

SO — конфигурация и фабрика; runtime-состояние — только в `IState`-объекте.
