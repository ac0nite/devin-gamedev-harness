---
name: vcontainer
description: >
  DI-контейнер со scoping вместо .Instance/statics
---

# VContainer

VContainer (hadashiA/VContainer) — лёгкий DI для Unity: LifetimeScope, ITickable, IStartable.

```csharp
public sealed class GameLifetimeScope : LifetimeScope
{
    protected override void Configure(IContainerBuilder builder)
    {
        builder.Register<ScoreSystem>(Lifetime.Scoped);
        builder.RegisterEntryPoint<GamePresenter>();
    }
}
```

Install: `jp.hadashikick.vcontainer` (OpenUPM/git). Scoping: Singleton/Scoped/Transient, не «всё singleton» (см. запреты). Альтернатива: Reflex (ещё легче), Zenject/Extenject (тяжелее).

Ловушка пула: `IObjectResolver.Instantiate(prefab)` восстанавливает
`activeSelf` клона из префаба — активный префаб включит объект сразу,
ранний `OnEnable` сработает до готовности. Спавнить под неактивным
pool-root, инициализировать и только потом `SetActive(true)`.

Upstream: hadashiA/VContainer, upstream-version: 1.19.0
