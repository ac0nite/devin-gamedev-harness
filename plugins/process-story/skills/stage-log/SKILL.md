---
name: stage-log
description: >
  Use to keep a stage journal — a per-stage rollup of what was
  implemented, which checks/reviews/mutations passed, pending
  obligations, and paths to logs and worktrees. Complements the
  per-action workflow-log: the journal answers "what is the state of
  the project" without re-reading every entry. Trigger on questions
  about stage status, before starting a new stage, and when picking
  up pending tasks.
---

# Журнал этапов

`.devin/workflow-log.md` (story-loop) — это лента записей: дата, команда,
итог. Он отвечает «что произошло». Журнал этапов — сводка поверх него:
«где проект сейчас». Без сводки состояние этапа приходится собирать
по всей ленте заново.

## Где вести

Один файл на проект — `.devin/stage-log.md` (рядом с workflow-log) или
раздел в проектном AGENTS/план-документе, если так принято. Правило
.gitignore то же, что у workflow-log.

## Что фиксировать на каждый этап

- **Этап и объём** — что реализовано, по какому критерию приёмки.
- **Итоги проверок** — счётчики тестов (EditMode/PlayMode), ссылки на
  логи в `Logs/`; не «тесты прошли», а фактические числа.
- **Гейты** — независимое ревью (passed/failed/pending), мутационные
  прогоны: сколько мутаций обнаружено/выжило.
- **Pending / обязательства** — что заявлено, но не проверено; какие
  гейты висят pending и почему.
- **Артефакты** — пути к mutation-worktree, сохранённым логам,
  временным копиям. Пометить, что нельзя удалять без согласования.

Шаблон записи — `references/stage-template.md`.

## Правила ведения

- Запись — при закрытии этапа и при значимом изменении после него
  (изменение политики, рефакторинг с новыми проверками).
- Честность pending: гейт, который не проводился, пишется pending —
  а не «пройден» и не замалчивается. Незаявленный pending — хуже
  красного гейта.
- Последние записи отражают актуальное состояние; устаревшие архивные
  этапы схлопывать в сводку со ссылкой на детали.
- Перед стартом нового этапа журнал читается первым: он несёт
  pending-обязательства, которые иначе потеряются.
