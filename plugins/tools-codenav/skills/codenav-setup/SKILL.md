---
name: codenav-setup
description: >
  Установка и проверка бэкендов индекса кода для codenav_cli.py:
  gortex, code-cortex-mcp, graphify-csharp, roslyn-nav, code-index —
  пины версий, проверки SHA256/провенанса, настройка исключений,
  диагностика «индекс не жив». Использовать когда codenav_cli.py detect
  показывает, что ни один бэкенд не жив, или при установке.
triggers:
  - user
  - model
allowed-tools:
  - exec
  - read
  - write
  - edit
---

# CodeNav Setup

Установка бэкендов **без user-level side effects**: никаких
`gortex install`/`gortex init`/`install.sh`/`code-cortex-mcp install` —
они прописывают MCP-клиенты, hooks и пользовательские конфиги. Только
бинарь + проектный конфиг + явный запуск индекса.

Общие правила:

- Версия пинится вместе с провенансом (ниже); обновление — только
  осознанное, со сменой пина в этом файле.
- Бинарники — в `~/.local/bin` (`chmod +x`, проверка `--version`);
  `dotnet tool install --global` для .NET-бэкендов.
- Smoke после установки: реальный запрос через
  `scripts/codenav_cli.py --backend <name> --project <abs>`.

## Предусловие: .NET 10 SDK

`graphify-csharp`, `roslyn-nav`, `code-index` требуют .NET 10
(`net10.0`). На машине может стоять только .NET 8 — тогда сначала:

```bash
# вариант A (выбор T02): официальный install-скрипт, channel 10.0
curl -sSL https://dot.net/v1/dotnet-install.sh -o /tmp/dotnet-install.sh
bash /tmp/dotnet-install.sh --channel 10.0 --install-dir "$HOME/.dotnet"
export PATH="$HOME/.dotnet:$PATH"   # добавить в shell rc при необходимости
dotnet --version                     # ожидается 10.0.x
# вариант B: brew install --cask dotnet-sdk (тянет актуальный major)
```

## gortex — пин v0.64.12

```bash
# darwin arm64; для других платформ — соответствующий asset релиза
VER=v0.64.12
curl -fsSLO "https://github.com/zzet/gortex/releases/download/$VER/gortex_darwin_arm64.tar.gz"
curl -fsSLO "https://github.com/zzet/gortex/releases/download/$VER/checksums.txt"
grep gortex_darwin_arm64.tar.gz checksums.txt | shasum -a 256 -c -
# cosign-верификация при наличии cosign: checksums.txt.sig + .pem
mkdir -p ~/.local/bin && tar -xzf gortex_darwin_arm64.tar.gz -C /tmp
gortex_bin=$(find /tmp -name gortex -type f | head -1)
install -m 755 "$gortex_bin" ~/.local/bin/gortex && rm -rf /tmp/gortex*
gortex version
```

Проектная настройка (в корне целевого репозитория):

1. `.gortex.yaml` — создать из
   `skills/codenav-setup/references/gortex.yaml.txt`. Суффикс `.txt`,
   не `.unity`: Unity импортирует `*.unity` внутри пакета как сцену и
   перезаписывает файл сериализованным YAML (проверено в T03 —
   шаблон был уничтожен живым Editor). Существующий
   файл **не перезаписывать**: конфликт ключей (`exclude`, `semantic`,
   `index`) — стоп и доклад пользователю; чужие ключи сохранить.
2. LSP-enrichment отключён ключом `semantic.enabled: false` —
   верифицировано по `docs/upgrade-v0.64.12.md` и `internal/config`
   (semantic-слой и LSP-router не создаются; repo-конфиг может
   `semantic.enabled` выключить, но не включить — механизм
   подтверждён для v0.64.12). Результат верификации: записан здесь.
3. `gortex daemon start --detach`
4. `gortex track <project-root>` (без `init` — он пишет `.mcp.json` и
   hooks)
5. Проверка: `gortex daemon status --format json` и
   `codenav_cli.py --backend gortex --project <root> overview`.

## code-cortex-mcp — пин v0.24.0

```bash
VER=v0.24.0
curl -fsSLO "https://github.com/tigercosmos/code-cortex-mcp/releases/download/$VER/code-cortex-mcp-darwin-arm64.tar.gz"
curl -fsSLO "https://github.com/tigercosmos/code-cortex-mcp/releases/download/$VER/checksums.txt"
grep code-cortex-mcp-darwin-arm64.tar.gz checksums.txt | shasum -a 256 -c -
# provenance: рядом лежит .bundle (sigstore) — при наличии cosign
mkdir -p ~/.local/bin && tar -xzf code-cortex-mcp-darwin-arm64.tar.gz -C /tmp
install -m 755 /tmp/code-cortex-mcp ~/.local/bin/code-cortex-mcp
code-cortex-mcp doctor
```

- Авто-update отсутствует как механизм (`update` — ручная команда);
  правило: `update` не вызывать вне осознанного обновления пина.
- Исключения: `.gitignore`, затем `.cbmignore` (gitignore-синтаксис) в
  корне проекта; симлинки индексер пропускает. `Library/` обычно уже в
  `.gitignore` Unity-проекта — проверить `git check-ignore Library`;
  если нет — добавить `Library/` в `.cbmignore` (не в `.gitignore`
  проекта). Доп.расширения — `.code-cortex.json` `extra_extensions`.
  Результат исследования: подтверждено по README/ARCHITECTURE.md
  v0.24.0; поведение на `Library/` — через gitignore-правила.
- Индекс проекта: `code-cortex-mcp cli index_repository
  --repo-path <abs> --mode fast` (режим `fast` — без similarity/semantic
  для экономии; `moderate`/`full` — при необходимости). Проверка:
  `cli index_status --project <abs>`.

## graphify-csharp — пин 0.2.2 (NuGet Graphify.CSharp)

```bash
dotnet tool install --global Graphify.CSharp --framework net10.0 --version 0.2.2
graphify-csharp --version   # smoke
```

- Требует .NET 10 SDK (см. выше); tool asset `net10.0` = Roslyn 5.9 /
  C# 14. Анализный `--target-framework` нужен только для
  multi-targeted проектов.
- Нужен Unity-сгенерированный `.sln`/`.slnx` в корне `UnityProject/`
  (Preferences → External Tools → regenerate). Если `.sln` нет —
  сгенерировать в Editor, не собирать csproj вручную.
- Smoke: `codenav_cli.py --backend graphify-csharp --project <root>
  symbol <реальный символ>` (cold query; `watch` — только по явному
  решению, foreground).

## roslyn-nav — пин commit 4461b98 (v2.1+, package 3.0.0)

Установка не из NuGet — clone по SHA + `dotnet pack`:

```bash
VER_SHA=4461b988171d08f438c247103a2de721a811d4b0   # main @ 2026-12-03
git clone https://github.com/Forgate-Labs/RoslynNavigator.git /tmp/roslyn-nav
cd /tmp/roslyn-nav && git checkout $VER_SHA
dotnet pack src/RoslynNavigator/RoslynNavigator.csproj -c Release
dotnet tool install --global --add-source ./src/RoslynNavigator/bin/Release RoslynNavigator
roslyn-nav --help
# провенанс: записать SHA256 собранного .nupkg и `dotnet --version`
shasum -a 256 src/RoslynNavigator/bin/Release/*.nupkg
dotnet --version
```

- Целевой фреймворк `net10.0` — нужен .NET 10 SDK.
- Навигационные команды требуют `--solution <path.sln>`; при отсутствии
  `.sln` — сгенерировать в Unity Editor. Мутации `dotnet *` — вне
  whitelist wrapper'а, не использовать.
- Стоковый `.sln` Unity содержит `*.Player.csproj` с дублирующимися
  display-именами — roslyn-nav отклоняет его («two projects named
  "X"»). Обход, проверенный в T03: фильтрованная копия без
  Player-строк рядом с оригиналом:

  ```bash
  grep -v '\.Player\.csproj' UnityProject/UnityProject.sln \
    > UnityProject/UnityProject.filtered.sln
  ```

  Сиротские `EndProject`/config-строки удалённых проектов инструменты
  терпят. `codenav_cli.py` сам предпочитает `.sln` без
  `.Player.csproj`-ссылок, `--sln` задаёт файл явно. Файл
  gitignored — после регенерации `.sln` в Editor пересоздать.

## code-index — пин commit cc2ffd9 (v0.1.0, CodeIndex.Cli)

```bash
VER_SHA=cc2ffd9ccc782ddcba2ff1a257bafdd79d2823a6   # main @ 2026-10-13
git clone https://github.com/donsimpson66/code-index.git /tmp/code-index
cd /tmp/code-index && git checkout $VER_SHA
dotnet pack src/CodeIndex.Cli -c Release
dotnet tool install --global --add-source ./src/CodeIndex.Cli/bin/Release CodeIndex.Cli
code-index --help
```

- .NET 10 SDK по `global.json` (10.0.302, rollForward latestFeature).
- Индекс — артефакт `<dir>/.code-index/` рядом с `.sln`:
  `code-index build <sln> --out <UnityProject>/.code-index`
  (инкрементально — `--incremental-from-index`). `dotnet run` не
  использовать: пересборка на каждый вызов ломает метрики и permission.
- Релизов с бинарями нет (v0.1.0 без assets) — провенанс по commit SHA
  + SHA256 `.nupkg`.

## Диагностика «индекс не жив»

| Симптом | Проверка |
|---|---|
| `detect` — `installed: false` | `which <binary>`; для dotnet-tool — `dotnet tool list -g` |
| gortex не live | `gortex daemon status` — daemon не поднят → `daemon start --detach`; проект не tracked → `gortex track` |
| code-cortex не live | `cli index_status --project <abs>` — проект не проиндексирован → `cli index_repository` |
| graphify-csharp | нет `watch`-сессии (`ps --json`) — для cold-запросов сессия не нужна; живость = binary + `.sln` |
| `.sln` не найден | сгенерировать в Unity Editor (External Tools → regenerate) |
| roslyn-nav: «two projects named» | стоковый `.sln` с `*.Player.csproj` → filtered-копия (см. секцию roslyn-nav) |
| `.code-index` отсутствует | `code-index build <sln> --out <dir>/.code-index` |
| wrapper `unsupported` | у бэкенда нет операции — proxy запрещён, взять аналог или grep |
| hook молчит | probe любого бэкенда упал → «не жив» by design; кэш 30с в `$TMPDIR` |
