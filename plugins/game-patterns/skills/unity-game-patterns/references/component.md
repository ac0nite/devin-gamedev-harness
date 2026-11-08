# Component — композиция поведения

Встроен в Unity — это и есть суть GameObject/MonoBehaviour.
Паттерн важен как дисциплина: маленькие специализированные компоненты
вместо «суперкомпонента».

## Хорошо

```csharp
// GameObject «Enemy»: несколько одноответственных компонентов
public sealed class Health : MonoBehaviour { /* только здоровье */ }
public sealed class Mover : MonoBehaviour { /* только движение */ }
public sealed class Damager : MonoBehaviour { /* только нанесение урона */ }
```

Связь между ними — через `RequireComponent` и ссылки в `Awake`:

```csharp
[RequireComponent(typeof(Health))]
public sealed class Damager : MonoBehaviour
{
    private Health _health;

    private void Awake()
    {
        _health = GetComponent<Health>();
    }

    public void Hit(int damage)
    {
        _health.TakeDamage(damage);
    }
}
```

## Плохо (анти-паттерн)

```csharp
public sealed class Enemy : MonoBehaviour // god component
{
    // + здоровье, + движение, + анимация, + звук, + UI-счётчик, + лут...
}
```

## Правила

- Один компонент — одна ответственность; связи через `GetComponent` в `Awake`, `RequireComponent`, ссылки в инспекторе.
- Не плодите компоненты ради структуры: если два поведения всегда живут вместе — один компонент.
- Композиция данных (профили SO) — для вариативности, компоненты — для организации. Это разные слои, не дублируют друг друга.
