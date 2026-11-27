---
name: mirror-update
description: Полная регенерация содержимого plugins/lib-mirror/ по актуальной документации Mirror Networking (llms.txt + .md-страницы + DeepWiki). Репо-локальный инструмент мейнтейнера; Mirror релизится ежемесячно.
argument-hint: "[раздел для точечного обновления — опционально]"
---

# /mirror-update — регенерация lib-mirror из документации Mirror

Задача: обновить содержимое `plugins/lib-mirror/` по официальной документации
Mirror Networking. Выполняй ПОЛНУЮ регенерацию артефактов — не патчь прошлый
вывод (Mirror релизится ежемесячно, конфиг тихо устаревает при дельта-правках).

## ИСТОЧНИК (единственный авторитетный)

1. Индекс всех страниц: `https://mirror-networking.gitbook.io/docs/llms.txt`
2. Любая страница доступна как Markdown: добавь `.md` к URL,
   например `https://mirror-networking.gitbook.io/docs/manual/transports.md`
3. Для внутренностей API вне документации (weaver, NetworkServer internals) —
   DeepWiki MCP по репозиторию `MirrorNetworking/Mirror`.

## ПРОЦЕСС

1. Скачай llms.txt и сгруппируй страницы по разделам:
   General / Transports / Components / Interest Management /
   Guides / Examples / Hosting / Security.
   Если llms.txt или нужная страница недоступны — остановись
   с диагностикой, НЕ генерируй по памяти.
2. Игнорируй: Change Log (кроме In Progress-блока — только для пометки
   unreleased-изменений; источник версии — релизный тег, шаг 4),
   Community Guides (кроме mirror-docker-guide — идёт в mirror-deploy),
   Video Tutorials, Branding, Licensing.
3. Обрабатывай разделы ПО ОДНОМУ — не загружай всю документацию в контекст.
4. Актуальная версия = ПОСЛЕДНИЙ РЕЛИЗНЫЙ ТЕГ GitHub, не changelog:
   `git ls-remote --tags https://github.com/MirrorNetworking/Mirror` → max semver
   (ту же цифру сверяет `scripts/audit.py freshness` — расхождение = OUTDATED).
   Changelog доков опережает релизы: показывает мажор "In Progress"
   (напр. v97.0.0 при последнем теге v96.11.x) и может не иметь страницы
   текущего года — используй его только для пометки unreleased-изменений,
   НЕ как источник версии. Маркер в каждом текстовом файле (md/sh;
   hooks.json — строгий JSON, без комментариев):
   `docs version: Mirror v<tag> (latest release)`.
   Ту же версию пиши в `upstream-version:` карточки `skills/mirror/SKILL.md`.

## МАППИНГ РАЗДЕЛ → АРТЕФАКТ (все пути от `plugins/lib-mirror/`)

- Getting Started, Script Templates         → `skills/mirror-scaffold/`
- Attributes, Remote Actions, SyncVars,
  Data Types, Serialization, Authority,
  GameObjects/Spawning                       → `rules/mirror-conventions.md` (globs: `["**/*.cs"]`)
- Deprecations, Migration Guide              → `skills/mirror-migrate/references/deprecated-api.md`
  + `skills/mirror-migrate/` + `hooks/check-deprecated-mirror-api.sh`
  (депрекации — С ВЕРСИОННОЙ ПОМЕТКОЙ: версия, где API устарел, и жив ли он
  на последнем Asset Store build — см. КОНТРАКТ ВЫХОДА)
- Components (NetworkTransform, Room,
  Discovery, Authenticators…)                → `skills/mirror-components/`
- Interest Management (все виды из индекса
  + custom + legacy)                         → `skills/mirror-interest-mgmt/`
- Transports (все из индекса: KCP,
  Telepathy, WS, Steam, relays…)             → `skills/mirror-transports/`
- Lag Compensation, Prediction,
  Snapshot Interpolation, RTT, Batching      → `skills/mirror-netcode-perf/`
- Security, Cheat Protection                 → `rules/mirror-security.md` (globs: `["**/*.cs"]`)
- Hosting, Docker, Reverse Proxy             → `skills/mirror-deploy/`
- Examples                                   → ссылки-референсы в теле skills
- Навигация по докам                          → `skills/mirror-docs/`
- Карточка-хаб библиотеки                     → `skills/mirror/SKILL.md`
- Структура артефактов (сценарий →
  skill/rule, жёсткие запреты)               → `AGENTS.md`
- Прочие значимые страницы вне маппинга
  (Integrations, TCP/UDP, CCU, SyncDirection,
  Time Sync, IDs, Network Messages, Callbacks,
  FAQ, Execution Order, Tests, NetGraph,
  Sync-коллекции…)                           → навигация в теле `mirror-docs`

## КОНТРАКТ ВЫХОДА

- `skills/<name>/SKILL.md` — frontmatter: `name` (== имени каталога — проверяет
  валидатор), `description` ≤ 400 символов — что делает + когда вызывать +
  триггер-фразы (WARN `validate` при > 500), `argument-hint`, `triggers`,
  `allowed-tools`.
  Тело: пошаговая процедура + примеры кода из документации с полным URL-источником.
- `skills/mirror/SKILL.md` — карточка-хаб: короткое описание, минимальный
  сниппет, таблица скиллов пакета, строка `Upstream: …, upstream-version:`.
- `rules/*.md` — только конвенции и запреты, < 80 строк; frontmatter:
  `trigger: glob` + `globs` списком (`- "**/*.cs"` — не строкой: парсер
  правил ждёт sequence, строка молча не грузится).
  Таблица deprecated API — НЕ glob-правило: она живёт в
  `skills/mirror-migrate/references/deprecated-api.md` (читается по
  требованию; ~5 КБ на каждый `*.cs`-инжект слишком дорого). Запрет в
  rules остаётся одной строкой-ссылкой.
  Депрекации — с версионной пометкой `(≥96.x; живое поле ≤96.y)`: последний
  Asset Store build (v96.0.1) отстаёт от GitHub-релизов на месяцы — без
  пометки запрет будет ложно срабатывать на стор-установках.
- `AGENTS.md` — < 40 строк: таблица «сценарий → `/lib-mirror:<skill>`/rule»
  + только те жёсткие запреты, которых нет в `rules/*.md` и скиллах
  (rules грузятся glob-триггером сами, процедуры — по ссылке из таблицы;
  дублирование запрещено). Исключение — версионная политика (`Target
  version`, `≥96.x`): она интерпретирует пометки в остальных артефактах
  и может дублироваться в скиллах — в `AGENTS.md` держать всегда.
- `hooks.json` — PostToolUse matcher `"^(edit|write)$"` (regex по tool_name!):
  grep по deprecated API в `*.cs`, вывод `additionalContext` с заменами.
  Паттерн `check-deprecated-mirror-api.sh` держать синхронизированным с
  первой колонкой `references/deprecated-api.md`; prose-строки и современные
  перегрузки, которые нельзя отличить regex'ом, не добавлять.
  Паттерны — scoped: для общих имён вроде `clientAuthority` обязателен
  контекст (`\.clientAuthority([^A-Za-z0-9_]|$)`), иначе ложные срабатывания
  на легальных `AssignClientAuthority`/`SpawnWithClientAuthority`.
  SessionStart: детект Mirror (`Assets/Mirror`, `Packages/manifest.json`)
  + `additionalContext`; версию установки извлекай из зависимости
  `Packages/manifest.json` (OpenUPM/GitHub-канал — основной; у
  .unitypackage/Assets-импорта файла версии нет → пиши "unknown").
  Команды — по конвенции репо:
  `bash "$CLAUDE_PLUGIN_ROOT/hooks/x.sh" || bash "$PLUGIN_ROOT/hooks/x.sh" || bash ./hooks/x.sh || true`.
- Скрипты хуков — в `hooks/`, исполняемые, идемпотентные, не падают на
  отсутствующих входных данных; пути внутри потребляющего проекта — через
  `$DEVIN_PROJECT_DIR`.
- Внутренние ссылки: `rules/…` (plugin-relative), `/lib-mirror:<skill>`.

## ПОВТОРНЫЙ ЗАПУСК

- llms.txt и страницы скачивай заново при каждом запуске — никаких кешей.
- Deprecated-список пересобирай из Deprecations + Migration Guide заново;
  пересверяй версионные пометки по релизам (каждый релиз добавляет
  депрекации) и помечай `unreleased` элементы, видимые только в
  In Progress changelog.
- Сверь `docs version` существующих файлов с актуальным релизным тегом —
  расхождение = файл обновляется.
- Удали осиротевшие артефакты: skill/rule/hook, которого нет в маппинге,
  не должен выживать между регенерациями. Осиротевшие `.meta` — тоже.

## ОГРАНИЧЕНИЯ КАЧЕСТВА

- Rules минимальны: всё процедурное — в skills (rules всегда в контексте).
- Deprecated API — только в список запретов, никогда в примеры кода.
- Примеры — дословно из документации; не выдумывать сигнатуры.
- `allowed-tools` — только автоаппрув; реальные запреты — `permissions.deny`.
- Никаких blocking Stop-хуков без детерминированного условия выхода.

## META-ФАЙЛЫ

Каждый новый файл/папка под `plugins/lib-mirror/` требует `.meta` (UPM-пакет):
- каталог → `fileFormatVersion: 2` + `folderAsset: yes` + `DefaultImporter`
- `.md`/`.json` → `TextScriptImporter`; `.sh` → `DefaultImporter`
- `guid:` — `uuidgen | tr 'A-F' 'a-f' | tr -d '-'`, уникальный по репо
- `.devin-plugin/` скрыт — `.meta` не нужен. После удалений — подчисти сироты.

## ВАЛИДАЦИЯ ПОСЛЕ ГЕНЕРАЦИИ

- `python3 scripts/audit.py validate` и `python3 scripts/audit.py meta` —
  0 errors (CI: `node scripts/validate.mjs` — те же проверки + forbidden-паттерны в `*.cs`).
- `jq . plugins/lib-mirror/hooks.json` парсится; скрипты хуков прогони
  на тестовом stdin (PostToolUse-файл с `SyncListString` → жди
  `additionalContext`-предупреждение).
- `grep -rL "docs version" plugins/lib-mirror/AGENTS.md plugins/lib-mirror/rules plugins/lib-mirror/skills plugins/lib-mirror/hooks` — пусто.
- Прогон `/lib-mirror:mirror-docs` с тестовым вопросом про SyncVar
  (выполняет пользователь в CLI-сессии потребляющего проекта — пометь pending).
