# devin-gamedev-harness

[English](README.md) | Русский

Конфигурационный harness Devin CLI для Unity gamedev-проектов.

Один репозиторий — три потребителя:

- **UPM-пакет** (`package.json`, корень) — меню `Devin →` в Unity Editor
  для покомпонентной настройки проекта.
- **Мета-плагин Devin** (`.devin-plugin/plugin.json`) — базовые скиллы,
  правила и MCP-подключения через подпапки `plugins/*` (`git-subdir`).
- **Каталог** (`catalog.json`) — источник истины для окна конфигурирования:
  плагины, профили, MCP-серверы, git-пермиссии.

## Структура

```
├── package.json               # манифест UPM-пакета (com.ac0nite.devin-harness)
├── .devin-plugin/plugin.json  # мета-плагин Devin
├── catalog.json               # плагины/профили/MCP/пермиссии для окна
├── .devin/
│   ├── mcp_config.json        # MCP-сервер harness-check (репо-локальный, в git)
│   └── skills/harness-check/  # slash-команда /harness-check
├── Editor/                    # код Unity Editor (DevinHarness.*)
├── plugins/
│   ├── unity-baseline/        # правила + скиллы (C#-стиль, unity-cli, …)
│   ├── unity-mcp/             # доки Unity MCP (сервер подключается через меню)
│   ├── ui-ux/                 # чеклисты uGUI
│   ├── game-patterns/         # карта «проблема → паттерн»
│   ├── netcode-patterns/      # каталог подходов к мультиплееру
│   ├── process-story/         # жизненный цикл задачи, design-lite, workflow-log
│   ├── process-verify/        # независимое ревью, мутации, evidence
│   ├── lib-*/                 # справочники библиотек (UniTask, VContainer, …)
│   └── profile-unity-{full,lite}/  # пресет-манифесты
└── scripts/
    ├── validate.mjs           # структурная валидация (CI, Node 20)
    ├── audit.py               # те же проверки в CLI (локально, без Node)
    └── harness_check_mcp.py   # MCP stdio-обёртка над audit.py
```

## Установка в Unity-проект

Добавить в `Packages/manifest.json`:

```json
"com.ac0nite.devin-harness": "https://github.com/ac0nite/devin-gamedev-harness.git"
```

Дальше — меню `Devin` в редакторе: **Инициализация** → **Конфигурирование**.

Требуется: Devin CLI/Desktop, `unity` CLI, `com.unity.pipeline` в проекте
(Unity 6+).

## Окно конфигурирования

`Devin → Конфигурирование` читает `catalog.json` и пишет
`<проект>/.devin/config.json`:

- **Плагины** — чекбокс на запись каталога; применяются как
  `requiredPlugins` (`git-subdir` на `repoUrl`).
- **Профили** — пресеты наборов плагинов (напр. `default` =
  unity-baseline + unity-mcp).
- **MCP-серверы** — записи попадают в `.devin/mcp_config.local.json`
  (в .gitignore; секреты остаются локальными).
- **Git-пермиссии** — см. ниже.

Всё, что пишет окно, помечено managed; правила, добавленные вручную,
сохраняются при следующем Apply.

## Git-пермиссии

Модель Devin — три состояния: `allow` выполняет молча, команда вне списков
спрашивает, `deny` блокирует. Окно пишет все три списка.

`permissionsBaseline` применяется всегда: read-only команды
(`git status`, `diff`, `log`, `show`, `blame`, `ls-files`, `rev-parse`,
`describe`) разрешены; необратимые операции (`push --force`,
`reset --hard`, `clean`, `reflog expire`, `filter-branch`, `git config`)
запрещены.

Три тогла управляют изменяющими операциями. Правила `denyWhenOff` тогла
уходят в `deny`, когда он выключен — «off» это блок, а не вопрос:

| Тогл | ON разрешает | OFF запрещает |
|---|---|---|
| git-repo | `init`, `clone`, `remote add` | то же |
| git-commit | `add`, `commit`, `stash`, `restore --staged` | `add`, `commit`, `stash` |
| git-push | `push`, `pull`, `fetch` | то же |

### Известный предел

Правила матчатся по префиксу команды. Они не видят внутрь составных
команд (`git remote -v && git push --force`), subshell и пайпов. Хук
`exec-guard` из `process-verify` закрывает этот зазор для очевидных
длинных форм деструктивных операций; короткие флаги вроде `push -f`
покрыты baseline deny-записями, а не полноценным парсингом shell.
Это намеренно — трактовать как перила, а не песочницу.

## Процессные плагины

Два опциональных плагина добавляют workflow-слой поверх справочных скиллов.

**process-story** — `story-loop` (готовность → реализация → проверка →
done), `design-lite` (GDD-lite, ADR, шаблоны acceptance-критериев).
Всегда-активные правила: планы и дизайн-документы — источник истины;
проверенные рабочие процессы — в `.devin/workflow-log.md`; невыполненные
проверки отчитываются как `pending`, никогда «done».

**process-verify** — `review-gate` (независимый read-only reviewer-агент,
фолбэк `subagent_explore`), `mutation-check` (одно поведенческое изменение
за раз в отдельном worktree), `evidence-check` (визуальные изменения
требуют реального скриншота, а не зелёных тестов). Advisory-хуки:
`read-guard` предупреждает о больших markdown-чтениях, `commit-guard` — о
staged `.env`/TODO/битом JSON, `exec-guard` — о деструктивном git в
составных командах.

Enforcing-вариант — подключить те же скрипты в `.devin/hooks.v1.json`
потребляющего проекта в режиме block: хуки плагина спроектированы
advisory (fail-open).

## harness-check (аудит репозитория)

Инструментарий проверки самого harness'а. Живёт только в этом
репозитории — потребляющие проекты его не получают.

- MCP: `.devin/mcp_config.json` регистрирует `harness-check`
  (`validate`, `meta_audit`, `freshness`, `collect_claims`) в любой
  Devin-сессии, открытой здесь.
- CLI: `python3 scripts/audit.py [validate|meta|freshness|claims]` —
  те же проверки без сессии. `freshness` сравнивает `lib-*` плагины с
  апстрим-тегами GitHub (нужна сеть; честный SKIP для репозиториев без
  semver-тегов). `claims` извлекает императивные правила из всех `.md`
  для прохода на противоречия — инструмент собирает, агент судит.
- Slash-команда: `/harness-check [validate|meta|freshness|claims|all]`
  — сначала MCP, фолбэк на CLI.

## Валидация

- `python3 scripts/audit.py validate` — манифесты, catalog↔файловая
  система, frontmatter скиллов/агентов, hooks.json (события, regex,
  пути скриптов), покрытие `.meta`, дубли GUID, orphan-ссылки.
  Работает везде, где есть Python 3.
- `node scripts/validate.mjs` — тот же структурный слой для CI
  (`.github/workflows/validate.yml`, Node 20).

Перед коммитом оба должны отчитаться `0 errors, 0 warnings`.
