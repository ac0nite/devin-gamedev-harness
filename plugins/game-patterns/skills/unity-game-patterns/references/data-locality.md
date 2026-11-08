# Data Locality — данные, лежащие рядом

Кэш-промахи — главная причина медленного кода на современных CPU.
Паттерн: организовывать данные по порядку обращения, а не по «объектам».

## Пример: массивы вместо списков объектов

```csharp
// Плохо: каждый Unit — отдельная куча, разбросанная по памяти
List<Unit> units; // Unit — класс с полями Position, Velocity, Health...

// Лучше: SoA — массивы по полям
public struct UnitsData
{
    public Vector3[] Positions;
    public Vector3[] Velocities;
    public float[] Health;
    public int Count;
}

private void Tick(UnitsData data, float dt)
{
    // последовательный проход по массивам — кэш-френдли
    for (int i = 0; i < data.Count; i++)
    {
        data.Positions[i] += data.Velocities[i] * dt;
    }
}
```

## В Unity

- `TransformAccessArray` — batch-доступ к transform'ам;
- `NativeArray`/`NativeSlice` + Burst — гарантированный sequential memory;
- `ParticleSystem`/`Physics` — внутренне уже SoA;
- `Matrix4x4[]` для `DrawMeshInstanced` — batch вместо per-object.

## Когда

- Горячий цикл по тысячам объектов (частицы, враги, снаряды);
- симуляция/ECS — DOD-архитектура строится на data locality;
- не для холодного кода: одиночный объект читается одинаково быстро.

## Связанные

`unity-dod-architecture` — полный разбор DOD-подхода (по явному вызову).
