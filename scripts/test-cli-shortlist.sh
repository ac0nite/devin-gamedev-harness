#!/usr/bin/env bash
# test-cli-shortlist.sh — регрессионная проверка синтаксиса и грабель из
# plugins/unity-baseline/skills/unity-cli/references/cli-command-shortlist.md
# против живого Editor. Каждый кейс воспроизводит задокументированный вызов
# и проверяет задокументированный же результат (exit-код, формат, ошибку).
#
# Использование:
#   scripts/test-cli-shortlist.sh --project-path <путь-к-unity-проекту>
#
# Предусловие: Editor проекта запущен и в state ready (unity status).
# Верифицировано при написании на CLI 1.1.0 + com.unity.pipeline 1.0.0/1.0.1;
# на других версиях FAIL — это сигнал устаревания шортлиста, а не баг теста.
# Exit: 0 — все PASS/SKIP, 1 — есть FAIL, 2 — ошибка использования.

set -u

PROJECT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --project-path)
      [ $# -ge 2 ] || { echo "--project-path требует аргумент" >&2; exit 2; }
      PROJECT="$2"; shift 2;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done
[ -n "$PROJECT" ] || { echo "usage: $0 --project-path <path>" >&2; exit 2; }
command -v unity >/dev/null || { echo "unity CLI не найден в PATH" >&2; exit 2; }
command -v python3 >/dev/null || { echo "python3 не найден в PATH" >&2; exit 2; }
[ -d "$PROJECT" ] || { echo "project path не существует: $PROJECT" >&2; exit 2; }

PASS=0; FAIL=0; SKIP=0; FAILED_CASES=""
OUT=$(mktemp -t cli-shortlist-test.XXXXXX) || exit 2
ERR=$(mktemp -t cli-shortlist-test-err.XXXXXX) || { rm -f "$OUT"; exit 2; }
trap 'rm -f "$OUT" "$ERR"' EXIT

unity status --project-path "$PROJECT" --format json >"$OUT" 2>"$ERR"
if [ $? -ne 0 ]; then
  echo "unity status failed; Editor не запущен или недоступен" >&2
  cat "$ERR" >&2
  exit 2
fi
OUT="$OUT" python3 - <<'PY'
import json,os,sys
try:
    obj=json.load(open(os.environ["OUT"]))
except Exception as e:
    print(f"unity status вернул не-JSON: {e}", file=sys.stderr)
    sys.exit(1)
data=obj.get("data",{}) if isinstance(obj,dict) else {}
items=data.get("instances") or data.get("items") or []
sys.exit(0 if any(x.get("state")=="ready" for x in items) else 1)
PY
if [ $? -ne 0 ]; then
  echo "Editor проекта не в state ready: $PROJECT" >&2
  echo "Запустите Editor и дождитесь ready перед регрессией." >&2
  exit 2
fi

# run_case <name> <expected-exit> <command args...>
run_case() {
  local name="$1" want="$2"; shift 2
  unity command --project-path "$PROJECT" "$@" --format json >"$OUT" 2>"$ERR"
  local got=$?
  if [ "$got" = "$want" ]; then
    echo "PASS  $name (exit $got)"
    PASS=$((PASS+1))
    return 0
  else
    echo "FAIL  $name (exit $got, ожидался $want)"
    sed 's/^/      /' "$OUT" | head -3
    if [ -s "$ERR" ]; then sed 's/^/      ! /' "$ERR" | head -3; fi
    FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES $name"
    return 1
  fi
}

skip() { echo "SKIP  $1 ($2)"; SKIP=$((SKIP+1)); }

json_field() { # json_field <ключ> — печатает obj[ключ] из первой строки OUT
  OUT="$OUT" python3 - "$1" <<'PY'
import json,os,sys
line=open(os.environ["OUT"]).readline().strip()
if not line: sys.exit(1)
obj=json.loads(line)
key=sys.argv[1]
if key not in obj: sys.exit(1)
print(obj[key])
PY
}

echo "== cli-shortlist regression против $PROJECT =="

# 1. gameobject find — exit 0, строки JSONL с instanceId
run_case find-by-type 0 gameobject find --type Camera
CAMERA_ID=""
if [ -s "$OUT" ]; then
  CAMERA_ID=$(json_field "instanceId")
  [ -n "$CAMERA_ID" ] || echo "      (вывод не пуст, но instanceId не извлечён — проверь формат)"
else
  echo "      (в сцене нет Camera — зависимые кейсы будут SKIP)"
fi

# 2. asset find — exit 0, JSONL с assetPath
run_case asset-find-so 0 asset find --type ScriptableObject --limit 3
SO_PATH=""
SO_CANDIDATES=""
if [ -s "$OUT" ]; then
  SO_CANDIDATES=$(OUT="$OUT" python3 - <<'PY'
import json,os
for line in open(os.environ["OUT"]):
    line=line.strip()
    if not line: continue
    try: path=json.loads(line).get("assetPath")
    except json.JSONDecodeError: continue
    if path: print(path)
PY
)
  SO_PATH=$(printf '%s\n' "$SO_CANDIDATES" | sed -n '1p')
fi

# 3. component get_fields на SO — exit 0, дескрипторы полей
# первое скалярное поле — value-формат у массивов/объектов версионируется
# отдельно и не должен делать тест флейки
FIELD_NAME=""
FIELDS_SCANNED=0
FIELDS_FAILED=0
if [ -n "$SO_CANDIDATES" ]; then
  while IFS= read -r candidate; do
    [ -n "$candidate" ] || continue
    unity command --project-path "$PROJECT" component get_fields --target "$candidate" --format json >"$OUT" 2>"$ERR" </dev/null
    if [ $? -ne 0 ]; then
      FIELDS_FAILED=$((FIELDS_FAILED+1))
      continue
    fi
    FIELDS_SCANNED=$((FIELDS_SCANNED+1))
    CANDIDATE_FIELD=$(OUT="$OUT" python3 - <<'PY'
import json,os
for line in open(os.environ["OUT"]):
    line=line.strip()
    if not line: continue
    try: obj=json.loads(line)
    except json.JSONDecodeError: continue
    if obj.get("propertyType") in ("String","Integer","Float","Boolean","Enum") and not obj.get("isArray"):
        print(obj["name"]); break
PY
)
    if [ -n "$CANDIDATE_FIELD" ]; then
      SO_PATH="$candidate"
      FIELD_NAME="$CANDIDATE_FIELD"
      break
    fi
  done <<EOF
$SO_CANDIDATES
EOF
fi

if [ -n "$SO_PATH" ]; then
  run_case get-fields-so 0 component get_fields --target "$SO_PATH"
else
  skip get-fields-so "нет ScriptableObject в проекте"
fi

# 4. get_fields --field X --detail value — exit 0, сырое JSON-значение
if [ -n "$SO_PATH" ] && [ -n "$FIELD_NAME" ]; then
  run_case get-field-value 0 component get_fields --target "$SO_PATH" --field "$FIELD_NAME" --detail value
elif [ -n "$SO_PATH" ]; then
  skip get-field-value "нет скалярного поля у первых SO-кандидатов (прочитано $FIELDS_SCANNED, ошибок get_fields $FIELDS_FAILED)"
else
  skip get-field-value "нет поля из кейса 3"
fi

# 5. get_properties без --type на GameObject — exit 2
if [ -n "$CAMERA_ID" ]; then
  run_case get-props-notype 2 component get_properties --target "$CAMERA_ID"
else
  skip get-props-notype "нет GameObject с Camera"
fi

# 6. get_properties с --type — exit 0, JSON с properties
if [ -n "$CAMERA_ID" ]; then
  if run_case get-props-typed 0 component get_properties --target "$CAMERA_ID" --type Camera; then
    OUT="$OUT" python3 - <<'PY'
import json,os,sys
line=open(os.environ["OUT"]).readline().strip()
obj=json.loads(line) if line else {}
sys.exit(0 if "properties" in obj else 1)
PY
    if [ $? -ne 0 ]; then
      echo "FAIL  get-props-typed-format (нет ключа properties — формат изменился?)"
      FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES get-props-typed-format"
    fi
  fi
else
  skip get-props-typed "нет GameObject с Camera"
fi

# 7. editor invoke_menu Assets/Refresh — exit 0
run_case menu-refresh 0 editor invoke_menu --path "Assets/Refresh"

# 8. editor invoke_menu с несуществующим пунктом — exit 13
run_case menu-bogus 13 editor invoke_menu --path "Assets/NoSuchMenuItemXYZ"

# 9. job batch dry-run с cross-ref $0.[0].instanceId — exit 0, valid:true
run_case batch-dryrun-crossref 0 job batch --dry-run true --operations '[{"command":"gameobject find","params":{"type":"Camera"}},{"command":"component get_properties","params":{"target":"$0.[0].instanceId","type":"Camera"}}]'

# 10. job batch с неверной формой ref $0[0].instanceId — exit 6
# (обе операции read-only; transactional откатывает применённое)
run_case batch-badref 6 job batch --operations '[{"command":"gameobject find","params":{"type":"Camera"}},{"command":"component get_properties","params":{"target":"$0[0].instanceId","type":"Camera"}}]'

# 11. console status — exit 0, счётчики без entries
if run_case console-status 0 console status; then
  OUT="$OUT" python3 - <<'PY'
import json,os,sys
line=open(os.environ["OUT"]).readline().strip()
obj=json.loads(line) if line else {}
sys.exit(0 if "counts" in obj and "groundTruth" in obj else 1)
PY
  if [ $? -ne 0 ]; then
    echo "FAIL  console-status-format (нет counts/groundTruth — формат изменился?)"
    FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES console-status-format"
  fi
fi

# 12. console get с ограничением — exit 0 (пусто при отсутствии ошибок — тоже PASS)
run_case console-get-bounded 0 console get --level error --tail 2

# 13. editor status — exit 0, поле playMode (замена несуществующего editor.playmode status)
if run_case editor-status 0 editor status; then
  OUT="$OUT" python3 - <<'PY'
import json,os,sys
line=open(os.environ["OUT"]).readline().strip()
obj=json.loads(line) if line else {}
sys.exit(0 if "playMode" in obj else 1)
PY
  if [ $? -ne 0 ]; then
    echo "FAIL  editor-status-format (нет playMode — формат изменился?)"
    FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES editor-status-format"
  fi
fi

# 14. scene list_open — exit 0
run_case scene-list-open 0 scene list_open

# 15. scene get_hierarchy — корни несут instanceId (основа правила «не нужен повторный find»)
if run_case scene-hierarchy 0 scene get_hierarchy; then
  OUT="$OUT" python3 - <<'PY'
import json,os,sys
line=open(os.environ["OUT"]).readline().strip()
obj=json.loads(line) if line else {}
roots=obj.get("roots") or []
sys.exit(0 if roots and "instanceId" in roots[0] else 1)
PY
  if [ $? -ne 0 ]; then
    echo "FAIL  scene-hierarchy-format (roots без instanceId — формат изменился?)"
    FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES scene-hierarchy-format"
  fi
fi

# 16. editor.playmode status не существует — exit 13 (задокументированное отсутствие)
run_case playmode-status-missing 13 editor.playmode status

# 17. discovery-цены: --query держится маленьким (дрейф — сигнал обновить цифры шортлиста)
QUERY_BYTES=$(unity command --query console 2>/dev/null | wc -c | tr -d ' ')
if [ "${QUERY_BYTES:-0}" -gt 0 ] && [ "$QUERY_BYTES" -lt 6000 ]; then
  echo "PASS  query-compact-size (${QUERY_BYTES} B < 6000)"
  PASS=$((PASS+1))
else
  echo "FAIL  query-compact-size (${QUERY_BYTES:-0} B — ожидалось 1..5999; проверь цифры discovery в шортлисте)"
  FAIL=$((FAIL+1)); FAILED_CASES="$FAILED_CASES query-compact-size"
fi

echo "== итог: PASS=$PASS SKIP=$SKIP FAIL=$FAIL =="
[ "$FAIL" = 0 ] || { echo "провалены:$FAILED_CASES"; exit 1; }
exit 0
