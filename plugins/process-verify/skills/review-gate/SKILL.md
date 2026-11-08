---
name: review-gate
description: >
  Use when closing a stage/story that needs independent review — after
  implementation is green but before marking it done. Spawns a read-only
  reviewer subagent, defines the report format and gate semantics
  (passed/failed/pending). Trigger on "ревью", "этап готов", "независимая
  проверка".
---

# Review Gate

Независимое ревью перед закрытием этапа. Self-review не засчитывается:
ревьюер — отдельный subagent или отдельная сессия.

## Когда

- Этап/история нетривиального объёма — по правилам проекта или решению
  пользователя. Мелкие правки гейт не требуют.
- После зелёных проверок, до статуса done. Ревью «на будущее» после
  закрытия — анти-паттерн.

## Запуск

Read-only субагент: профиль `process-verify:reviewer`, иначе —
`subagent_explore` (встроенный read-only). Foreground — если нужны
approval'ы на чтение; background — если инструменты предодобрены.

Brief для субагента (заполнить скобки):

> Независимое ревью этапа «<имя>». Спецификация: <план/design-доки,
> AC-таблица>. Объём: <git range или список файлов>. Прочитай сначала
> спецификацию, затем код и тесты. Отчёт: находки с severity
> (Blocker/Major/Low/Info), AC-ID, file:line, воспроизведение.
> Вердикт: gate passed/failed/pending.

## Обработка отчёта

- **Blocker/Major** → исправить, перезапустить проверки, повторное ревью
  по тому же протоколу (не «на словах закрыто»).
- **Low/Info** → исправить или зафиксировать «принято без действий»
  с обоснованием.
- Изменение ожидаемого поведения/допусков — только после согласования
  с пользователем. Рефакторинг test setup без смены смысла — допустим.
- Reviewer недоступен или отчёт без вердикта → gate = pending,
  не подменять self-review.

## Фиксация

Итог — в `.devin/workflow-log.md`: вердикт, исправленные находки по ID,
итоговые счётчики проверок со ссылками на логи в `Logs/`.
