---
name: mirror-docs
description: >
  Поиск по официальной документации Mirror Networking — API и поведение
argument-hint: "<topic or question>"
triggers:
  - user
  - model
allowed-tools:
  - read
  - grep
  - glob
  - mcp__deepwiki__ask_wiki_question
activation:
  class: reference
  priority: 40
  task_types: []
  packages: [mirror]
  namespaces: [Mirror]
  symbols: []
  conflicts: []
  negative_triggers: []
  guidance:
    - "Факт о Mirror API/поведении — только из официальных docs/DeepWiki: /lib-mirror:mirror-docs."
---

<!-- docs version: Mirror v96.11.4 (latest release) -->

# Mirror Docs Lookup

Answer the user's Mirror Networking question from official sources. Do not guess API signatures — verify.

## Procedure

1. Fetch the documentation index: `https://mirror-networking.gitbook.io/docs/llms.txt`
   (skip if already fetched this session — reuse the cached list).
2. Pick the page matching the topic. Page groups:
   - `manual/general/*` — getting started, templates, deprecations, migration, prediction, lag comp, RTT, CCU
   - `manual/components/*` — built-in components
   - `manual/transports/*` — transports
   - `manual/interest-management/*` — interest management
   - `manual/guides/*` — attributes, authority, sync, serialization, comms, gameobjects
   - `manual/examples/*` — full example projects
   - `hosting/*`, `security/*` — deployment & anti-cheat
3. Fetch the page as Markdown: append `.md` to the GitBook URL.
   Example: `https://mirror-networking.gitbook.io/docs/manual/transports` → `https://mirror-networking.gitbook.io/docs/manual/transports.md`
   Extras: `llms-full.txt` = full corpus (heavy); `sitemap.md` = page list;
   `?ask=<question>&goal=<goal>` on a page URL = direct answer endpoint.
4. Follow links to subpages when the answer needs more depth.
5. If the docs don't cover it (weaver internals, source-level behavior), use the
   DeepWiki MCP (`ask_wiki_question`, `read_wiki_structure`) on repo `MirrorNetworking/Mirror`.

## Output

- Answer the question concisely, then cite the source URL(s).
- If the docs contradict what the user assumed, say so explicitly.
- Flag deprecated APIs mentioned in the user's code and point to the replacement
  (see `../mirror-migrate/references/deprecated-api.md`).
- Docs describe master and may include unreleased changes — check version
  annotations `(≥96.x)`/`unreleased` before presenting an API as available;
  the user's installed version comes from the SessionStart context or manifest.

## Контекст: `disabledTools` для DeepWiki

DeepWiki MCP в этом скилле нужен только для `ask_wiki_question` /
`read_wiki_structure`. Если пользователь хочет меньше схем инструментов в
контексте, он может скрыть остальные в своей `.devin/mcp_config.local.json`:

```json
"deepwiki": { "url": "…", "disabledTools": ["list_wiki_repos", "read_wiki_contents",
  "generate_wiki", "devin_automation_manage", "devin_billing_tag_manage",
  "devin_blueprint_test", "devin_campaign_manage", "devin_code_scan_manage",
  "devin_knowledge_manage", "devin_mcp_server_manage", "devin_oncall_manage",
  "devin_playbook_manage", "devin_reminder_manage", "devin_review_manage",
  "devin_schedule_manage", "devin_session_create", "devin_session_interact",
  "devin_session_events", "devin_session_search", "devin_session_insights",
  "devin_user_list", "devin_list_integrations", "devin_find_setting"] }
```

`disabledTools` — только точные bare-имена инструментов сервера, без
`*`-паттернов (документация Devin описывает поле как `string[]` имён).
Скрытые инструменты не грузятся в контекст и не вызываются. Проверить живой
список имён: `tools/list` сервера (см. `scripts/` harness или `devin mcp`).
