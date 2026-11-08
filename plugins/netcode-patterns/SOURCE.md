# Источники: netcode-patterns

- Glenn Fiedler, *Networking for Game Programmers* и *What Every Programmer Needs To Know About Game Networking* (gafferongames.com) — UDP, snapshot+delta, reliability over UDP, каналы.
- Gabriel Gambetta, *Fast-Paced Multiplayer* (gabrielgambetta.com) — client prediction, server reconciliation, entity interpolation.
- Valve, *Source Multiplayer Networking* — lag compensation, interpolation buffer, tick rate.
- Tim Sweeney, *The Unreal Networking Architecture* — actor replication, relevancy, ownership.
- Frohnmayer & Gift, *The TRIBES Engine Networking Model* — ghosting, event+state гибрид, prioritization.
- Paul Bettner & Mark Terrano, *1500 Archers on a 28.8* — deterministic lockstep (Age of Empires).
- Tony Cannon, *GGPO / Fight the Lag* — rollback netcode.
- Glazer & Madhav, *Multiplayer Game Programming* — систематизация всего стека.
- GDC: *I Shot You First* (Halo: Reach), *Overwatch Gameplay Architecture and Netcode*, Destiny/Titanfall talks — практика snapshot-auth, bandwidth, reconciliation.
- id Software write-ups по Quake/Quake 3 — snapshots, delta от baseline, accumulated prioritization.
- IT Hare, *Development and Deployment of Multiplayer Online Games* — инфраструктура, деплой, масштабирование.
- Документация Mirror, Netcode for GameObjects, Fish-Net, Photon (PUN/Fusion/Quantum), LiteNetLib/ENet — маппинг паттернов на API.
