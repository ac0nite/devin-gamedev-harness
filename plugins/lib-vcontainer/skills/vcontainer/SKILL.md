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
        builder.Register<ScoreSystem>(Lifetime.Singleton);
        builder.RegisterEntryPoint<GamePresenter>();
    }
}
```

Install: `jp.hadashikick.vcontainer` (OpenUPM/git). Scoping: Singleton/Scoped/Transient, не «всё singleton» (см. запреты). Альтернатива: Reflex (ещё легче), Zenject/Extenject (тяжелее).
