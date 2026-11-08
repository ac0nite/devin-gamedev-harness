# Subclass Sandbox — каркас + точки расширения

Базовый класс реализует алгоритм, а конкретные шаги отдаёт
подклассам через abstract/virtual-методы.

```csharp
public abstract class Ability
{
    public void Activate(Unit caster)
    {
        if (!CanUse(caster)) return;
        ConsumeCost(caster);
        DoEffect(caster);    // подкласс определяет эффект
        SpawnVisuals(caster); // общий код остаётся в базе
    }

    protected abstract void DoEffect(Unit caster);
    protected virtual bool CanUse(Unit caster) => true;
    protected virtual void ConsumeCost(Unit caster) { }
}

public sealed class Fireball : Ability
{
    [SerializeField] private int _damage = 10;

    protected override void DoEffect(Unit caster)
    {
        // конкретный эффект огненного шара
    }
}
```

## Когда

- Общий каркас, разные эффекты: способности, ИИ-действия, состояния UI;
- шаблонный алгоритм без полной замены реализации.

## В Unity-эквиваленте

Это по сути `ScriptableObject` + `abstract`-методы (см. Strategy):
`MovementProfile : ScriptableObject` — subclass sandbox, где
подклассы реализуют `CreateStrategy`. Разница: SO-вариант не привязывает
к иерархии MonoBehaviour — предпочтительнее для данных.
