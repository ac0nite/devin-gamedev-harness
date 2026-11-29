# План: внедрение `feature/doc-layout` в `main`

Дата составления: 2026-11-29.
Исходная ветка: `feature/doc-layout` / `origin/feature/doc-layout` = `df81e4f`.
Текущий `main` на момент анализа: `a0dd6d6`.
Merge-base: `8e1bff5`.

## Контекст

`feature/doc-layout` содержит два независимых блока:

1. `6c3480c`…`3da63f5` — конвенция раскладки проектных документов под
   агентные сессии (`doc-layout`) и ссылки на неё из `process-story` и
   `harness-guide`.
2. `df81e4f` — документация паттерна DI/factory для спавна объектов Mirror,
   cross-links из `lib-mirror` и `netcode-patterns`, маркеры Mirror
   `96.11.4 → 96.11.6`.

Блоки внедряются раздельно. Это позволяет закрыть низкорисковый doc-layout
без ожидания evidence-проверки точных lifecycle-утверждений Mirror.

Локальные untracked-файлы репозитория (`.devin/plans/prompt-update-menu-rework.md`,
`.devin/workflow-log.md`, `Logs.meta` и другие не относящиеся к задаче)
не включаются в коммиты и не удаляются.

## Workflow

Задачи выполняются по порядку. Merge в `main` — только по явному решению
пользователя после T06. Push — только по отдельной инструкции пользователя.

Цикл задачи:

1. Проверить «Зависит от» и предусловия. Если не выполнены — статус
   `BLOCKED`, причина фиксируется здесь, работа останавливается.
2. Внести правки маленькими проверяемыми шагами.
3. Done-гейт задачи:
   - `git diff --check` — чисто;
   - `python3 scripts/audit.py validate` — 0 errors, 0 warnings;
   - специфичные проверки задачи выполнены или отмечены `PENDING` с причиной;
   - статус в этой таблице обновлён.
4. Сообщения коммитов — на русском, без трейлеров и подписей инструментов.
5. В интеграционных ветках промежуточные коммиты могут не повышать версию
   `package.json`; версия повышается один раз перед внедрением каждого
   блока. Это осознанное исключение из правила «бамп с каждым коммитом»
   фиксируется здесь. Если `main` уйдёт вперёд, целевая версия пересчитывается
   от актуальной версии `main`.
6. Независимое ревью выполняется до merge. Найденные Blocker/Major
   исправляются до следующего шага.

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | Подготовить интеграционную ветку doc-layout | — | DONE |
| T02 | Перенести и семантически слить doc-layout | T01 | DONE |
| T03 | Проверить, отревьюить и закоммитить doc-layout | T02 | DONE |
| T04 | Проверить Mirror-утверждения против upstream | T03 | PENDING |
| T05 | Перенести и семантически слить Mirror DI | T04 | PENDING |
| T06 | Проверить, отревьюить и закоммитить Mirror DI | T05 | PENDING |
| T07 | Решение пользователя о merge в `main` | T06 | PENDING |

## Задачи

### T01. Подготовить интеграционную ветку doc-layout

Цель: начать перенос от актуального `main`, не переписывая опубликованную
`feature/doc-layout`.

Сделать:

1. Убедиться, что tracked-дерево чистое:
   `git status --short` не содержит tracked-изменений.
2. Перейти на актуальный `main` и создать ветку:
   `git switch main && git switch -c integrate/doc-layout`.
3. Сохранить этот файл в `.devin/plans/doc-layout/PLAN.md`; при появлении
   результатов проверок завести рядом `RESULTS.md`.

Не делать: rebase или force-push `feature/doc-layout`; push любых веток.

AC: HEAD — `integrate/doc-layout` от актуального `main`; untracked-файлы
пользователя не потеряны и не staged.

### T02. Перенести и семантически слить doc-layout

Цель: перенести только первые три коммита темы doc-layout, без Mirror DI и
без старых bump’ов версии.

Переносимый диапазон: `8e1bff5..3da63f5`, только пути
`plugins/process-story` и `plugins/harness-guide`.

Рекомендуемый способ:

```bash
git diff 8e1bff5975dd43026e284fe471175e40a45c7087 3da63f5 -- \
  plugins/process-story plugins/harness-guide > /tmp/doc-layout.patch
git apply --3way /tmp/doc-layout.patch
```

`package.json` в патч не включать. Ветка `main` уже содержит более новую
версию (`0.1.52` на момент анализа), старая `0.1.41` не должна вернуться.

Обязательные правила семантического слияния:

- `plugins/process-story/AGENTS.md`: сохранить compact/evidence-версию
  из актуального `main`; добавить только короткую строку-ссылку на
  `skills/design-docs/references/doc-layout.md`, без возврата удалённых
  в `main` разделов и без раздувания always-on контекста.
- `plugins/process-story/skills/design-docs/SKILL.md`: сохранить строку
  и правила про `source-evidence.md` из `main`; добавить `doc-layout.md`
  в таблицу шаблонов и краткое правило о раскладке комплекта.
- `plugins/process-story/skills/design-lite/SKILL.md`: оставить смысл
  «перерос одну страницу — раскладывать по doc-layout», без превращения
  lite-документов в обязательный полный комплект.
- `plugins/process-story/skills/story-loop/SKILL.md`:
  - конверт `tasks/<итерация>/T-N.md` — возможный вход истории, а не
    обязательный формат;
  - чтение `checklist.md` на done-гейте обязательно только если история
    относится к комплекту документов, где такой файл есть; отсутствие
    комплекта/`checklist.md` не блокирует done.
- `plugins/process-story/skills/design-docs/references/doc-layout.md`:
  - импортировать с `.meta` из ветки;
  - уточнить владение конвертами: конверт обновляется/регенерируется вместе
    с правкой первичного ТЗ, а не вручную в обход него;
  - устранить неоднозначность адресации комплекта: либо явно зафиксировать
    «один комплект на корень `docs/`», либо описать корень
    `docs/<комплект>/` для нескольких комплектов. Выбранное решение должно
    быть одной строкой в документе и согласовано со всеми ссылками.
- `plugins/harness-guide/skills/general-guideline/SKILL.md` и
  `liveops-guidelines/SKILL.md`: сохранить все изменения актуального
  `main` (dormant Rider, экономия токенов, обновление harness); упоминание
  `doc-layout` добавлять только как рекомендацию для проектов, где подключён
  `process-story`, чтобы сгенерированный гайд не ссылался на отсутствующий
  плагин.

После применения патча просмотреть весь итоговый diff вручную: автослияние
не считается доказательством смысловой совместимости.

AC:

- В diff нет файлов `plugins/lib-mirror/**` и
  `plugins/netcode-patterns/**`.
- В diff нет старых значений версии `package.json`.
- Есть `plugins/process-story/skills/design-docs/references/doc-layout.md`
  и валидный `.meta` с уникальным GUID.
- Формулировки не делают `tasks/<итерация>/T-N.md` и `checklist.md`
  обязательными для проектов без комплекта документов.

### T03. Проверить, отревьюить и закоммитить doc-layout

Проверки:

1. `git diff --check`.
2. `python3 scripts/audit.py validate` — ожидание `0 errors, 0 warnings`.
3. Проверить ссылки на `doc-layout.md`: каждый путь существует относительно
   своего источника; cross-plugin пути в `harness-guide` указывают на
   `process-story/skills/design-docs/references/doc-layout.md`.
4. Проверить, что изменения из `main` не потеряны:
   - evidence-дисциплина и `source-evidence.md` в `design-docs`;
   - compact-формат `process-story/AGENTS.md`;
   - dormant Rider / экономия токенов / обновление harness в `general-guideline`.
5. Независимое ревью diff: минимум semantic review на потерю правил,
   противоречия и обязательность артефактов там, где их нет. Найденные
   Blocker/Major исправить до коммита или зафиксировать `PENDING` с причиной.

Фиксация:

- Один содержательный коммит блока doc-layout.
- Перед коммитом повысить `package.json` на один patch от актуального
  `main` (на момент анализа ориентир `0.1.53`; если `main` изменился —
  пересчитать).
- Пример темы: «Добавление конвенции раскладки проектных документов для
  агентных сессий».

AC: проверки зелёные; коммит содержит только doc-layout, план/результаты
и версию; Mirror-файлов в коммите нет.

### T04. Проверить Mirror-утверждения против upstream

Цель: не вносить точные lifecycle-утверждения Mirror как факты без evidence.

Предусловие: использовать upstream Mirror на теге `v96.11.6` или новее, если
к моменту выполнения вышел более новый release. На 2026-11-29 самый новый
semver-тег, найденный в upstream, — `v96.11.6`; перед работой проверить
актуальность повторно и отличать тег от GitHub release.

Сделать evidence-таблицу в `.devin/plans/doc-layout/RESULTS.md` или отдельном
`MIRROR-EVIDENCE.md` рядом с планом. Для каждого утверждения указать:
claim → источник (файл/строки upstream или официальная документация) →
verdict (`VERIFIED` / `UNVERIFIED` / `FALSE`) → действие в тексте.

Минимальный список утверждений к проверке:

1. `NetworkClient.Shutdown()` очищает custom/spawn handlers.
2. `RegisterClientMessages()` является `private` non-virtual и не может быть
   extension point.
3. `RegisterSpawnHandler` требует non-null `UnSpawnDelegate`; null приводит
   к `LogError`.
4. `SpawnMessage` содержит `scale`; стандартный prefab-path его игнорирует.
5. Серверного spawn handler нет; `NetworkServer.Spawn(go)` и ready-instance
   `AddPlayerForConnection(conn, player)` принимают готовый объект.
6. Порядок загрузки сцены и `NetworkServer.SpawnObjects()` действительно
   требует пользовательский проход до `base.Awake()`/до `SpawnObjects`.
7. `OnClientSceneChanged` до `base` действительно выполняется до отправки
   `NetworkClient.Ready()`; scene NBs не проходят через custom spawn handlers.
8. Поведение при overlapping `assetId` в `spawnPrefabs`/`playerPrefab` и
   custom handlers соответствует описанию.
9. `identity.ResetState()` вызывается после unspawn handler в актуальной
   версии Mirror.

Правило: `UNVERIFIED` не переносится как факт. Такой пункт либо удаляется,
либо переформулируется как рекомендация/проверка без утверждения внутреннего
поведения Mirror.

AC: таблица evidence заполнена; каждое переносимое утверждение имеет
`VERIFIED` со ссылкой на источник.

### T05. Перенести и семантически слить Mirror DI

Цель: перенести только `df81e4f` по Mirror/netcode, без версии и без
непроверенных утверждений.

Предусловие: T04 закрыт. Если doc-layout уже влит в `main`, ветка
создаётся от обновлённого `main`; если нет — от актуального `main`,
порядок независимых блоков фиксируется пользователем.

Сделать:

```bash
git switch main
git switch -c integrate/mirror-spawn-di
git diff df81e4f^ df81e4f -- \
  plugins/lib-mirror plugins/netcode-patterns > /tmp/mirror-spawn-di.patch
git apply --3way /tmp/mirror-spawn-di.patch
```

Обязательные правила слияния:

- `plugins/lib-mirror/AGENTS.md`: сохранить compact-версию из актуального
  `main` и актуальный путь
  `skills/mirror-migrate/references/deprecated-api.md`; добавить одну строку
  в task-map про DI/spawn factory, не возвращая старые длинные hard rules.
- `plugins/lib-mirror/rules/mirror-conventions.md`: оставить только
  проверенные в T04 правила; детали не дублировать сверх необходимого —
  полное описание живёт в `mirror-scaffold`.
- `plugins/lib-mirror/skills/mirror-scaffold/SKILL.md`: импортировать §7
  только после evidence-правок; пример кода должен оставаться иллюстрацией
  паттерна, а не утверждением конкретной пользовательской DI-реализации.
- `plugins/lib-mirror/skills/mirror/SKILL.md`: обновить task-map и версию
  только после проверки актуального upstream release/tag.
- `plugins/netcode-patterns/.../ownership-spawning.md`: оставить cross-link,
  если он не дублирует архитектурные правила и не создаёт циклическую зависимость.

AC:

- В diff нет `plugins/process-story/**` и `plugins/harness-guide/**`.
- В diff нет старых значений `package.json`.
- Все lifecycle-утверждения в перенесённом тексте покрыты evidence из T04.
- Нет возврата старого пути `rules/mirror-deprecated-api.md`.

### T06. Проверить, отревьюить и закоммитить Mirror DI

Проверки:

1. `git diff --check`.
2. `python3 scripts/audit.py validate` — `0 errors, 0 warnings`.
3. По возможности `python3 scripts/audit.py freshness` и/или `/mirror-check`;
   сетевые сбои фиксировать как `PENDING`, не выдавать за успех.
4. Проверить согласованность маркеров версии во всех изменённых Mirror-файлах.
5. Независимое ревью diff с акцентом на фактологию Mirror, отсутствие
   непроверенных внутренних деталей и дублирование rules/skill.

Фиксация:

- Один содержательный коммит блока Mirror DI.
- Перед коммитом повысить `package.json` на один patch от актуального
  `main` (ориентир после doc-layout — `0.1.54`; если порядок или `main`
  изменились — пересчитать).
- Пример темы: «Документирование DI-фабрики для спавна объектов Mirror».

AC: проверки зелёные; evidence-таблица приложена/зафиксирована; коммит не
содержит doc-layout-файлов.

### T07. Решение пользователя о merge в `main`

Перед merge:

1. Синхронизировать `main` с `origin/main`.
2. Показать пользователю итоговые diff/stat каждой интеграционной ветки,
   статусы проверок и незакрытые `PENDING`.
3. Merge выполнять только после явного подтверждения пользователя.
4. Если `main` ушёл вперёд, интеграционная ветка сначала обновляется на
   новый `main`; конфликты разрешаются заново по правилам T02/T05.
5. Push — только по отдельной инструкции пользователя.

Rollback:

- До push: отказ от внедрения = удаление/забыть локальную интеграционную
  ветку; `feature/doc-layout` и untracked-файлы пользователя не трогаются.
- После push: только `git revert` соответствующего merge/commit; историю не
  переписывать.

## Итоговые критерии внедрения

- `doc-layout` доступен как reference в `process-story`, не раздувает
  always-on контекст и не делает конверты/чеклисты обязательными там, где
  комплект документов не используется.
- Изменения `main` после `8e1bff5` не потеряны: evidence-дисциплина,
  compact AGENTS, dormant Rider, экономия токенов, обновление harness.
- Mirror DI либо подтверждён источниками, либо не внесён.
- `python3 scripts/audit.py validate` — `0 errors, 0 warnings` на финальном
  состоянии каждой ветки.
- Версия `package.json` монотонно растёт; старые bump’ы `0.1.38`…`0.1.41`
  из feature-ветки не возвращаются.
- В коммитах нет untracked-файлов пользователя и нет трейлеров инструментов.
