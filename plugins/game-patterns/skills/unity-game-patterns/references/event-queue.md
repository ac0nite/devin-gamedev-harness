# Event Queue — очередь событий

События не исполняются мгновенно, а ставятся в очередь и обрабатываются
в контролируемом месте — предсказуемый порядок, нет реентрантности.

```csharp
public sealed class EventQueue<T>
{
    private readonly Queue<T> _queue = new Queue<T>();

    public void Enqueue(T item) { _queue.Enqueue(item); }

    public void ProcessAll(Action<T> handler)
    {
        while (_queue.Count > 0)
        {
            handler(_queue.Dequeue());
        }
    }
}
```

```csharp
public sealed class CombatSystem
{
    private readonly EventQueue<HitEvent> _hits = new EventQueue<HitEvent>();

    public void DealDamage(Unit attacker, Unit target)
    {
        // не наносим урон прямо здесь — событие в очередь
        _hits.Enqueue(new HitEvent(attacker, target));
    }

    public void Resolve() // вызывается один раз за кадр/ход
    {
        _hits.ProcessAll(hit => hit.Target.TakeDamage(hit.Damage));
    }
}
```

## Когда

- Реентрантные события: A убивает B → событие смерти B триггерит C — очередь делает порядок линейным.
- Один источник истины для порядка обработки (важно для replay/детерминизма).
- Не нужен для простых UI-событий — `Action` достаточно.
