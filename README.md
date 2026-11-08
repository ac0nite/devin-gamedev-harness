# devin-gamedev-harness

Devin CLI configuration harness for Unity gamedev projects.

One repository, three consumers:

- **UPM package** (`package.json`, root) — Unity Editor menu `Devin →`
  for per-project configuration.
- **Devin meta-plugin** (`.devin-plugin/plugin.json`) — baseline skills,
  rules and MCP wiring via `plugins/*` subfolders (`git-subdir`).
- **Catalog** (`catalog.json`) — source of truth for the Configure window:
  plugins, profiles, MCP servers and git permission toggles.

## Layout

```
├── package.json               # UPM package manifest (com.ac0nite.devin-harness)
├── .devin-plugin/plugin.json  # Devin meta-plugin
├── catalog.json               # plugins/profiles/MCP catalog for the Editor window
├── Editor/                    # Unity editor code (DevinHarness.*)
├── plugins/
│   ├── unity-baseline/        # rules + skills (C# style, unity-cli, …)
│   ├── unity-mcp/             # Unity MCP workflow docs (server via menu)
│   ├── ui-ux/                 # uGUI checklists
│   ├── game-patterns/         # problem → pattern map
│   ├── netcode-patterns/      # multiplayer architecture catalog
│   ├── process-story/         # story lifecycle, design-lite, workflow log
│   ├── process-verify/        # independent review, mutation checks, evidence
│   └── profile-unity-{full,lite}/  # preset manifests
└── scripts/validate.mjs       # structural validation (CI + local)
```

## Install in a Unity project

Add to `Packages/manifest.json`:

```json
"com.ac0nite.devin-harness": "https://github.com/ac0nite/devin-gamedev-harness.git"
```

Then use the `Devin` editor menu: **Инициализация** → **Конфигурирование**.

Requires: Devin CLI/Desktop, `unity` CLI, `com.unity.pipeline` in the project
(Unity 6+). See the plan for details.
