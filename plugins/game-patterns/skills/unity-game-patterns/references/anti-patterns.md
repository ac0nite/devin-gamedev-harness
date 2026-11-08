# Анти-паттерны C# для Unity и gamedev

Проверочный список: «плохо → почему → хорошо». Для ревью кода и профилактики.

## Архитектурные

### God object
```csharp
// Плохо
public sealed class GameManager : MonoBehaviour
{
    public Player Player; public UIController UI; public AudioSystem Audio;
    public SaveSystem Save; public NetworkSystem Net; public ScoreSystem Score;
    // + всё, что захочется добавить позже
}

// Хорошо: подсистемы + composition root
public sealed class GameBootstrap : MonoBehaviour
{
    private void Awake()
    {
        var score = new ScoreSystem();
        var save = new SaveSystem();
        var audio = new AudioSystem();
        // инъекция вниз, не статики
    }
}
```
Признак: класс с >3 ответственностями или растущим списком публичных полей-менеджеров.

### `.Instance` singleton в бизнес-логике
```csharp
// Плохо
var score = ScoreManager.Instance.Score; // скрытая зависимость

// Хорошо: явная зависимость через конструктор или composition root
public sealed class HudPresenter
{
    private readonly ScoreSystem _score;
    public HudPresenter(ScoreSystem score) { _score = score; }
}
```
Singleton допустим для engine-facing точки входа (audio, scene loader) — см. `singleton.md`.

### Наследование вместо композиции
```csharp
// Плохо
public class Enemy { } → public class FlyingEnemy : Enemy { } → public class Boss : FlyingEnemy { }
// Boss не летает → сломанная иерархия

// Хорошо: Enemy + профили (Movement, Interaction) через данные
// см. type-object-so.md
```

### Ветвление по типу в общих системах
```csharp
// Плохо
private void Interact(Animal a, Animal b)
{
    if (a is Frog f) f.Croak();
    if (b is Snake s) s.Hiss();
}

// Хорошо: полиморфизм или данные (InteractionProfile.CanAttack)
```

### Бизнес-логика в View
```csharp
// Плохо: кнопка пересчитывает здоровье
public sealed class HealthBar : MonoBehaviour
{
    private void OnDamage() { _health -= 10; UpdateBar(); }
}

// Хорошо: View пассивная, логика в Presenter/модели — см. mvp.md
```

## Unity API

### Find-поиск в рантайме
```csharp
// Плохо
var player = Object.FindFirstObjectByType<Player>(); // скрытая зависимость, медленно

// Хорошо: ссылка в инспекторе или инъекция
[SerializeField] private Player _player;
// или public void Construct(Player player)
```

### GetComponent в горячем пути
```csharp
// Плохо
private void Update()
{
    var health = GetComponent<Health>(); // каждый кадр
    health.Tick();
}

// Хорошо
private Health _health;
private void Awake() { _health = GetComponent<Health>(); }
private void Update() { _health.Tick(); }
```
То же для `Camera.main`, `transform`, `gameObject` — кэшировать.

### Instantiate/Destroy в горячем пути
```csharp
// Плохо: GC + аллокация каждый выстрел
var bullet = Instantiate(_prefab, pos, rot);
Destroy(bullet, 2f);

// Хорошо: ObjectPool — см. factory-pool.md
```

### new WaitForSeconds каждый вызов
```csharp
// Плохо: аллокация на каждой итерации
yield return new WaitForSeconds(0.5f);

// Хорошо: кэшировать
private static readonly WaitForSeconds _halfSec = new WaitForSeconds(0.5f);
yield return _halfSec;
```

### Строки для Animator/тегов/слоёв
```csharp
// Плохо
_animator.Play("Attack");
gameObject.CompareTag("Enemy");

// Хорошо: hash + константы
private static readonly int AttackHash = Animator.StringToHash("Attack");
_animator.Play(AttackHash);
// тег — через [Tag] поле или TagHash
```

### OnGUI для игрового UI
```csharp
// Плохо: IMGUI не для продуктового UI
private void OnGUI() { GUI.Label(rect, "Score"); }

// Хорошо: uGUI Canvas / UI Toolkit
```

### SendMessage/BroadcastMessage
```csharp
// Плохо: строковая связность, не видна в рефакторинге
SendMessage("TakeDamage", 10);

// Хорошо: интерфейс IDamageable + прямой вызов
```

### DontDestroyOnLoad без нужды
```csharp
// Плохо: сцена грузится заново → дубли объекта
DontDestroyOnLoad(gameObject);

// Хорошо: либо MonoSingleton с защитой от дублей (singleton.md),
// либо сервисная сцена/additive loading по архитектуре.
```

### Invoke вместо корутины
```csharp
// Плохо: строковый метод, нельзя отменить/запустить с аргументом
Invoke("Respawn", 2f);

// Хорошо: корутина
StartCoroutine(RespawnAfter(2f));
```

## Производительность C#

### LINQ и замыкания в Update
```csharp
// Плохо: аллокация на каждом кадре
var alive = units.Where(u => u.Health > 0).ToList();

// Хорошо: цикл без аллокаций
for (int i = 0; i < units.Count; i++)
{
    if (units[i].Health > 0) { /* ... */ }
}
```
`foreach` по `List<T>`/`Array` в Unity 6 безопасен (struct-итератор), но по `IEnumerable`/`List<T>` через generic-переменные — boxing.

### Boxing struct в object
```csharp
// Плохо
object boxed = 42;          // аллокация
bool same = v1 == v2;       // == на структуре вызывает Equals(object) → boxing

// Хорошо: generic-контейнеры + IEquatable<T>
public struct Vec2 : IEquatable<Vec2> { public bool Equals(Vec2 other) => X == other.X && Y == other.Y; }
```

### params и string-конкатенация в горячем пути
```csharp
// Плохо: массив каждый вызов + новая строка
Debug.Log($"Score {a} {b} {c}"); // params + interpolation = аллокации

// Хорошо: кэш или StringBuilder; Debug — за #if UNITY_EDITOR/DEBUG-флагом
```

### Рефлексия в рантайме
```csharp
// Плохо
var method = typeof(T).GetMethod("OnHit"); method.Invoke(obj, args);

// Хорошо: кэшировать MethodInfo, source-gen (сериализация), DI-контейнер
// или явный вызов через интерфейс.
```

### is/as цепочки
```csharp
// Плохо
if (obj is A) ((A)obj).Do();
else if (obj is B) ((B)obj).Do();
else if (obj is C) ((C)obj).Do();

// Хорошо: switch pattern-matching или полиморфизм
```

## Сериализация и данные

### [FormerlySerializedAs] — молчаливый сброс
```csharp
// Плохо: переименовали поле → старые ассеты теряют значения
[FormerlySerializedAs("oldName")]
[SerializeField] private int _newName;

// Хорошо: явный перенос через Editor API при миграции ассетов
```

### mutable-данные в ScriptableObject
```csharp
// Плохо: SO общий для всех инстансов — правка видна всем
[SerializeField] private int _currentHealth; // в Definition!

// Хорошо: в Definition только конфиг; runtime-состояние в MonoBehaviour/стратегии
```

### UnityObject как ключ Dictionary
```csharp
// Плохо: объект уничтожен → ключ висят, dictionary протекает
Dictionary<GameObject, int> _cooldowns;

// Хорошо: хранить ID (int/GUID), маппить в объект на границе
```

### NewtonSoft/relection-serialization в рантайме
```csharp
// Плохо: тяжёлый рефлексивный JSON в горячем пути
var json = JsonConvert.SerializeObject(data);

// Хорошо: JsonUtility (быстрее, меньше аллокаций) или ручной парсинг;
// для бинарных — MessagePack/MemoryPack.
```

## Стиль и магия

### Magic numbers
```csharp
// Плохо
if (_health < 0.2f * _maxHealth) { _speed = 3.5f; }

// Хорошо: [SerializeField]/Config — именованные параметры
[SerializeField] private float _lowHealthRatio = 0.2f;
[SerializeField] private float _panicSpeed = 3.5f;
```

### Update для редких событий
```csharp
// Плохо
private void Update() { if (_ready && !_shown) ShowTutorial(); } // каждый кадр

// Хорошо: событие/OnEnable-коллбек — см. observer.md, update-method.md
```

### Пустые Unity-коллбеки
```csharp
// Плохо: Update() {} всё равно вызывается движком
private void Update() { }

// Хорошо: удалять неиспользуемые коллбеки
```

### public поля для данных
```csharp
// Плохо: инспектор пишет в public, извне тоже доступно
public int health;

// Хорошо: [SerializeField] private или свойство
[SerializeField] private int _health;
public int Health => _health;
```

### region для сокрытия беспорядка
```csharp
// Плохо: 800-строчный файл с #region Movement #region UI
// Хорошо: выносить в отдельные типы/файлы — один публичный тип = один файл
```

### async void и Task.Run для Unity API
```csharp
// Плохо
private async void Start() { await Load(); } // исключения теряются
await Task.Run(() => GetComponent<Transform>()); // Unity API не thread-safe

// Хорошо: async Task, Awaitable для Unity-операций,
// UnitySynchronizationContext для main-thread кода.
```

## Тестирование и инфраструктура

### Логика внутри MonoBehaviour
```csharp
// Плохо: для теста нужен GameObject/сцена
public sealed class Calculator : MonoBehaviour
{
    public int Add(int a, int b) => a + b;
}

// Хорошо: plain C# + интерфейс — тесты в EditMode без Unity
public sealed class Calculator
{
    public int Add(int a, int b) => a + b;
}
// MonoBehaviour-обёртка только привязывает к жизненному циклу.
```

### Time.time / Random в логике
```csharp
// Плохо: недетерминированно, не мокается
var dmg = Random.Range(5, 15);

// Хорошо: интерфейсы
public interface IRandom { int Range(int min, int max); }
// подставляется seed-фиксированный генератор в тестах.
```

## Сводная таблица

| Анти-паттерн | Признак | Лекарство |
|---|---|---|
| God object | много публичных полей-менеджеров | подсистемы + composition root |
| `.Instance` в бизнес-логике | скрытые зависимости | конструктор-инъекция |
| `FindFirstObjectByType` в Update | скрытые зависимости, медленно | инспектор/инъекция |
| `GetComponent` в Update | вызов каждый кадр | кэш в `Awake` |
| `Instantiate`/`Destroy` в горячем пути | GC + аллокации | `ObjectPool` |
| `new WaitForSeconds` в цикле | аллокация | кэш `YieldInstruction` |
| строки для Animator/тегов | строки в коде | `StringToHash`, константы |
| LINQ/`foreach`-boxing в Update | GC | `for`, `IEquatable<T>` |
| Boxing struct в object | аллокация | generics, `IEquatable` |
| `[FormerlySerializedAs]` | молчаливый сброс | миграция через Editor API |
| mutable в SO | общий ассет правится | данные в SO, состояние в runtime |
| magic numbers | неименованные константы | `[SerializeField]`/Config |
| Update для редких событий | опрос каждый кадр | события/очередь |
| пустые коллбеки | мёртвые вызовы | удалять |
| `async void`/`Task.Run` в Unity | исключения/потоки | `async Task`/`Awaitable` |
| логика в MonoBehaviour | нетестируемо | plain C# + интерфейсы |
