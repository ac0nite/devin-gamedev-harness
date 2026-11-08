# Double Buffer — два буфера состояния

Текущее состояние читается, следующее пишется — swap в конце кадра.
Встроен в Unity (front/back buffer GPU, `Input System` double-buffered).

```csharp
public sealed class ParticleBuffer
{
    private Particle[] _current;
    private Particle[] _next;

    public ParticleBuffer(int size)
    {
        _current = new Particle[size];
        _next = new Particle[size];
    }

    public Particle[] Current => _current; // только чтение
    public Particle[] Next => _next;       // только запись

    public void Swap()
    {
        var tmp = _current;
        _current = _next;
        _next = tmp;
    }
}
```

```csharp
private void Update()
{
    // читаем Current, пишем в Next
    for (int i = 0; i < _buffer.Current.Length; i++)
    {
        var p = _buffer.Current[i];
        p.Position += p.Velocity * Time.deltaTime;
        _buffer.Next[i] = p;
    }
    _buffer.Swap(); // атомарная смена кадра состояния
}
```

## Когда

- Симуляция, где новое состояние зависит от старого (физика, cellular automata);
- многопоточность: один поток пишет, другой читает, без локов на время записи;
- GPU: compute shader пишет в буфер, который читается при рендере.

## В Unity уже встроено

- Front/back framebuffer (vsync);
- `GraphicsBuffer` с `Graphics.CopyBuffer` для compute;
- `Rigidbody` physics state внутри движка.
