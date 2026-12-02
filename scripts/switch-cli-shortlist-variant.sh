#!/usr/bin/env bash
# switch-cli-shortlist-variant.sh — переключает BattleCity между фиксированными
# worktree V-old/V-new для A/B-теста cli-command-shortlist. Меняет и embedded
# symlink, и local-пути requiredPlugins в .devin/config.json, чтобы они не
# расходились.
#
# Использование:
#   scripts/switch-cli-shortlist-variant.sh \
#     --project-path /Users/andrey.sachuk/BattleCity --variant v-new
#
# Дополнительно можно переопределить корни worktree:
#   --old-root <path> --new-root <path>
# Exit: 0 — переключено, 2 — ошибка использования/окружения, 3 — нет plugin dirs.

set -u

PROJECT=""
VARIANT=""
OLD_ROOT=""
NEW_ROOT=""

while [ $# -gt 0 ]; do
  case "$1" in
    --project-path)
      [ $# -ge 2 ] || { echo "--project-path требует аргумент" >&2; exit 2; }
      PROJECT="$2"; shift 2;;
    --variant)
      [ $# -ge 2 ] || { echo "--variant требует аргумент" >&2; exit 2; }
      VARIANT="$2"; shift 2;;
    --old-root)
      [ $# -ge 2 ] || { echo "--old-root требует аргумент" >&2; exit 2; }
      OLD_ROOT="$2"; shift 2;;
    --new-root)
      [ $# -ge 2 ] || { echo "--new-root требует аргумент" >&2; exit 2; }
      NEW_ROOT="$2"; shift 2;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done

[ -n "$PROJECT" ] || { echo "usage: $0 --project-path <path> --variant v-old|v-new" >&2; exit 2; }
[ "$VARIANT" = "v-old" ] || [ "$VARIANT" = "v-new" ] || {
  echo "--variant должен быть v-old или v-new" >&2; exit 2; }
command -v python3 >/dev/null || { echo "python3 не найден" >&2; exit 2; }
[ -d "$PROJECT" ] || { echo "project не найден: $PROJECT" >&2; exit 2; }

REPO_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PARENT=$(dirname "$REPO_ROOT")
[ -n "$OLD_ROOT" ] || OLD_ROOT="$PARENT/devin-gamedev-harness-v-old"
[ -n "$NEW_ROOT" ] || NEW_ROOT="$PARENT/devin-gamedev-harness-v-new"

if [ "$VARIANT" = "v-old" ]; then
  TARGET="$OLD_ROOT"
else
  TARGET="$NEW_ROOT"
fi

CONFIG="$PROJECT/.devin/config.json"
LINK="$PROJECT/Packages/com.ac0nite.devin-harness"
[ -f "$CONFIG" ] || { echo "config не найден: $CONFIG" >&2; exit 2; }
[ -d "$TARGET/plugins" ] || { echo "worktree без plugins/: $TARGET" >&2; exit 2; }
[ -f "$TARGET/catalog.json" ] || { echo "worktree без catalog.json: $TARGET" >&2; exit 2; }

if [ -e "$LINK" ] && [ ! -L "$LINK" ]; then
  echo "$LINK существует и не является symlink — отказ" >&2
  exit 2
fi

PROJECT_ENV="$PROJECT" TARGET_ENV="$TARGET" OLD_ROOT_ENV="$OLD_ROOT" NEW_ROOT_ENV="$NEW_ROOT" LINK_ENV="$LINK" python3 - <<'PY'
import json, os, sys
from pathlib import Path
project = Path(os.environ["PROJECT_ENV"])
target = Path(os.environ["TARGET_ENV"])
config = project / ".devin" / "config.json"
data = json.loads(config.read_text())
entries = data.get("requiredPlugins")
if not isinstance(entries, list) or not entries:
    print("requiredPlugins пуст или отсутствует", file=sys.stderr)
    sys.exit(2)
missing = []
rewritten = 0
foreign = 0
roots = [
    os.environ["LINK_ENV"].replace("\\", "/").rstrip("/"),
    os.environ["OLD_ROOT_ENV"].replace("\\", "/").rstrip("/"),
    os.environ["NEW_ROOT_ENV"].replace("\\", "/").rstrip("/"),
]
for entry in entries:
    path = str(entry.get("path", "")).replace("\\", "/")
    matched = False
    for root in roots:
        prefix = root + "/plugins/"
        if not path.startswith(prefix):
            continue
        suffix = path[len(root):]
        new_path = str(target).rstrip("/") + suffix
        if not os.path.isdir(new_path):
            missing.append(new_path)
        entry["source"] = "local"
        entry["path"] = new_path
        rewritten += 1
        matched = True
        break
    if not matched:
        foreign += 1
if rewritten == 0:
    print("requiredPlugins не содержит local-путей harness — сначала Apply/T01", file=sys.stderr)
    sys.exit(2)
if missing:
    print("в target нет plugin dirs:\n" + "\n".join(missing), file=sys.stderr)
    sys.exit(3)
tmp = config.with_name("config.json.tmp-switch")
tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
os.replace(tmp, config)
print(f"config: {rewritten} harness plugin paths -> {target}; foreign preserved: {foreign}")
PY
rc=$?
[ "$rc" = 0 ] || exit "$rc"

ln -sfn "$TARGET" "$LINK" || { echo "не удалось перенавесить symlink $LINK" >&2; exit 2; }

MARKER="$TARGET/plugins/unity-baseline/skills/unity-cli/references/cli-command-shortlist.md"
if [ -f "$MARKER" ]; then
  SHORTLIST="present"
else
  SHORTLIST="absent"
fi
printf 'switched variant=%s target=%s shortlist=%s\n' "$VARIANT" "$TARGET" "$SHORTLIST"
