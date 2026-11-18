---
name: rider-check
description: Дрейф-аудит plugins/ide-rider против апстрима JetBrains/rider-skills и живого toolset локального Rider MCP. Репо-локальный инструмент мейнтейнера.
argument-hint: "[url MCP-endpoint Rider — опционально]"
---

# /rider-check — проверка дрейфа ide-rider

Источников дрейфа два — проверяются оба. Выход — отчёт, который
служит входом для `/rider-update`.

## Источник 1. Апстрим JetBrains/rider-skills

В `plugins/ide-rider/SOURCE.md` зафиксированы URL репо, SHA коммита
портирования и дата.

1. `git ls-remote https://github.com/JetBrains/rider-skills HEAD` →
   сравни с SHA из SOURCE.md.
   - SHA совпал → апстрим-дрейфа нет: в отчёт «upstream: без изменений
     (SHA)», метаданные скиллов не качай.
   - SHA отличается → п. 2–4.
2. Дерево на новом SHA:
   `https://api.github.com/repos/JetBrains/rider-skills/git/trees/<sha>?recursive=1`
   — список `skills/*` и файлов внутри каждого.
3. Для каждого порта из маппинга скачай
   `https://raw.githubusercontent.com/JetBrains/rider-skills/<sha>/skills/<upstream>/metadata.json`
   → сравни `version`/`hash` с нашим `skills/<порт>/metadata.json`.
   Совпали — скилл не дрейфовал (файлы не качай). Отличаются — скилл
   требует репорта, файлы качать уже в `/rider-update`.
4. Новые каталоги в upstream `skills/` вне маппинга — кандидаты
   на порт; удалённые — наши порты осиротели. Оба случая — в отчёт.
   `ue-*` игнорируем по зафиксированному в SOURCE.md решению.

Маппинг порт → upstream:

| plugins/ide-rider/skills/ | upstream skills/ |
|---|---|
| rider-refactoring | refactoring-code |
| rider-navigating | navigating-code |
| rider-debugging | debugging-code |
| rider-finding-tests | finding-tests |

`unity-profiler` — repo-own, в апстриме его нет, дрейф-проверке
не подлежит.

## Источник 2. Локальный Rider

Эталон — `plugins/ide-rider/references/toolset.json`:
`serverInfo` + `capturedAt` + полный список `tools` живого сервера
(порт в снапшот не входит — он машинно-локальный).

1. Версия установленного Rider — `CFBundleShortVersionString`
   из `Contents/Info.plist`; типовые пути: `/Applications/Rider.app`,
   `~/Applications/Rider.app`,
   `~/Library/Application Support/JetBrains/Toolbox/apps/Rider/*`.
   Версия ≠ `serverInfo.version` снапшота → WARN: снапшот снят
   с другой версии IDE.
2. Endpoint MCP (по приоритету): аргумент скилла →
   `mcpServers.rider.url` из `.devin/mcp_config.local.json` /
   `.devin/mcp_config.json` текущего проекта → `RIDER_MCP_URL` →
   дефолт `http://127.0.0.1:64482/stream`. Endpoint недоступен
   (Rider не запущен / MCP выключен) → toolset-проверка = SKIP,
   фиксируй в отчёте — не оценивай «на глаз».
3. Живой `tools/list`: POST `initialize`
   (`protocolVersion: "2025-03-26"`) → заголовок `mcp-session-id` →
   `notifications/initialized` → `tools/list`. Diff множества имён
   против снапшота: `+new` / `−removed`; похожие пары
   (new+removed с общим префиксом) помечай как возможный rename.
4. `serverInfo.version` живого `initialize` vs снапшот —
   зафиксируй оба значения.

## Формат отчёта

- **upstream**: SHA был → стал; по каждому порту — metadata
  совпала / дрейф (version, hash); новые и удалённые upstream-скиллы.
- **toolset**: версия IDE из plist и из живого initialize;
  +N новых / −N ушедших инструментов поимённо; `capturedAt` снапшота.
- **Вердикт**: SYNC (ничего не дрейфует) / NEEDS-UPDATE + список
  затронутых портов и инструментов — это вход `/rider-update`.
- Блоки, не выполненные по факту (нет сети, Rider не запущен), —
  статус SKIP, а не PASS.
