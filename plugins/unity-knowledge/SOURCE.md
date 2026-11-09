# Source

Vendored from https://github.com/Nice-Wolf-Studio/unity-claude-skills
(upstream commit a149d3e995420432f52b0899092daa4b069f441f, MIT — see LICENSE.md).

Subset of the upstream `skills/` tree. Intentionally excluded:

- `unity-cinemachine` — covered by `lib-cinemachine`
- `unity-multiplayer` — covered by `netcode-patterns` + `lib-netcode`/`lib-mirror`
- `unity-ecs-dots`, `unity-xr`, `unity-procedural-gen`, `unity-level-design`,
  `unity-npc-behavior`, `unity-platforms`, `unity-packages-services` —
  niche/specialized; add from upstream if a project needs them

To add another upstream skill: copy `skills/<name>/` from the source repo and
generate `.meta` files for the new files.
