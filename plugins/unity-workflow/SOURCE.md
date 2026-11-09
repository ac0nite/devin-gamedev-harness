# Source

Adapted from https://github.com/devdavv/unity-ai-workflow
(upstream commit e5d43a9adb21ff19cfd201f6a40b49debb1916bd, MIT — see LICENSE.md).

Renames (upstream → here):

- `uw-unity-feature-scaffold` → `unity-feature-scaffold`
- `uw-unity-test-runner` → `unity-test-runner`
- `uw-ui-toolkit-binder` → `ui-toolkit-binder`
- `uw-unity-debugging` → `unity-debugging`
- `uw-unity-editor-tools` → `unity-editor-tooling`
- `uw-scriptable-object-arch` → `unity-so-architecture`
- `uw-state-machine` → `unity-fsm`
- `uw-game-feel-integrator` → `unity-game-feel`

Adaptations:

- `docs/ProjectConfig.yaml` reads are optional — skills fall back to asking
  the user or stated defaults.
- References to unimported upstream skills were retargeted:
  `uw-dependency-injection` → `lib-vcontainer` plugin,
  `uw-code-review` → `process-verify` review-gate.
- MCP tool names (`refresh_unity`, `run_tests`, `read_console`) were replaced
  with harness equivalents: Unity MCP server / `unity` CLI
  (`unity test`, `unity job`, eval `AssetDatabase.Refresh()`).

Not imported: `uw-unity-project-setup`, `uw-network-setup`, `uw-skill-creator`,
`uw-code-review`, `uw-dependency-injection`, `uw-cmd-*` commands — covered by
existing plugins or tied to the upstream workspace layout.
