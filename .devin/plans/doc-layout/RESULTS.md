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
