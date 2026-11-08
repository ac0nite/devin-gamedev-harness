---
name: unity-mcp
description: >
  Use when working with the Unity MCP server: checking Editor connection
  status, calling MCP-exposed Editor commands, or deciding between MCP tools
  and the unity CLI. Trigger on MCP setup, connection issues, or requests
  to drive the live Editor through MCP.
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
  `unity command`/`eval`/`test`/`build` работают и без MCP-сессии.
- Долгие операции (тесты, сборки) — через `unity job` + `unity job wait`,
  не блокируя сессию.
- PlayMode-визуальные проверки: `UnityEngine.ScreenCapture.CaptureScreenshot`
  через eval — `capture screenshot` не захватывает ScreenSpaceOverlay uGUI.
