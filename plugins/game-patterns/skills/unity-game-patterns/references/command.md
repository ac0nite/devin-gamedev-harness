# Command — отложенные и обратимые операции

Операция как объект: очереди ввода, undo/redo, способности, сетевые команды.

```csharp
public interface ICommand
{
    void Execute();
    void Undo(); // опционально
}

public sealed class MoveCommand : ICommand
{
    private readonly Unit _unit;
    private readonly Vector2Int _from;
    private readonly Vector2Int _to;

    public MoveCommand(Unit unit, Vector2Int to)
    {
        _unit = unit;
        _from = unit.Cell;
        _to = to;
    }

    public void Execute() { _unit.SetCell(_to); }
    public void Undo() { _unit.SetCell(_from); }
}
```

Очередь + undo:

```csharp
public sealed class CommandHistory
{
    private readonly Stack<ICommand> _done = new Stack<ICommand>();

    public void Run(ICommand command)
    {
        command.Execute();
        _done.Push(command);
    }

    public void UndoLast()
    {
        if (_done.Count > 0) _done.Pop().Undo();
    }
}
```

## Когда

- Нужны undo/redo, реплеи, очередь действий, отвязка input→action.
- Не нужен: прямой вызов метода проще (не плодите команду ради команды).
- В Unity Input System `InputAction` callbacks уже дают событийный слой — Command поверх нужен только для undo/очереди.
