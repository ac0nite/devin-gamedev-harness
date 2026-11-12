# Source: lib-mirror

Содержимое портировано из проекта MirrorSkills — агентской конфигурации,
сгенерированной по официальной документации Mirror Networking и перенесённой
в формат плагина harness (skills/, rules/, hooks/, AGENTS.md).

Поддержка актуальности — репо-локальные скиллы (не шипятся потребителям,
как и `/harness-check`):

- `/mirror-update` — полная регенерация содержимого плагина из документации
  Mirror (llms.txt + `.md`-страницы + DeepWiki). Mirror релизится ежемесячно.
- `/mirror-check` — аудит скилла mirror-update и сгенерированного контента
  против первоисточников.

Источники: https://mirror-networking.gitbook.io/docs (индекс `llms.txt`,
`.md`-суффикс к URL страницы); internals — DeepWiki на MirrorNetworking/Mirror.

Версионный таргет: последний релизный тег GitHub MirrorNetworking/Mirror
(stable). Gitbook-доки описывают master и могут содержать unreleased-
изменения — депрекации и новые API помечаются версией (≥96.x).
