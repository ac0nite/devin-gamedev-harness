# Prototype — клонирование вместо конструирования

В Unity `Instantiate(prefab)` и есть Prototype — паттерн встроен.
Полезны сценарии клонирования данных и runtime-модификации.

## Клонирование SO-конфигов

Нельзя править ассет SO напрямую в плеере — изменения попадут в ассет.
Для runtime-копий:

```csharp
var runtimeConfig = ScriptableObject.Instantiate(sourceConfig);
runtimeConfig.name = sourceConfig.name + " (runtime)";
runtimeConfig.SetDifficulty(hard); // правим копию, ассет не тронут
```

## Deep copy plain C# данных

```csharp
public sealed class Loadout
{
    public List<string> Items = new List<string>();

    public Loadout Clone()
    {
        return new Loadout { Items = new List<string>(Items) };
    }
}
```

Альтернатива — сериализация как универсальный clone:

```csharp
public static T DeepCopy<T>(T source)
{
    var json = JsonUtility.ToJson(source);
    return JsonUtility.FromJson<T>(json); // работает для [Serializable]-типов
}
```

## Когда

- Prefab/базовый объект настроен в инспекторе → клонировать, не пересобирать кодом.
- Динамическая модификация разделяемых данных (см. Flyweight) — клонировать ассет.
- Внимание: `Instantiate` SO в рантайме создаёт объект, который надо уничтожить (`Destroy`), иначе утечка.
