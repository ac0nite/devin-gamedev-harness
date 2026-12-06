# План Unity Harness Configurator

Дата: 2026-12-06
Ветка: `feature/harness-unity-configurator`
Статус: активный план; implementation ещё не начат.

## Цель

Создать Unity Editor tool для тонкой настройки Harness в проекте, но не как
«красивую панель советов». Tool является control plane: она редактирует
декларативную конфигурацию, показывает effective behavior и запускает validation.
Runtime enforcement остаётся в Harness hooks/router и обязан работать без
открытого Unity Editor.

Инвариант: каждая настройка в UI обязана иметь observable runtime effect или
честно отображаться как `advisory`, `platform-dependent`, `not implemented` либо
`overridden locally`.

## Архитектура

| Слой | Ответственность |
|---|---|
| Unity Editor tool | UI настройки, activation matrix, validation, preview эффекта |
| Shared config | Воспроизводимая project policy, коммитится в репозиторий |
| Local config | Персональные override машины/разработчика, не коммитится |
| Runtime config resolver | Объединяет shared+local в effective config без Unity |
| Harness hooks/router | Enforcement, routing, evidence, blocking/pending |
| CLI validators/tests | Schema validation и regression вне Unity |

Unity tool не должна быть единственным способом применить конфиг. Если Editor
закрыт или CI/CLI работает без Unity, hooks обязаны получить тот же effective
config самостоятельно.

## Config layers и precedence

Canonical format — JSON, потому что он strict-schema-friendly и не требует
внешнего YAML parser в Unity/C#.

1. `ProjectSettings/DevinHarness.json` — shared project policy, tracked.
2. `.devin/harness.local.json` — local override, ignored.
3. `.devin/harness.effective.json` — generated effective config, ignored.
4. `.devin/skill-activation.json` — generated activation state, ignored.

Precedence:

- explicit user instruction в prompt > local override > shared project policy >
  Harness defaults;
- local override может менять только поля, явно отмеченные как local-overridable;
- org/platform deny всегда сильнее project/local config;
- unknown keys и type mismatch — validation error, не silent ignore.

## Настраиваемые области

1. Plugin profile activation и priority.
2. Skill activation class: `enforced`, `routed`, `manual`, `reference`, `dormant`.
3. Dependency-aware routing: Mirror, MemoryPack, VContainer, Input System,
   Addressables, UI Toolkit, testing stack.
4. Process strictness: `strict`, `normal`, `manual`, `prototype`.
5. Gates: checkpoint/stage-log/review/subagent/workflow-log — required,
   optional или explicitly disabled.
6. Допустимые overrides: `quick answer`, `без субагентов`, `без ревью`,
   `process:manual`, `process:strict`.
7. Cost policy: max fanout, max parallel subagents, обязательный reviewer.
8. Path rules: Net, UI, Tests, Generated, Vendor, Docs.
9. Conflict winners: Mirror vs Netcode, MemoryPack vs MessagePack,
   selected tween engine, selected DI library.
10. Local machine integration: Unity Editor path/version, Rider MCP endpoint,
    local-only permissions.

## Пример shared config

```json
{
  "version": 1,
  "process": {
    "strictness": "normal",
    "requiredGates": ["checkpoint", "stage-log", "review", "workflow-log"],
    "allowOverrides": ["quick-answer", "no-subagents", "no-review"]
  },
  "activation": {
    "maxInjectedRoutes": 3,
    "manualSkills": ["process-verify:commit", "harness-test:harness-test"],
    "conflictWinners": {
      "netcode": "lib-mirror",
      "serialization": "lib-memorypack",
      "dependency-injection": "lib-vcontainer"
    }
  },
  "paths": {
    "networking": ["Assets/**/Net/**/*.cs", "Assets/Mirror/**/*.cs"],
    "tests": ["**/*Tests.cs", "Tests/**"],
    "generated": ["**/Generated/**"],
    "vendor": ["Assets/Mirror/**"]
  },
  "localPolicy": {
    "allowMachineOverrides": ["unityEditorPath", "riderEndpoint", "maxParallelSubagents"]
  }
}
```

Пример — контракт для обсуждения, не финальная JSON Schema.

## Фазы реализации

### U0 — schema-first foundation

1. Зафиксировать JSON Schema для shared/local/effective config.
2. Определить versioning/migration: unknown version блокирует enforcement.
3. Описать allowed keys, types, enums, precedence и local-overridable fields.
4. CLI validator работает без Unity.

Критерий: invalid config не silently ignored; ошибка называет exact path/field.

### U1 — runtime resolver

1. Реализовать deterministic resolver shared+local → effective.
2. Hooks читают effective config или resolve самостоятельно, если generated file
   отсутствует/устарел.
3. Resolver пишет `.devin/process-events.jsonl` event о применённых overrides.

Критерий: одинаковый input даёт одинаковый effective config в Unity, CLI и CI.

### U2 — skill activation router

1. Реализовать scan dependencies, asmdef, vendored paths, file types, symbols.
2. Сопоставлять activation metadata из skills с project facts.
3. Записывать winners/rejected alternatives/reasons в
   `.devin/skill-activation.json`.
4. UserPromptSubmit инжектирует максимум 1–3 compressed mandatory guidance
   blocks и ссылки на full skills.
5. PreToolUse/PostToolUse корректирует route по фактическим paths/symbols.

Критерий: project-specific winner выбирается deterministic, без reliance на
случайное semantic совпадение description.

### U3 — process gates consume config

1. `process-gate` читает strictness/requiredGates/overrides из effective config.
2. Config может ослабить только разрешённые gates; enforcement core нельзя
   выключить неявно.
3. Disabled/advisory gates попадают в final report как explicit policy, не как
   silently skipped.

Критерий: `prototype` не выглядит как поломка Harness; разница между explicit
policy и accidental skip видна в report.

### U4 — validation CLI + regression fixtures

1. `harness config validate` или эквивалентный script entrypoint.
2. Fixture projects: BattleCity-like Mirror/MemoryPack/VContainer/Input System,
   empty project, conflicting alternatives, manual-only skills.
3. Hook simulation tests для UserPromptSubmit/PreToolUse/Stop.
4. Live CLI sessions через `harness-test` для proof of model behavior.

Критерий: deterministic tests + live sessions обязательны; одного compile/test
недостаточно.

### U5 — Unity Editor configurator UI

Только после U0–U4 baseline.

1. Editor window для shared/local/effective views.
2. Таблица skills/plugins с columns: enabled, class, priority, matched reason,
   winner, rejected by conflict, runtime status.
3. Редактирование настроек с validation before save.
4. Preview diff: какие gates/routes изменятся до записи файла.
5. Кнопки validate/reload/reset local override/open effective config.
6. Для каждой настройки status: `enforced`, `advisory`, `platform-dependent`,
   `not implemented`, `overridden locally`.

Критерий: UI ничего не показывает как enforced, если runtime не enforce'ит это
фактически.

### U6 — Unity integration polish

1. Автоматически находить Unity project root и `.devin` state.
2. Отображать warnings: missing dependencies, vendored packages, stale effective
   config, schema migration needed.
3. Domain reload persistence test.
4. Editor assembly не должна протекать в runtime assembly.

Критерий: tool удобна в Editor, но не нужна для корректной работы runtime.

### U7 — rollout/migration

1. BattleCity как первый fixture/pilot.
2. Migration для проектов без config: defaults эквивалентны текущему behavior.
3. Документация: какую настройку где менять, что коммитить, что local.
4. Обновить `process-enforcement-plan.md` cross-links после стабилизации.

Критерий: проект без config не ломается; проект с config получает observable
difference.

## Тестовая матрица по изменениям

| Изменение | Реальный тест | Доказательство |
|---|---|---|
| JSON schema | valid/invalid fixtures через validator | invalid отклонён с exact field/path |
| precedence | конфликт shared/local/default | winner соответствует документированному precedence |
| resolver | запуск вне Unity с теми же файлами | одинаковый effective config в CLI/CI/Unity |
| Mirror routing | prompt про `NetworkBehaviour`/spawn в BattleCity fixture | Mirror winner; generic Netcode rejected с reason |
| MemoryPack routing | `MemoryPackable`/package fixture | MemoryPack winner; MessagePack rejected с reason |
| VContainer routing | asmdef/`LifetimeScope` fixture | VContainer route активен |
| Input routing | `.inputactions`/`InputAction` fixture | input-system + correctness активированы |
| UI Toolkit routing | `.uxml/.uss`/`UIDocument` fixture | UI Toolkit route активирован без слов пользователя |
| manual-only | prompt без `/commit` | `commit` не активируется автоматически |
| mutation gate | mutation до checkpoint/stage-log | block с exact missing artifact |
| mutation recovery | mutation после valid checkpoint/stage-log | действие разрешено |
| Stop gate | завершение без review/subagent evidence | один block + требование evidence/pending |
| explicit override | `quick answer`, `без субагентов` | отключается только названный gate и пишется event |
| Plan/Ask | live read-only session | read-only gates выполнены; mutation отсутствует; недоступное pending |
| observability | inspect `.devin/process-events.jsonl` после live run | есть matched/injected/invoked/not-applicable/reason |
| Unity UI save | изменить setting и перезапустить Editor/domain reload | правильный config layer изменён и persisted |
| Unity compile | Unity EditMode compile/tests | нет compile errors; editor code не попадает в runtime |
| live end-to-end | реальная дочерняя Devin CLI/Desktop session | модель фактически применяет нужный route/gate |
| context cost | сравнение injected context до/после | не более configured max routes; нет загрузки всех 95 skills |

## Обязательные end-to-end acceptance scenarios

1. Mirror scenario: «добавь networked player spawn» → Mirror route применён.
2. MemoryPack scenario: «добавь сериализацию save data» → MemoryPack route
   применён.
3. UI scenario: изменение `.uxml` → UI Toolkit guidance применён.
4. Process scenario: нетривиальная реализация → checkpoint/stage-log/review/
   workflow-log enforced.
5. Manual-only scenario: без `/commit` commit skill не активируется.
6. Override scenario: `quick answer` фиксируется как explicit override, а не
   скрытый bypass.

Для каждого сценария нужны три уровня доказательства: deterministic test,
event/state log и live Devin session. Без live session нельзя утверждать, что
нейросеть применяет skill.

## Не цели

- Не делать Unity Editor обязательным для Harness runtime.
- Не хранить source of truth только в binary ScriptableObject/asset.
- Не добавлять настройки без observable runtime effect.
- Не включать все skills одновременно в контекст.
- Не считать compile success доказательством model behavior.

## Текущий следующий шаг

Реализовать U0: JSON Schema и validator contract для shared/local/effective
config. До schema не писать Editor UI и не расширять activation metadata дальше
пилотных skills.
