# Результаты: внедрение `feature/doc-layout` в `main`

## T01 — подготовка интеграционной ветки

Дата: 2026-11-29.

- Tracked-дерево было чистым; в `git status` были только untracked-файлы пользователя.
- `main` и `origin/main` совпадали на `a0dd6d61dc136a0d152a6374d5a1e40c3c35cf6d`.
- Создана ветка `integrate/doc-layout` от `main` без rebase/force-push `feature/doc-layout` и без push.
- Проверки: `git diff --check` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings.
- Untracked-файлы не потеряны и не staged: `.devin/plans/prompt-update-menu-rework.md`, `Logs.meta`.

Статус: DONE.

## T02 — перенос и семантическое слияние doc-layout

Дата: 2026-11-29.

- Патч `8e1bff5..3da63f5` по `plugins/process-story` и `plugins/harness-guide` применён через `git apply --3way`.
- Конфликты в `process-story/AGENTS.md` и `harness-guide/general-guideline` разрешены в пользу актуального `main`: compact-формат, evidence-дисциплина, dormant Rider, экономия токенов и обновление harness сохранены.
- В `doc-layout.md` зафиксирована адресация: один комплект на корень `docs/`; несколько комплектов в одном `docs/` не используются.
- Владение конвертами уточнено: конверт обновляется или регенерируется вместе с правкой первичного ТЗ, а не редактируется напрямую в обход него.
- `tasks/<итерация>/T-N.md` описан как возможный вход истории; отсутствие конверта не блокирует старт. `checklist.md` читается на done-гейте только если история относится к комплекту, где такой файл есть.
- `harness-guide` упоминает `doc-layout` только условно для проектов с подключённым `plugins/process-story`.
- Добавлены `plugins/process-story/skills/design-docs/references/doc-layout.md` и `.meta`; GUID `29c8613561c94b8ca1282b6e3e2dec89` уникален. Пустые YAML-поля `.meta` записаны без хвостовых пробелов — такой формат уже есть в `plugins/style-lean/**`.
- Scope-проверка: в diff нет `plugins/lib-mirror/**`, `plugins/netcode-patterns/**` и `package.json`.
- Проверки: `git diff --cached --check` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings; все ссылки на `doc-layout.md` указывают на существующий файл.

Статус: DONE.

## T03 — проверка, ревью и фиксация doc-layout

Дата: 2026-11-29.

- Независимое read-only semantic review проверяло потерю правил `main`, обязательность конвертов/`checklist.md`, владение конвертами, адресацию комплекта, условность ссылок из `harness-guide` и scope.
- Первый проход: Blocker/Major нет, `gate: passed`; найдены один Low и два Info по адресации корня, имени индекса нового комплекта и типу строки `doc-layout` в таблице. Все три устранены.
- Повторный проход дополнительно нашёл Info о дублирующейся ссылке в соседних правилах `design-docs`; дубль устранён.
- Финальный проход: Blocker/Major/Low/Info нет, `gate: passed`, `Verdict: ship`.
- MCP `harness-check` недоступен (`mcp_list_tools` failed), проверки выполнены CLI-фолбэком `python3 scripts/audit.py`.
- Перед коммитом версия `package.json` повышена с `0.1.52` до `0.1.53`.
- Коммит содержит только doc-layout, план/результаты и bump версии; Mirror-файлов в коммите нет.

Статус: DONE.

## T04 — проверка Mirror-утверждений против upstream

Дата: 2026-11-29.

Проверен точный diff `df81e4f` по `plugins/lib-mirror` и `plugins/netcode-patterns`.
Upstream: `MirrorNetworking/Mirror` `v96.11.6`, commit `ff17fbd`; повторная проверка GitHub API показала, что это последний semver-тег и последний опубликованный non-draft/non-prerelease GitHub release на дату проверки. Основной источник — исходный код тега `v96.11.6`; gitbook использован только как secondary source, потому что местами описывает master или устаревшее поведение.

| Claim | Источник | Verdict | Действие в тексте |
|---|---|---|---|
| `NetworkClient.Shutdown()` очищает message handlers и spawn/unspawn handlers; перерегистрация возможна в `public virtual OnStartClient()` | [NetworkClient.cs#L2007-L2023][ref1], [NetworkClient.cs#L1042-L1047][ref2], [NetworkManager.cs#L1451-L1452][ref3] | VERIFIED | Переносить. Факт ограничить тем, что очистка происходит в `Shutdown()`; регистрация в `OnStartClient()` — рабочий extension point. |
| `RegisterClientMessages()` является private non-virtual и не может быть extension point | [NetworkManager.cs#L757-L773][ref4], [C# access modifiers][ref5] | VERIFIED | Переносить. Метод объявлен без access modifier и без `virtual`; для члена класса это `private`. |
| `RegisterSpawnHandler` требует non-null `UnSpawnDelegate`; null приводит к `LogError` и отсутствию регистрации | [NetworkClient.cs#L997-L1008][ref6] | VERIFIED | Переносить. |
| `SpawnMessage` содержит `scale`; стандартный prefab-path его игнорирует, поэтому `msg.scale` надо применять вручную в handler wrapper | [Messages.cs#L65-L82][ref7], [NetworkClient.cs#L1239-L1269][ref8], [NetworkClient.cs#L1145-L1159][ref9], [NetworkClient.cs#L1598-L1605][ref10] | FALSE | Не переносить в текущем виде. `Instantiate` получает только position/rotation, но `ApplySpawnPayload` устанавливает `transform.localScale = message.scale` для любого `NetworkIdentity`, возвращённого из `SpawnPrefab`/`SpawnSceneObject`, поэтому ручное применение `msg.scale` в custom handler не требуется. Допустимо только точное замечание, что scale не передаётся в сам вызов `Instantiate`. |
| Серверного spawn handler нет; `NetworkServer.Spawn(go)` и ready-instance `AddPlayerForConnection(conn, player)` принимают готовый объект; default player path — bare `Instantiate(playerPrefab)` | [NetworkServer.cs#L1701-L1726][ref11], [NetworkServer.cs#L1241-L1275][ref12], [NetworkManager.cs#L1366-L1374][ref13], [custom spawn functions][ref14] | VERIFIED | Переносить. Учитывать перегрузку `NetworkServer.Spawn(GameObject, uint assetId, NetworkConnectionToClient)` как вариант для dynamic prefabs, но DI по-прежнему выполнять на app-уровне до вызова. Для player использовать non-obsolete `AddPlayerForConnection(conn, player)` без `assetId`. |
| `NetworkServer.SpawnObjects()` выполняется внутри `FinishLoadScene` перед `OnServerSceneChanged`; `FinishLoadScene` — `protected` non-virtual | [NetworkManager.cs#L993-L1018][ref15], [NetworkManager.cs#L1055-L1078][ref16] | VERIFIED | Переносить только этот факт. |
| Для server scene pass обязательно подписаться на `SceneManager.sceneLoaded` в `Awake` до `base.Awake()`, потому что Mirror's `OnSceneLoaded` подписывается в `base.Awake()` и первым дойдёт до `SpawnObjects` | [NetworkManager.cs#L223-L236][ref17], [NetworkManager.cs#L953-L968][ref18], [NetworkManager.cs#L993-L1078][ref19], [NetworkManager.cs#L359-L379][ref20], [NetworkManager.cs#L517-L563][ref21] | FALSE | Не переносить в текущем виде. `OnSceneLoaded` вызывает `SpawnObjects()` только для `LoadSceneMode.Additive`; при normal flow `SpawnObjects()` идёт позже через `FinishLoadScene`, поэтому универсальное требование до `base.Awake()` неверно. Для runtime server-спавна используйте `OnStartServer()`; `sceneLoaded` до `base.Awake()` — только для additive scene-object pass. |
| `ServerChangeScene` только инициирует загрузку сцены | [NetworkManager.cs#L817-L860][ref22] | VERIFIED | Переносить с уточнением: он инициирует async-загрузку, устанавливает `networkSceneName` и `NetworkServer.isLoadingScene`, вызывает `OnServerChangeScene` и при активном сервере рассылает клиентам `SceneMessage`. |
| В `OnClientSceneChanged` код до `base` выполняется до отправки `NetworkClient.Ready()`; scene NBs идут через `PrepareToSpawnSceneObjects` + `SpawnSceneObject(sceneId)`, а не через custom spawn handlers | [NetworkManager.cs#L1427-L1437][ref23], [NetworkManager.cs#L1389-L1404][ref24], [NetworkServer.cs#L1416-L1492][ref25], [NetworkClient.cs#L1204-L1290][ref26], [NetworkClient.cs#L1303-L1341][ref27] | VERIFIED | Переносить с точностью: `Ready()` отправляется внутри default `OnClientSceneChanged`; если override не вызывает `base`, этого не происходит. `SpawnObserversForConnection` запускается из `SetClientReady` только при уже установленном `conn.identity`; в default flow spawn-сообщения идут после ready/add-player цепочки, а не мгновенно после одного `Ready()`. |
| При overlapping `assetId` в `spawnPrefabs`/`playerPrefab` и custom handlers Mirror пишет warning/error; runtime custom handler проверяется раньше prefab-path и побеждает | [NetworkManager.cs#L768-L772][ref28], [NetworkClient.cs#L686-L699][ref29], [NetworkClient.cs#L1022-L1031][ref30], [NetworkClient.cs#L1239-L1269][ref8] | VERIFIED | Переносить рекомендацию избегать double registration. Точно указать фактическое поведение: регистрация не прерывается после warning/error, обе записи могут существовать, а runtime сначала ищет custom handler. Не использовать комментарий upstream на строке 1024 как источник: он противоречит исполняемому коду и соседнему комментарию о порядке проверки. |
| `NetworkManager` автоматически регистрирует `playerPrefab`/`spawnPrefabs` как prefabs до `OnStartClient()`; custom handlers для тех же `assetId` создают overlap и вызывают warning/error | [NetworkManager.cs#L419-L430][ref31], [NetworkManager.cs#L757-L773][ref4], [NetworkClient.cs#L1022-L1031][ref30], [NetworkClient.cs#L951-L970][ref32] | VERIFIED | Для catalog-driven custom handlers `playerPrefab` должен быть `null`, а `spawnPrefabs` не содержать тех же `assetId`; иначе перед `RegisterSpawnHandler` нужен `NetworkClient.UnregisterPrefab(prefab)`. В примере `NetManager` для T05 явно обнулять эти поля в `Awake` или зафиксировать это как требование к настройке в Inspector. |
| Комментарий upstream `NetworkClient.cs#L1024` («prefabs before handler») не соответствует исполняемому коду | [NetworkClient.cs#L1022-L1031][ref30], [NetworkClient.cs#L1241-L1269][ref33] | VERIFIED | Не использовать как источник. Фактическое поведение: `RegisterSpawnHandler` не прерывает регистрацию после `LogError`, а runtime `SpawnPrefab` сначала проверяет custom handler. |
| `identity.ResetState()` вызывается после unspawn handler в актуальной версии Mirror | [NetworkClient.cs#L1975-L1980][ref34], [NetworkServer.cs#L1863-L1891][ref35] | VERIFIED | Переносить. В `v96.11.6` host-mode server unspawn вызывает client unspawn handler до последующего `ResetState()`. Это точнее gitbook-формулировки, будто в host mode unspawn handlers не вызываются. |
| Spawn delegates синхронны: `SpawnDelegate`/`SpawnHandlerDelegate` возвращают `GameObject`, `UnSpawnDelegate` возвращает `void` | [Utils.cs#L13-L19][ref36] | VERIFIED | Переносить. |
| `assetId` — `uint`, отображение GUID делается через `AssetGuidToUint` | [NetworkIdentity.cs#L138-L155][ref37], [NetworkIdentity.cs#L397-L400][ref38] | VERIFIED | Переносить. Точное отображение: `(uint)guid.GetHashCode()`. |
| Unknown `assetId`: Mirror логирует `Failed to spawn server object` и не создаёт объект | [NetworkClient.cs#L1274-L1275][ref39] | VERIFIED | Переносить. |
| `identity.ResetState()` сбрасывает network state Mirror, а не пользовательское gameplay-состояние pooled object | [NetworkIdentity.cs#L1664-L1694][ref40] | VERIFIED | Добавить уточнение, если текст про pooling останется: порядок client unspawn — `OnStopLocalPlayer`/`OnStopClient` → custom unspawn handler → `identity.ResetState()`. Mirror очищает `netId`, client/server/authority/local-player flags и connection/observer state; HP, cooldowns, gameplay flags и подписки пользователь обязан сбрасывать сам. |

[ref1]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L2007-L2023
[ref2]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1042-L1047
[ref3]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1451-L1452
[ref4]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L757-L773
[ref5]: https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/language-specification/classes#1536-access-modifiers
[ref6]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L997-L1008
[ref7]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/Messages.cs#L65-L82
[ref8]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1239-L1269
[ref9]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1145-L1159
[ref10]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1598-L1605
[ref11]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkServer.cs#L1701-L1726
[ref12]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkServer.cs#L1241-L1275
[ref13]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1366-L1374
[ref14]: https://mirror-networking.gitbook.io/docs/manual/guides/gameobjects/custom-spawnfunctions.md
[ref15]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L993-L1018
[ref16]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1055-L1078
[ref17]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L223-L236
[ref18]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L953-L968
[ref19]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L993-L1078
[ref20]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L359-L379
[ref21]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L517-L563
[ref22]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L817-L860
[ref23]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1427-L1437
[ref24]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1389-L1404
[ref25]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkServer.cs#L1416-L1492
[ref26]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1204-L1290
[ref27]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1303-L1341
[ref28]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L768-L772
[ref29]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L686-L699
[ref30]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1022-L1031
[ref31]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L419-L430
[ref32]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L951-L970
[ref33]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1241-L1269
[ref34]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1975-L1980
[ref35]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkServer.cs#L1863-L1891
[ref36]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/Tools/Utils.cs#L13-L19
[ref37]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkIdentity.cs#L138-L155
[ref38]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkIdentity.cs#L397-L400
[ref39]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1274-L1275
[ref40]: https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkIdentity.cs#L1664-L1694

Итог для T05:

- Не переносить в текущем виде утверждение про игнорирование `scale` стандартным prefab-path и обязательное ручное применение `msg.scale`.
- Не переносить универсальное требование подписки на `SceneManager.sceneLoaded` до `base.Awake()`; для runtime server-спавна использовать `OnStartServer()` как основной extension point, а `SceneManager.sceneLoaded` до `base.Awake()` описывать только для additive-случая.
- Для catalog-driven custom handlers запретить overlap: `playerPrefab = null`, `spawnPrefabs` без тех же `assetId`; при необходимости вызывать `NetworkClient.UnregisterPrefab(prefab)` до `RegisterSpawnHandler`.
- Остальные lifecycle-утверждения переносимы с уточнениями из колонки действий.
- Архитектурные рекомендации про фасад, фабрику, DI и двухфазный прогрев каталога не являются утверждениями о внутреннем поведении Mirror; в T05 их следует оставлять рекомендациями, а не фактами upstream.

### Ограничения evidence и риски для T05/T06

- Evidence собран статическим чтением исходников, без runtime-проверки в Unity. Timing `SceneManager.sceneLoaded` против `FinishLoadScene` опирается на Unity lifecycle, а не на код Mirror, и не верифицирован.
- Host mode не покрыт в части spawn: custom spawn handlers для host-клиента не вызываются (объект один и тот же), а `OnClientSceneChanged` при стартовой загрузке сцены в host намеренно не вызывается ([NetworkManager.cs#L1046-L1053](https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1046-L1053)). В T05 client pass формулировать с оговоркой: в host он не нужен — server pass инжектит те же самые объекты.
- Комментарий upstream `NetworkClient.cs#L1024` противоречит коду; принято решение, что устарел комментарий, а не исполняемое поведение. Если upstream позже изменит поведение, рекомендацию double registration пересмотреть.
- Gitbook противоречит исходнику `v96.11.6` по host unspawn handlers — область дрейфует; перед T06 повторно проверить, что `v96.11.6` всё ещё последний release.
- `assetId = (uint)guid.GetHashCode()` — «deterministic» это комментарий Mirror, а не контракт .NET; коллизии возможны и почти не детектируются. Валидация каталога в документе закрывает это частично.
- VERIFIED claims не гарантируют корректность композиции примера: overlap `playerPrefab` в `NetManager` всплыл только на ревью. Пример кода в §7 не компилировался.

Статус: DONE.

## T05 — перенос и семантическое слияние Mirror DI

Дата: 2026-11-30.

- Патч `df81e4f^..df81e4f` по `plugins/lib-mirror` и `plugins/netcode-patterns` применён через `git apply --3way`. Конфликт в `plugins/lib-mirror/AGENTS.md` разрешён в пользу compact-версии актуального `main`; добавлена одна строка task-map про DI/spawn factory, старые hard rules не возвращались, путь `skills/mirror-migrate/references/deprecated-api.md` сохранён.
- Актуальность upstream перепроверена на дату переноса: `v96.11.6` — последний semver-тег и последний опубликованный non-draft/non-prerelease GitHub release.
- По evidence-таблице T04 не перенесено утверждение про игнорирование `scale` и ручное применение `msg.scale`; универсальное требование `sceneLoaded` до `base.Awake()` заменено разделением normal/additive-путей и явной проверкой Unity timing для normal flow.
- Overlap custom handlers и prefab registrations описан по исполняемому коду: регистрация не прерывается, runtime сначала проверяет custom handler. Пример `NetManager` явно задаёт `playerPrefab = null` и очищает `spawnPrefabs` для catalog-driven режима.
- Уточнены lifecycle-формулировки: `Shutdown()` очищает message и spawn/unspawn handlers; `RegisterClientMessages()` не extension point; `ServerChangeScene` не сведён к «только запуску загрузки»; client `Ready()` описан с условиями вызова `base` и без утверждения мгновенного spawn traffic; добавлена host-mode оговорка; `ResetState()` не выдаётся за сброс gameplay-состояния.
- Cross-link в `plugins/netcode-patterns/.../ownership-spawning.md` сохранён в минимальной форме: одна строка-указатель «Mirror-реализация спавна через фабрику/DI: `/lib-mirror:mirror-scaffold` (§7)» вне нормативных пунктов, без дублирования архитектурного правила. Исходная строка патча, дублировавшая правило, не перенесена.
- По результатам ревью исправлено: формулировка про `spawnPrefabs`/`assetId` уточнена до `NetworkIdentity.assetId` префаба; пример `NetManager` собран в один класс с `Awake`/`OnStartClient`/`OnServerAddPlayer`; добавлен порядок client unspawn (`OnStopLocalPlayer`/`OnStopClient` → unspawn handler → `ResetState()`); порядок шагов `ServerChangeScene` записан последовательно; host-mode оговорка снабжена ссылкой на upstream `NetworkManager.cs#L1046-L1053`.
- Scope-проверка переносимого патча: в нём нет `plugins/process-story/**`, `plugins/harness-guide/**` и `package.json`.
- Проверки: `git diff --cached --check` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings.

Статус: DONE.

## T06 — проверка, ревью и коммит Mirror DI

Дата: 2026-11-30.

- `git diff --check` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings.
- `python3 scripts/audit.py freshness` завершился без сетевых сбоев: 13 библиотек up to date, 0 outdated; `lib-prime-tween` и `lib-animancer` не проверяются из-за отсутствия semver-тегов. Строка `lib-mirror: no version pinned` — PENDING как результат проверки pinned-версии: сканер перезаписывает найденный `upstream-version` последним `SKILL.md` без маркера. Ручная проверка показала `upstream-version: 96.11.6` в `plugins/lib-mirror/skills/mirror/SKILL.md`.
- Актуальность upstream перепроверена напрямую: последний semver-тег Mirror — `v96.11.6` (`ff17fbd`); последний опубликованный GitHub release — `v96.11.6`, non-draft/non-prerelease, published at `2026-11-18T11:17:41Z`.
- Маркеры во всех изменённых Mirror-файлах согласованы: `AGENTS.md`, `rules/mirror-conventions.md`, `skills/mirror-scaffold/SKILL.md`, `skills/mirror/SKILL.md` используют `Mirror v96.11.6`; hub-skill также несёт `upstream-version: 96.11.6`. Неизменённые артефакты плагина с `v96.11.4` в scope этого diff не входили и не выдаются за регенерированные.
- Точечный mirror-check сгенерированного содержимого: `hooks.json` парсится через `jq`; оба hook-скрипта исполняемые, deprecated-hook на positive-input выдаёт валидный JSON с warning, на negative-input молчит, оба выхода с кодом 0; deprecated API из `skills/mirror-migrate/references/deprecated-api.md` в §7 `mirror-scaffold` не используется.
- Финальный ревью-проход нашёл две проблемы композиции/фактологии, исправленные до коммита:
  - вариант с `playerPrefab = null` ломал стандартный add-player flow: `OnServerAddPlayerInternal` при `autoCreatePlayer && playerPrefab == null` пишет ошибку и возвращается до вызова `OnServerAddPlayer` ([NetworkManager.cs#L1192-L1208](https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkManager.cs#L1192-L1208)). Пример переведён на разрешённый evidence-путь: `playerPrefab` остаётся назначенным для manager flow, а client-side prefab registrations с overlapping `assetId` снимаются через `NetworkClient.UnregisterPrefab(prefab)` перед `RegisterSpawnHandler`.
  - универсальный порядок `OnStopLocalPlayer`/`OnStopClient` → unspawn handler → `ResetState()` верен только для client destroy-message path ([NetworkClient.cs#L1965-L1980](https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkClient.cs#L1965-L1980)); в host-mode server unspawn handler вызывается раньше stop-callbacks ([NetworkServer.cs#L1863-L1891](https://github.com/MirrorNetworking/Mirror/blob/v96.11.6/Assets/Mirror/Core/NetworkServer.cs#L1863-L1891)). Формулировка в §7 разделена по путям, pooling не опирается на единый порядок.
- `rules/mirror-conventions.md` дополнительно сжат до нормативных правил; детали lifecycle, порядка регистрации и пример остаются только в `/lib-mirror:mirror-scaffold` §7.
- Scope коммита проверен: нет `plugins/process-story/**`, `plugins/harness-guide/**`; untracked-файлы пользователя `.devin/plans/prompt-update-menu-rework.md` и `Logs.meta` не staged.
- `origin/main` после `git fetch origin main` не ушёл вперёд (`a0dd6d6`, версия `0.1.52`). Ветка уже содержит doc-layout bump до `0.1.53`, поэтому версия для Mirror DI повышена до `0.1.54`.

Статус: DONE.

## Правки по ревью T06 (post-commit)

Дата: 2026-11-30.

- Исправлен баг агрегации в `scripts/audit.py check_freshness`: раньше `documented` перезаписывался результатом каждого `SKILL.md` в walk-порядке, и финальный файл без маркера обнулял найденный `upstream-version` (отсюда ложное `lib-mirror: no version pinned`). Теперь explicit `upstream-version` маркеры собираются по всем skill-файлам и побеждают number-heuristic; эвристика без explicit-маркеров детерминирована (max). После правки: `14 libs up to date, 0 outdated`, `lib-mirror` больше не в unchecked — PENDING из секции T06 закрыт.
- В примере `NetManager` (§7 mirror-scaffold) добавлен комментарий, что поля `factory`/`catalog`/`playerAssetId` связываются composition root до старта сети, — иначе при копировании примера без DI-контекста читатель получал бы NRE.
- Dense-буллет про facade/server-spawn в `rules/mirror-conventions.md` разбит на два для читаемости.
- Проверки: `git diff --check` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings; `python3 scripts/audit.py freshness` — `lib-mirror` up to date.
- Версия `package.json` не повышалась повторно: правки входят в тот же блок Mirror DI, для которого bump до `0.1.54` уже выполнен (один bump на блок по плану).

## T07 — решение пользователя и merge в `main`

Дата: 2026-11-30.

- Перед подготовкой сводки и повторно перед merge `main` совпадал с `origin/main` на `a0dd6d6`; новых коммитов в `main` не было.
- Пользователь выбрал порядок: сначала `integrate/doc-layout`, затем `integrate/mirror-spawn-di`.
- Выполнены локальные merge-коммиты:
  - `85e37e7` — слияние doc-layout;
  - `2e72471` — слияние Mirror DI.
- Конфликтов при merge не было. Push не выполнялся.
- Проверки результата в `main`: `git diff --check` — чисто; `git diff --check origin/main...HEAD` — чисто; `python3 scripts/audit.py validate` — 0 errors, 0 warnings; `python3 scripts/audit.py freshness` — 14 библиотек up to date, 0 outdated, 3 unchecked без upstream.
- После попадания `bb4918a` в `main` ложное `lib-mirror: no version pinned` не воспроизводится. `lib-prime-tween` и `lib-animancer` остаются непроверяемыми из-за отсутствия semver-тегов.
- Остающиеся ограничения evidence не закрыты merge: проверка Mirror выполнена статически без runtime в Unity; timing `SceneManager.sceneLoaded` против `FinishLoadScene` не верифицирован; пример §7 не компилировался.
- Untracked-файлы пользователя `.devin/plans/prompt-update-menu-rework.md` и `Logs.meta` не включались в merge и коммиты.
- По решению пользователя статус T07 фиксируется отдельным коммитом в `main`; версия `package.json` повышена с `0.1.54` до `0.1.55`.

Статус: DONE.
