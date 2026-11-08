# Bytecode — поведение как данные

Вместо кода — последовательность команд, интерпретируемая движком.
Используется для скриптинга, редакторов, сетевой синхронизации.

```csharp
public enum Op { Move, Wait, Attack, Turn }

public struct Instruction
{
    public Op Op;
    public float Arg;
}

public sealed class BehaviorVM
{
    private readonly List<Instruction> _program;
    private int _ip;

    public BehaviorVM(List<Instruction> program)
    {
        _program = program;
    }

    public bool Step(Unit unit, float deltaTime)
    {
        if (_ip >= _program.Count) return false;
        var instr = _program[_ip];
        switch (instr.Op)
        {
            case Op.Move: unit.Move(instr.Arg); break;
            case Op.Wait: /* таймер */ break;
            case Op.Attack: unit.Attack(); break;
        }
        _ip++;
        return true;
    }
}
```

Программа приходит из данных (JSON, редактор, сеть), не из C#-кода.

## Когда

- Пользовательский скриптинг / моды;
- визуальный редактор поведения (узлы → скомпилированная последовательность);
- replay/детерминизм: одна программа исполняется идентично на всех машинах.

## Альтернативы в Unity

- ScriptableObject с `enum`-командами + switch-интерпретатор — проще, чем полноценный язык;
- Unity Visual Scripting / Shader Graph — уже готовый bytecode-подход;
- Roslyn `CSharpCompilation` — компиляция пользовательского C# в рантайме (тяжело, только когда нужна полная мощь языка).
