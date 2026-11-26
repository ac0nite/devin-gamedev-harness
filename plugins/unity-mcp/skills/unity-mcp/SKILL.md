---
name: unity-mcp
description: >
  Использовать при работе с Unity MCP-сервером: проверка статуса подключения Editor, вызов MCP-
  команд редактора, выбор между MCP-инструментами и unity CLI. Триггер: настройка MCP, проблемы
  подключения, просьбы управлять живым Editor через MCP.
---

# unity-mcp — workflow Unity MCP

Сервер `unity` (stdio, `unity mcp`) выставляет команды подключённого
Unity Editor как MCP-инструменты. Сервер регистрируется меню harness'а в
`.devin/mcp_config.local.json` с `UNITY_PROJECT_PATH` — вручную конфиг
править не нужно.

## Правила работы

- Сначала `unity status --until-ready --project-path <проект>` — сервер
  без запущенного Editor отвечает «not connected», это нормально.
- MCP-инструменты Editor'а дополняют, а не заменяют `unity` CLI:
  `unity command script eval`/`test run`/`build run` работают и без
  MCP-сессии.
- Долгие операции (тесты, сборки) — через `unity job` + `unity job wait`,
  не блокируя сессию.
- PlayMode-визуальные проверки: `unity command capture game_view
  --source screen` — в Play Mode захватывает и ScreenSpaceOverlay uGUI;
  Editor в фоне без Run In Background отдаёт последний кадр, поэтому
  проверять, что frame count растёт.
