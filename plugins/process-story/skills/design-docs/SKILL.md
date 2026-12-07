---
name: design-docs
description: >
  Использовать, когда фиче или этапу нужна документация тяжелее
  design-lite: полный GDD системы, технический дизайн-документ,
  UX-спецификация, тест-план, спринт-план, ретроспектива. Триггеры:
  запрос на полный дизайн-документ, TDD, тест-план, спринт-план,
  post-mortem.
activation:
  class: manual
  priority: 40
  task_types: [design, docs]
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
  guidance:
    - "Полные шаблоны GDD/TDD/test-plan — только по явному запросу: /process-story:design-docs."
---

# Design Docs — полные шаблоны

Когда `design-lite` недостаточно (большая система, фаза, релиз) — шаблоны
из `references/`. Это отправные точки: выкидывать неприменимые секции,
не раздувать документ ради шаблона.

## Когда что

| Файл | Когда |
|---|---|
| `game-design-document.md` | Полный GDD системы: pillars, fantasy, формулы, edge cases, tuning knobs, AC |
| `technical-design-document.md` | Архитектура/техдизайн: модули, данные, решения, риски |
| `game-concept.md` | Концепт игры: pillars, core loop, fantasy, аудитория |
| `systems-index.md` | Реестр систем: зависимости, статус, владельцы |
| `ux-spec.md` / `hud-design.md` | UX-спецификация экрана/флоу, раскладка HUD |
| `test-plan.md` / `test-evidence.md` | План тестирования и фиксация доказательств прогонов |
| `source-evidence.md` | Evidence-матрица фактов о внешней системе (реверс, библиотека, протокол) — см. `/process-verify:claim-check` |
| `sprint-plan.md` / `milestone-definition.md` | План итерации, критерии майлстоуна |
| `release-checklist-template.md` | Чеклист готовности к релизу |
| `post-mortem.md` / `incident-response.md` | Разбор после майлстоуна, реагирование на инцидент |
| `player-journey.md` | Путь игрока: первые минуты, удержание, моменты |
| `difficulty-curve.md` / `economy-model.md` | Кривая сложности, модель экономики |
| `doc-layout.md` | Раскладка комплекта документов под агентные сессии: индекс, фича-доки, конверты задач, checklist, architecture |

## Правила

- Документ пишется до реализации; статус в шапке (Draft → Approved →
  Implemented) обновляется по ходу, а не задним числом.
- Полный GDD — для систем с формулами/балансом/edge cases. Одноэкранная
  фича — `design-lite`, не натягивать полный шаблон.
- AC-секции GDD и сценарии test-plan — источник expected для тестов;
  формулируются до кода.
- Документ с фактологией о внешней системе (оригинал при реверсе,
  библиотека, протокол) требует `source-evidence.md` рядом; числовые
  контракты без evidence-записей не валидны. Матрица ведётся параллельно
  написанию, а не в конце — `/process-verify:claim-check` применяется
  при каждом новом факте.
- Одиночные файлы — в `design/`, `docs/` или `production/` по конвенции
  проекта; единичный документ в комплект не разворачивать.
- Многофайловый комплект документов лежит в `docs/` и раскладывается по
  `references/doc-layout.md`.
