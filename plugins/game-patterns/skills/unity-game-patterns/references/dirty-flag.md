# Dirty Flag — пересчёт только при изменении

Дорогая операция выполняется не каждый кадр, а только когда
данные реально поменялись.

```csharp
public sealed class Transform2D
{
    private Vector3 _position;
    private bool _dirty = true;
    private Matrix4x4 _cached;

    public Vector3 Position
    {
        get { return _position; }
        set { _position = value; _dirty = true; } // помечаем, не пересчитываем
    }

    public Matrix4x4 Matrix
    {
        get
        {
            if (_dirty)
            {
                _cached = ComputeMatrix(_position); // дорогой пересчёт — по требованию
                _dirty = false;
            }
            return _cached;
        }
    }
}
```

## Unity-применения

- `RectTransform` пересчёт layout — встроенный dirty flag;
- `Mesh.MarkDynamic()` + `UploadMeshData()` — грязные вершины только при изменении;
- кэш статистики юнита (`STR + buffs`) — пересчитывается при смене экипировки, не на каждый запрос;
- редакторные превью — регенерируются при `OnValidate`, не каждый кадр.

## Правила

- Dirty — это «данные поменялись», не «кадр прошёл».
- Не путать с `Update()` опросом: dirty flag срабатывает от записи, не от времени.
- Грязность вверх по иерархии: поменялся ребёнок → пометить родителя.
