# Source

Ported from https://github.com/JetBrains/rider-skills
(upstream commit f8cd02e341153811ebeb1006fe8f10a11993ac89, Apache-2.0).

Toolset snapshot: `references/toolset.json` — `tools/list` of a live
Rider MCP server (serverInfo: "JetBrains Rider MCP Server" 2026.3.0.1,
captured 2026-11-18, 97 tools). The endpoint port is per-machine —
take it from Rider's MCP settings, not from this snapshot.

Subset of the upstream `skills/` tree. Intentionally excluded:

- `ue-code-authoring`, `ue-live-debugging`, `ue-test-authoring` —
  Unreal Engine C++, not applicable to Unity C#
- `analyze_calls` — absent from the Rider 2026.3.0.1 toolset, mentions
  dropped from the `navigating-code` port

Port adaptations (kept as a stable diff for `/rider-check`):

- `description` in Russian, per repo convention
- direct `mcp__rider__<tool>` calls instead of the `execute_tool`
  router: `--flag` arguments become JSON properties of the same name
- frontmatter per repo convention (`triggers`, `allowed-tools` with
  `mcp__rider__*` entries); dormant-by-default deviation (2026-11-29):
  heavy skills (`rider-refactoring`, `rider-debugging`,
  `rider-finding-tests`, `unity-profiler`) carry `triggers: [user]` —
  explicit invocation only; `rider-navigating` and `rider-connect`
  stay `[user, model]`
- `AGENTS.md` is a minimal dormant stub, not a rules copy: the hard
  rules live in the skills that need them; the plugin is designed for
  near-zero cost while the MCP server is disabled — `rider_nav.py`
  talks to Rider over HTTP directly and needs no MCP registration
- `unity-profiler` is repo-own (not in upstream): covers
  `unity_profiler_overview` / `unity_profiler_frame` /
  `unity_profiler_analyze`
- `rider-connect` is repo-own (not in upstream): MCP port sync —
  probes `mcpServer.xml` custom port and the product-derived
  default (BASE 64342 + Rider offset 140 = 64482)

Upstream `metadata.json` (version + sha256) per ported skill is kept in
each `skills/<name>/metadata.json` for drift checks.
