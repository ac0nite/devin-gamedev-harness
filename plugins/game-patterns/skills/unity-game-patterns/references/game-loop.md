# Game Loop — встроен в Unity

Unity не даёт писать свой `while(true)`-цикл — `Update`, `FixedUpdate`,
`LateUpdate` и есть фазы игрового цикла. Паттерн = понимание их ролей.

## Фазы

| Коллбек | Когда | Для чего |
|---|---|---|
| `FixedUpdate` | по физическому шагу (0.02с по умолчанию) | физика, Rigidbody, детерминированная симуляция |
| `Update` | каждый кадр | ввод, логика, движение transform'ов |
| `LateUpdate` | после всех Update | камера, следование за целью — когда цель уже обновилась |
| `OnGUI`/`OnRenderObject` | фазы рендера | IMGUI, пост-эффекты |

## Важно для симуляции

```csharp
public sealed class Sim : MonoBehaviour
{
    private float _accumulator;
    private const float Step = 1f / 60f; // фиксированный шаг

    private void Update()
    {
        _accumulator += Time.deltaTime;
        while (_accumulator >= Step)
        {
            Tick(Step);           // детерминированная симуляция
            _accumulator -= Step;
        }
    }
}
```

Это «fixed timestep» из книги Nystrom — отвязывает симуляцию от FPS.
В Unity аналог — `FixedUpdate` + `Time.fixedDeltaTime`.

## Правила

- Детерминированная логика (симуляция, реплеи) — в `FixedUpdate` или ручной accumulator-цикл;
- визуальные апдейты — в `Update`;
- камера и следование — в `LateUpdate`, после движения целей.
