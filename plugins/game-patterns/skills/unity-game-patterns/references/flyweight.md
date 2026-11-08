# Flyweight — разделяемые неизменяемые данные

Тысячи инстансов держат ссылку на одну разделяемую часть вместо копий.
В Unity роль flyweight-объекта естественно играет `ScriptableObject`.

```csharp
[CreateAssetMenu(menuName = "Game/Tree Type")]
public sealed class TreeType : ScriptableObject // flyweight
{
    [SerializeField] private Mesh _mesh;
    [SerializeField] private Material _material;
    [SerializeField] private float _maxHealth = 50f;

    public Mesh Mesh => _mesh;
    public Material Material => _material;
    public float MaxHealth => _maxHealth;
}
```

```csharp
public struct TreeInstance // только вариативное
{
    public TreeType Type;      // разделяемое
    public Vector3 Position;   // своя часть
    public float Health;
}
```

## Реализация рендера

Тысячи flyweight-инстансов рендерятся через `Graphics.DrawMeshInstanced`
(один тип = один draw call), а не через отдельные GameObject:

```csharp
private void RenderAll(List<TreeInstance> trees)
{
    var matrices = new Matrix4x4[trees.Count];
    for (int i = 0; i < trees.Count; i++)
    {
        matrices[i] = Matrix4x4.TRS(trees[i].Position, Quaternion.identity, Vector3.one);
    }
    Graphics.DrawMeshInstanced(trees[0].Type.Mesh, 0, trees[0].Type.Material, matrices);
}
```

## Когда

- Много почти одинаковых объектов: тайлы, деревья, декорации, вражеские статсы.
- Не путать с пулом: пул переиспользует экземпляры во времени, flyweight делит данные между экземплярами.
