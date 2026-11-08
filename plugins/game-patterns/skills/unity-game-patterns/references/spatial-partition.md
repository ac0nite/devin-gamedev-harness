# Spatial Partition — пространственное разбиение

Поиск ближайших/пересекающихся без O(n²): сетка, quadtree, BVH.
В Unity встроено в Physics (BVH по коллайдерам) и NavMesh.

## Простая сетка (uniform grid)

```csharp
public sealed class Grid2D
{
    private readonly Dictionary<Vector2Int, List<Unit>> _cells =
        new Dictionary<Vector2Int, List<Unit>>();
    private readonly float _cellSize;

    public Grid2D(float cellSize) { _cellSize = cellSize; }

    public void Add(Unit unit, Vector3 position)
    {
        var cell = CellFor(position);
        if (!_cells.TryGetValue(cell, out var list))
        {
            list = new List<Unit>();
            _cells[cell] = list;
        }
        list.Add(unit);
    }

    public List<Unit> Query(Vector3 position, float radius)
    {
        // проверяем только соседние ячейки, не все юниты
        var result = new List<Unit>();
        var cell = CellFor(position);
        for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
        {
            if (_cells.TryGetValue(cell + new Vector2Int(x, y), out var list))
            {
                result.AddRange(list);
            }
        }
        return result;
    }

    private Vector2Int CellFor(Vector3 p)
    {
        return new Vector2Int(
            Mathf.FloorToInt(p.x / _cellSize),
            Mathf.FloorToInt(p.z / _cellSize));
    }
}
```

## В Unity уже встроено

- `Physics.OverlapSphere`/`Physics.Raycast` — движковый BVH по коллайдерам;
- `NavMeshQuery` / `NavMesh.CalculatePath` — разбиение навигационной сетки;
- `Grid`/`Tilemap` — сеточное пространство для тайлов.

## Когда писать своё

- Без коллайдеров (DOD-симуляция, частицы);
- нужна кастомная метрика (не Euclidean);
- ECS/Джобы — свой spatial hash для Burst.
