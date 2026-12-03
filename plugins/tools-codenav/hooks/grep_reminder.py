#!/usr/bin/env python3
"""tools-codenav PreToolUse hook: remind to use the code index for
identifier searches when a live index exists.

stdin: Devin hook payload {"hook_event_name","tool_name","tool_input",
"session_id",...}. Always exits 0; stdout may carry
{"decision":"approve","reason":...} (advisory, never blocks).

Contract (fixed in PLAN T02):
- fires only for tool_name grep (pattern arg) or exec (command containing
  grep/rg/ag as a command word; the pattern is the next token);
- warns only on an exact C#-identifier-ish pattern (dotted members allowed,
  file-extension endings excluded; glob/path/regex-alternation -> silent);
- warns only when a live index is proven by a read-only probe per backend
  (timeout 2s; any failure -> "not live" -> silent);
- probe result cached 30s in ${TMPDIR:-/tmp} (mode 0600) keyed by
  session_id + project hash; at most one warning per session+project and a
  per-session rate limit in a separate file; cache hit spawns no processes.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time

PROBE_TIMEOUT = 2
CACHE_TTL = 30
RATE_LIMIT = 600
INDEX_MAX_AGE_DAYS = 7

IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$')
FILE_EXTS = {
    'cs', 'unity', 'prefab', 'asset', 'asmdef', 'asmref', 'json', 'xml',
    'yaml', 'yml', 'md', 'txt', 'log', 'shader', 'hlsl', 'compute',
    'cginc', 'uxml', 'uss', 'anim', 'controller', 'mat', 'physicMaterial',
    'png', 'jpg', 'jpeg', 'tga', 'psd', 'fbx', 'obj', 'meta', 'csproj',
    'sln', 'slnx', 'sh', 'py', 'js', 'ts', 'html', 'css', 'csv', 'dll',
    'so', 'bundle', 'lighting', 'giparams', 'terrainlayer', 'signal',
    'guiskin', 'preset', 'spriteatlas', 'playable', 'mask',
}
SEARCH_CMD_RE = re.compile(
    r'(?:^|[|;&\n(]\s*)(?:sudo\s+|env\s+(?:\w+=\S+\s+)*)?(grep|rg|ag)\s+')


def sanitize(name, limit=48):
    out = re.sub(r'[^A-Za-z0-9_-]', '_', name or 'nosession')
    return (out or 'nosession')[:limit]


def project_dir(payload):
    env = os.environ.get('DEVIN_PROJECT_DIR')
    if env and os.path.isdir(env):
        return os.path.abspath(env)
    return os.path.abspath(os.getcwd())


def project_hash(path):
    return hashlib.sha1(path.encode('utf8')).hexdigest()[:16]


def cache_path(kind, sid, phash):
    tmp = os.environ.get('TMPDIR') or '/tmp'
    name = f'codenav-hook-{kind}-{sanitize(sid)}-{phash}.json'
    return os.path.join(tmp, name)


def read_json(path):
    try:
        with open(path, encoding='utf8') as f:
            return json.load(f)
    except Exception:
        return None


def write_json(path, obj):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf8') as f:
            json.dump(obj, f)
        os.chmod(path, 0o600)
    except OSError:
        pass


def extract_pattern(payload):
    tool = payload.get('tool_name') or ''
    ti = payload.get('tool_input') or {}
    if tool == 'grep':
        pat = ti.get('pattern')
        return pat if isinstance(pat, str) else ''
    if tool == 'exec':
        cmd = ti.get('command')
        if not isinstance(cmd, str):
            return ''
        m = SEARCH_CMD_RE.search(cmd)
        if not m:
            return ''
        # first non-flag token after the search command is the pattern
        # (heuristic: skips -r/-n/--include=...; `-e PAT` collapses to PAT)
        for tok in re.split(r'\s+', cmd[m.end():].strip()):
            if tok and not tok.startswith('-'):
                return tok.strip('\'"')
        return ''
    return ''


def is_identifier(pat):
    if not pat or len(pat) > 200:
        return False
    if not IDENT_RE.match(pat):
        return False
    tail = pat.rsplit('.', 1)[-1]
    if tail.lower() in FILE_EXTS:
        return False
    return True


def which(binary):
    for d in os.environ.get('PATH', '').split(os.pathsep):
        p = os.path.join(d, binary)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def probe_gortex(project):
    exe = which('gortex')
    if not exe:
        return False
    try:
        p = subprocess.run([exe, 'daemon', 'status', '--format', 'json'],
                           capture_output=True, text=True,
                           timeout=PROBE_TIMEOUT)
    except Exception:
        return False
    if p.returncode != 0:
        return False
    try:
        json.loads(p.stdout)
        return True
    except ValueError:
        return 'running' in p.stdout.lower() or 'pid' in p.stdout.lower()


def probe_code_cortex(project):
    exe = which('code-cortex-mcp')
    if not exe:
        return False
    try:
        p = subprocess.run([exe, 'cli', 'index_status', '--project', project],
                           capture_output=True, text=True,
                           timeout=PROBE_TIMEOUT)
    except Exception:
        return False
    return p.returncode == 0 and '"error"' not in p.stdout


def probe_graphify(project):
    exe = which('graphify-csharp')
    if not exe:
        return False
    try:
        p = subprocess.run([exe, 'ps', '--json'], capture_output=True,
                           text=True, timeout=PROBE_TIMEOUT)
    except Exception:
        return False
    if p.returncode != 0:
        return False
    try:
        data = json.loads(p.stdout)
    except ValueError:
        return False
    sessions = data.get('sessions') if isinstance(data, dict) else data
    return bool(sessions)


def probe_code_index(project):
    # no resident index: a fresh .code-index artifact next to the .sln counts
    for d in (project, os.path.join(project, 'UnityProject')):
        meta = os.path.join(d, '.code-index', 'code-index.meta.json')
        data = read_json(meta)
        if not isinstance(data, dict):
            continue
        ts = data.get('generatedAtUtc')
        try:
            from datetime import datetime, timezone
            dt = datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
            age = (datetime.now(timezone.utc) - dt).days
            if age <= INDEX_MAX_AGE_DAYS:
                return True
        except Exception:
            # unparseable timestamp: fall back to file mtime
            try:
                if time.time() - os.path.getmtime(meta) < \
                        INDEX_MAX_AGE_DAYS * 86400:
                    return True
            except OSError:
                pass
    return False


PROBES = [
    ('graphify-csharp', probe_graphify),
    ('roslyn-nav', lambda p: False),   # no resident index: deferred
    ('code-index', probe_code_index),
    ('code-cortex', probe_code_cortex),
    ('gortex', probe_gortex),
]


def live_backend(project):
    for name, fn in PROBES:
        try:
            if fn(project):
                return name
        except Exception:
            continue
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if not isinstance(payload, dict):
        return 0
    pat = extract_pattern(payload)
    if not is_identifier(pat):
        return 0

    sid = str(payload.get('session_id') or 'nosession')
    project = project_dir(payload)
    phash = project_hash(project)

    probe_file = cache_path('probe', sid, phash)
    cached = read_json(probe_file)
    backend = None
    if isinstance(cached, dict) and time.time() - cached.get('ts', 0) < CACHE_TTL:
        backend = cached.get('backend')
    else:
        backend = live_backend(project)
        write_json(probe_file, {'ts': time.time(), 'backend': backend})
    if not backend:
        return 0

    warned_file = cache_path('warned', sid, phash)
    if os.path.exists(warned_file):
        return 0
    rl_file = cache_path('ratelimit', sid, 'global')
    rl = read_json(rl_file) or {}
    if time.time() - rl.get('ts', 0) < RATE_LIMIT:
        return 0

    write_json(rl_file, {'ts': time.time()})
    write_json(warned_file, {'ts': time.time(), 'backend': backend})
    reason = (
        f'codenav: для идентификатора «{pat}» жив индекс ({backend}). '
        'Точечный запрос через plugins/tools-codenav/scripts/codenav_cli.py '
        '(usages/callers/symbol) вместо grep; правила — '
        '/tools-codenav:codenav-navigating. «0 usages» не доказывает '
        'мёртвый код: UnityEvent/SerializeField/сцены вне индекса.')
    print(json.dumps({'decision': 'approve', 'reason': reason},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
