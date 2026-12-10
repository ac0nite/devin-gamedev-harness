---
name: unity-mcp
description: >
  Unity MCP-сервер отключён по архитектурному решению — вся работа с живым Editor идёт через
  unity CLI. Использовать только при явном вопросе про MCP: почему выключен, когда включать,
  как поднять в исключительном случае.
activation:
  class: dormant
  priority: 0
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# unity-mcp — почему MCP не используется

Архитектурное решение (2026-12-03): работа с живым Editor идёт через
`unity` CLI, MCP-сервер `unity` везде `disabled: true` и не включается.

## Основание

- Покрытие полное: CLI покрывает 196/196 pipeline-команд, которые
  выставляет MCP-мост, — проверено сверкой живого Editor (pipeline 1.0.x,
  CLI 1.1.0). Единственные MCP-уникальные инструменты `job_start`/
  `job_status`/`job_cancel` покрыты контуром CLI (`--detach`, `unity
  job`, `unity job wait`). Resources/prompts у сервера нет.
- Deployment-преимущества нет: `unity mcp` — локальный stdio-сервер того
  же бинаря; любая среда, способная поднять MCP, способна выполнить
  `unity command`.
- Цена без выигрыша: в замерах FU8 (cli-shortlist-test) включённый MCP не
  улучшил correctness ни на одной задаче, но стоил больше output-токенов
  (T1: 1849 против 1027; T2: 1622 против 1223) плюс шаги discovery —
  листинг 199 имён инструментов.
- Схема сервера — 199 инструментов, ~165 КБ (~47K токенов). В Devin она
  не грузится в контекст (progressive disclosure через `mcp_list_tools`),
  но в клиентах без него попадёт в системный промпт целиком.

## Что делать вместо MCP

Всё — через `unity` CLI по скиллам `unity-cli` и
`unity-cli-live-workflow`: `unity command <команда>` для любой из 196
команд, `unity test`, `unity job` для долгих операций.

## Если MCP всё же понадобился

Единственный мыслимый случай — клиент, который умеет stdio MCP, но не
имеет shell-доступа на машине с Editor (экзотика: оба пути требуют
локальный бинарь `unity`). Тогда: снять `disabled` у сервера `unity` в
`.devin/mcp_config.local.json` проекта, перезапустить сессию, после
задачи вернуть `disabled: true`. Перед включением перепроверить покрытие
CLI — этот скилл устаревает вместе с релизами pipeline.
