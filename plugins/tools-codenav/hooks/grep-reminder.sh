#!/bin/bash
# tools-codenav PreToolUse hook entry (matcher ^(grep|exec)$).
# Advisory only: always exit 0; the python helper decides warn/silent.
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/grep_reminder.py"
