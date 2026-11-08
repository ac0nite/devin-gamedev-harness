# Observer — типизированные события

## Вариант 1: plain C# events (предпочтительный)

```csharp
public sealed class ScoreSystem
{
    public event Action<int> ScoreChanged; // Action<T> вместо string/custom delegate

    private int _score;

    public void AddPoints(int points)
    {
        _score += points;
        ScoreChanged?.Invoke(_score); // Событие — ПОСЛЕ успешного перехода состояния
    }
}
```

Подписчик:

```csharp
public sealed class ScorePresenter : IDisposable
{
    private readonly ScoreSystem _system;
    private readonly ScoreView _view;

    public ScorePresenter(ScoreSystem system, ScoreView view)
    {
        _system = system;
        _view = view;
        _system.ScoreChanged += OnScoreChanged;
        OnScoreChanged(_system.Score); // Синхронизация начального состояния
    }

    public void Dispose()
    {
        _system.ScoreChanged -= OnScoreChanged; // Обязательная отписка
    }

    private void OnScoreChanged(int score)
    {
        _view.SetScore(score);
    }
}
```

## Вариант 2: UnityEvent (когда нужна настройка в инспекторе)

```csharp
public sealed class Health : MonoBehaviour
{
    [SerializeField] private UnityEvent<int> _changed;

    private int _value;

    public void SetValue(int value)
    {
        _value = value;
        _changed.Invoke(_value);
    }
}
```

## Правила

- События — только после успешного перехода состояния (не «намерение», а «состоявшийся факт»).
- Подписка/отписка парой: `+=`/`-=` в `Dispose` (plain C#) или `OnEnable`/`OnDisable` (MonoBehaviour).
- `UnityEvent` — только для wiring в инспекторе; в коде — `Action`.
- Event-bus (статический `GameEvents.OnX`) — для межсистемных событий, точечно; не заменяет прямые ссылки внутри подсистемы.
