---
name: design-lite
description: >
  Use when a feature, system, or decision needs lightweight documentation —
  GDD-lite one-pager, ADR, or AC-scenario table. Trigger on requests to
  document a design, record a decision, or define acceptance criteria.
---

# Design Lite

Три шаблона вместо полного процесса. Документы — в `design/` или `docs/`
проекта (по его конвенции); план остаётся первичным источником истины.

## Когда что

| Шаблон | Когда | Файл |
|---|---|---|
| GDD-lite | Новая фича/система, нужен общий контекст | `references/gdd-lite.md` |
| ADR | Неочевидное техническое решение с альтернативами | `references/adr.md` |
| AC-таблица | Критерии приёмки к истории/этапу | `references/ac-table.md` |

## Правила

- Одна страница — предел для GDD-lite. Детали — в код и тесты, не в документ.
- AC-сценарий пишется до реализации: ожидание и допуски фиксируются заранее,
  а не подгоняются под результат.
- Каждый AC-ID из таблицы покрывается тестом или помечается pending с причиной.
- Решение, зафиксированное в ADR, не отменять молча — новый ADR со ссылкой
  на старый.
