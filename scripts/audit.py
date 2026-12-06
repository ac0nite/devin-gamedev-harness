#!/usr/bin/env python3
"""Audit checks for the devin-gamedev-harness repo.

Used both as a CLI (`python3 scripts/audit.py [all|validate|meta|freshness|claims|claims-diff|budget]`)
and by scripts/harness_check_mcp.py, which exposes the same checks as MCP tools.
"""
from collections import Counter
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGINS = os.path.join(ROOT, 'plugins')

VALID_HOOK_EVENTS = {
    'PreToolUse', 'PostToolUse', 'PermissionRequest', 'UserPromptSubmit',
    'Stop', 'PreCompact', 'PostCompact', 'PostCompaction',
    'SessionStart', 'SessionEnd',
}
RULE_RE = re.compile(r'^(Exec|Read|Write|Fetch|Mcp)\(.+\)$')
MCP_RULE_RE = re.compile(r'^mcp__[\w*]+$')
BUILTIN_TOOLS = {
    'read', 'write', 'edit', 'exec', 'grep', 'glob', 'skill',
    'web_search', 'webfetch', 'mcp_call_tool', 'ask_user_question',
    'todo_write', 'notebook_read', 'notebook_edit', 'code_search',
}
MCP_TOOL_RE = re.compile(r'^mcp__\w+__[\w*]+$')


def plugin_dirs():
    return [d for d in sorted(os.listdir(PLUGINS))
            if os.path.isdir(os.path.join(PLUGINS, d))]


def rel(p):
    return os.path.relpath(p, ROOT)


def check_meta():
    """Missing metas, orphan metas, duplicate GUIDs."""
    errors, warnings = [], []
    guids = {}
    for d in plugin_dirs():
        top = os.path.join(PLUGINS, d)
        if not os.path.exists(top + '.meta'):
            errors.append(f'missing .meta for plugins/{d}')
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = [x for x in dirnames if not x.startswith('.')]
            for name in dirnames + filenames:
                if name.startswith('.'):
                    continue
                p = os.path.join(dirpath, name)
                if name.endswith('.meta'):
                    target = p[:-5]
                    if not os.path.exists(target):
                        warnings.append(f'orphan .meta {rel(p)}')
                    m = re.search(r'^guid:\s*([0-9a-f]{32})', open(p, encoding='utf8').read(), re.M)
                    if m:
                        guids.setdefault(m.group(1), []).append(rel(p))
                else:
                    if not os.path.exists(p + '.meta'):
                        errors.append(f'missing .meta for {rel(p)}')
    for g, files in guids.items():
        if len(files) > 1:
            errors.append(f'duplicate GUID {g}: {", ".join(files)}')
    return errors, warnings


def frontmatter_of(path):
    m = re.match(r'---\n(.*?)\n---', open(path, encoding='utf8').read(), re.S)
    return m.group(1) if m else ''


_YAML_UNESCAPE = {'n': '\n', 't': '\t', 'r': '\r', '0': '\0', 'a': '\a',
                  'b': '\b', 'f': '\f', 'v': '\v', '\\': '\\', '"': '"',
                  "'": "'", '/': '/'}


def _yaml_scalar(fm, key):
    """Scalar value of `key:` in frontmatter; >- and |- blocks flattened to text."""
    lines = fm.split('\n')
    for i, line in enumerate(lines):
        m = re.match(re.escape(key) + r':[ \t]*(.*)$', line)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest[:1] in ('>', '|'):
            buf = []
            for ln in lines[i + 1:]:
                if ln.strip() and not ln[0].isspace():
                    break
                buf.append(ln)
            return ' '.join(buf)
        if rest[:1] == '#':
            return ''
        if rest[:1] in ('"', "'"):
            q, out, j = rest[0], [], 1
            while j < len(rest):
                c = rest[j]
                if q == '"' and c == '\\' and j + 1 < len(rest):
                    out.append(_YAML_UNESCAPE.get(rest[j + 1], rest[j + 1]))
                    j += 2
                    continue
                if q == "'" and rest[j:j + 2] == "''":
                    out.append("'")
                    j += 2
                    continue
                if c == q:
                    break
                out.append(c)
                j += 1
            return ''.join(out)
        return rest.split(' #', 1)[0].strip()
    return ''


def description_of(path):
    """Normalized `description` of a SKILL.md/agents .md: whitespace runs -> one space."""
    return re.sub(r'\s+', ' ', _yaml_scalar(frontmatter_of(path), 'description')).strip()


CYRILLIC_RE = re.compile(
    '[\\u0400-\\u04FF\\u0500-\\u052F\\u1C80-\\u1C8F\\u2DE0-\\u2DFF\\uA640-\\uA69F]')


def _tokens(text):
    """~N estimate: bytes/4 for latin, bytes/2.5 for cyrillic."""
    cyr = sum(len(c.encode('utf8')) for c in text if CYRILLIC_RE.match(c))
    return (len(text.encode('utf8')) - cyr) / 4 + cyr / 2.5


ALWAYS_ON_RE = re.compile(r'^trigger:\s*always_on\b', re.M)


def _plugin_stats(pdir):
    st = {'agents_bytes': 0, 'rules_count': 0, 'rules_bytes': 0,
          'always_on_text': '', 'descs': []}
    agents_md = os.path.join(pdir, 'AGENTS.md')
    if os.path.exists(agents_md):
        st['agents_bytes'] = os.path.getsize(agents_md)
        st['always_on_text'] += open(agents_md, encoding='utf8').read()
    rdir = os.path.join(pdir, 'rules')
    if os.path.isdir(rdir):
        for f in sorted(os.listdir(rdir)):
            p = os.path.join(rdir, f)
            if f.endswith('.md') and os.path.isfile(p) and ALWAYS_ON_RE.search(frontmatter_of(p)):
                st['rules_count'] += 1
                st['rules_bytes'] += os.path.getsize(p)
                st['always_on_text'] += open(p, encoding='utf8').read()
    sdir = os.path.join(pdir, 'skills')
    if os.path.isdir(sdir):
        for s in sorted(os.listdir(sdir)):
            sf = os.path.join(sdir, s, 'SKILL.md')
            if os.path.isfile(sf):
                st['descs'].append((s, description_of(sf)))
    adir = os.path.join(pdir, 'agents')
    if os.path.isdir(adir):
        for f in sorted(os.listdir(adir)):
            if f.endswith('.md'):
                st['descs'].append((f[:-3], description_of(os.path.join(adir, f))))
    return st


def _dedupe_paths(paths):
    seen, out = set(), []
    for pp in paths:
        base = os.path.basename(pp)
        if base and base not in seen:
            seen.add(base)
            out.append(pp)
    return out


def check_budget():
    """Static context budget: always-on bytes and description lengths per plugin/profile."""
    cat_path = os.path.join(ROOT, 'catalog.json')
    try:
        cat = json.load(open(cat_path))
    except Exception as e:
        return f'ERROR reading catalog.json: {e}'
    stats = {d: _plugin_stats(os.path.join(PLUGINS, d)) for d in plugin_dirs()}

    lines = ['== Plugins ==']
    for d, st in stats.items():
        desc_chars = sum(len(t) for _, t in st['descs'])
        nd = len(st['descs'])
        lines.append(f'{d}: AGENTS.md {st["agents_bytes"]} B; '
                     f'rules always_on {st["rules_count"]} ({st["rules_bytes"]} B); '
                     f'{nd} description{"" if nd == 1 else "s"}, {desc_chars} chars')

    all_descs = [(n, t, d) for d, st in stats.items() for n, t in st['descs']]
    lines.append(f'total: {len(all_descs)} descriptions, '
                 f'{sum(len(t) for _, t, _ in all_descs)} chars; '
                 f'>500 chars: {len([x for x in all_descs if len(x[1]) > 500])}')
    lines.append('Top-5 longest descriptions:')
    for n, t, d in sorted(all_descs, key=lambda x: -len(x[1]))[:5]:
        lines.append(f'  {len(t):>4}  {n} ({d})')

    default = next((p for p in cat.get('profiles', []) if p.get('id') == 'default'), None)
    if default is None:
        return 'ERROR: catalog.json has no profile with id="default"'
    def_paths = default.get('pluginPaths', [])
    all_entries = cat.get('plugins', []) + cat.get('libraries', [])
    path_by_id = {e.get('id'): e.get('pluginPath', '') for e in all_entries}
    profiles = [
        ('P-default', def_paths),
        ('P-rider', _dedupe_paths(def_paths + [path_by_id.get('ide-rider', '')])),
        ('P-full', _dedupe_paths(e.get('pluginPath', '') for e in all_entries)),
    ]
    lines.append('== Profiles ==')
    for label, paths in profiles:
        sel = [stats[os.path.basename(p)] for p in paths
               if os.path.basename(p) in stats]
        missing = [p for p in paths if os.path.basename(p) not in stats]
        if missing:
            lines.append(f'  WARN: profile paths missing under plugins/: {missing}')
        aon_bytes = sum(st['agents_bytes'] + st['rules_bytes'] for st in sel)
        aon_text = ''.join(st['always_on_text'] for st in sel)
        desc_n = sum(len(st['descs']) for st in sel)
        desc_chars = sum(len(t) for st in sel for _, t in st['descs'])
        desc_tok = sum(_tokens(t) for st in sel for _, t in st['descs'])
        lines.append(f'{label} ({", ".join(os.path.basename(p) for p in paths)}):')
        lines.append(f'  always-on: {aon_bytes} B (~{_tokens(aon_text):.0f} tok); '
                     f'descriptions: {desc_n}, {desc_chars} chars '
                     f'(~{desc_tok:.0f} tok)')
    return '\n'.join(lines)


def check_structure():
    """Manifests, catalog consistency, skill frontmatter, hooks.json sanity."""
    errors = []
    for d in plugin_dirs():
        pdir = os.path.join(PLUGINS, d)
        manifest = os.path.join(pdir, '.devin-plugin', 'plugin.json')
        if not os.path.exists(manifest):
            errors.append(f'plugins/{d}: missing .devin-plugin/plugin.json')
            continue
        try:
            m = json.load(open(manifest))
        except Exception as e:
            errors.append(f'{rel(manifest)}: invalid JSON ({e})')
            continue
        if not re.match(r'^[a-z0-9.-]+$', m.get('name', '')):
            errors.append(f'{rel(manifest)}: bad name {m.get("name")!r}')

        hooks_file = os.path.join(pdir, 'hooks.json')
        if os.path.exists(hooks_file):
            try:
                hooks = json.load(open(hooks_file))
                for ev, groups in hooks.items():
                    if ev not in VALID_HOOK_EVENTS:
                        errors.append(f'{rel(hooks_file)}: unknown event {ev!r}')
                        continue
                    for g in groups or []:
                        matcher = g.get('matcher', '') or ''
                        try:
                            re.compile(matcher)
                        except re.error as e:
                            errors.append(f'{rel(hooks_file)}: bad matcher {matcher!r} ({e})')
                        for h in g.get('hooks', []):
                            cmd = h.get('command', '')
                            for script in re.findall(r'hooks/[\w.-]+\.sh', cmd):
                                if not os.path.exists(os.path.join(pdir, script)):
                                    errors.append(f'{rel(hooks_file)}: missing script {script}')
            except Exception as e:
                errors.append(f'{rel(hooks_file)}: invalid JSON ({e})')

        adir = os.path.join(pdir, 'agents')
        if os.path.isdir(adir):
            for f in os.listdir(adir):
                if f.endswith('.md') and not re.search(r'^description:', frontmatter_of(os.path.join(adir, f)), re.M):
                    errors.append(f'{rel(os.path.join(adir, f))}: missing description')

        sdir = os.path.join(pdir, 'skills')
        if not os.path.isdir(sdir):
            continue
        seen_names = {}
        for s in sorted(os.listdir(sdir)):
            sd = os.path.join(sdir, s)
            if not os.path.isdir(sd) or all(f.startswith('.') for f in os.listdir(sd)):
                continue
            sf = os.path.join(sd, 'SKILL.md')
            if not os.path.exists(sf):
                errors.append(f'{rel(sd)}: missing SKILL.md')
                continue
            fm, body = frontmatter_of(sf), open(sf, encoding='utf8').read()
            name = (re.search(r'^name:\s*(\S+)', fm, re.M) or [None, None])[1]
            if name != s:
                errors.append(f'{rel(sf)}: name {name!r} != dir {s!r}')
            if name:
                if name in seen_names:
                    errors.append(f'{rel(sf)}: skill name {name!r} also in {seen_names[name]}')
                seen_names[name] = sf
            if not re.search(r'^description:', fm, re.M):
                errors.append(f'{rel(sf)}: missing description')
            am = re.search(r'^allowed-tools:\n((?:  - .+\n)+)', fm, re.M)
            if am:
                for t in re.findall(r'  - (.+)', am.group(1)):
                    t = t.strip()
                    if not (t in BUILTIN_TOOLS or MCP_TOOL_RE.match(t)):
                        errors.append(f'{rel(sf)}: unknown allowed-tools entry {t!r}')
            rdir = os.path.join(sd, 'references')
            if os.path.isdir(rdir):
                for r in sorted(os.listdir(rdir)):
                    if r.endswith('.md') and r not in body:
                        errors.append(f'{rel(sf)}: orphan reference {r}')

    cat_path = os.path.join(ROOT, 'catalog.json')
    try:
        cat = json.load(open(cat_path))
    except Exception as e:
        return errors + [f'catalog.json: invalid JSON ({e})']
    ids = set()
    for p in cat.get('plugins', []) + cat.get('libraries', []):
        ids.add(p.get('id'))
        pp = p.get('pluginPath', '')
        if not os.path.isdir(os.path.join(ROOT, pp)):
            errors.append(f'catalog.json: path does not exist {pp!r}')
        pv = p.get('pinnedVersion')
        if pv is not None and not (isinstance(pv, str) and PINNED_VERSION_RE.match(pv)):
            errors.append(f'catalog.json: {p.get("id")} pinnedVersion must be "vX.Y.Z", got {pv!r}')
    if len(ids) != len(cat.get('plugins', []) + cat.get('libraries', [])):
        errors.append('catalog.json: duplicate ids')

    def check_rules(obj, where):
        for k in ('allow', 'ask', 'deny', 'denyWhenOff'):
            lst = obj.get(k)
            if lst is None:
                continue
            if not isinstance(lst, list):
                errors.append(f'{where}: {k} must be array')
                continue
            for r in lst:
                if not isinstance(r, str) or not (RULE_RE.match(r) or MCP_RULE_RE.match(r)):
                    errors.append(f'{where}: bad rule {r!r}')
    if 'permissionsBaseline' in cat:
        check_rules(cat['permissionsBaseline'], 'permissionsBaseline')
    for p in cat.get('permissions', []):
        if not (p.get('id') and p.get('label')):
            errors.append(f'catalog.json: permissions entry missing id/label: {p.get("id")}')
        check_rules(p, f'permissions[{p.get("id")}]')

    for g in cat.get('exclusiveGroups', []):
        gid = g.get('id') or '?'
        options = g.get('options') or []
        if not (g.get('id') and g.get('label')):
            errors.append(f'catalog.json: exclusiveGroups entry missing id/label: {gid}')
        if len(options) < 2:
            errors.append(f'catalog.json: exclusiveGroups[{gid}] needs >=2 options')
        opt_ids = set()
        for o in options:
            oid = o.get('id') or '?'
            if oid in opt_ids:
                errors.append(f'catalog.json: exclusiveGroups[{gid}] duplicate option {oid!r}')
            opt_ids.add(oid)
            pp = o.get('pluginPath')
            if pp and not os.path.isdir(os.path.join(ROOT, pp)):
                errors.append(f'catalog.json: exclusiveGroups[{gid}].{oid} path does not exist {pp!r}')
        default = g.get('default')
        if default is not None and default not in opt_ids:
            errors.append(f'catalog.json: exclusiveGroups[{gid}] unknown default {default!r}')

    mcp_list = cat.get('mcpServers', [])
    if not isinstance(mcp_list, list):
        errors.append('catalog.json: mcpServers must be array')
        return errors
    seen_mcp = set()
    for s in mcp_list:
        sid = s.get('id') or '?'
        if not (s.get('id') and s.get('label')):
            errors.append(f'catalog.json: mcpServers entry missing id/label: {sid}')
        if sid in seen_mcp:
            errors.append(f'catalog.json: mcpServers duplicate id {sid!r}')
        seen_mcp.add(sid)
        if bool(s.get('command')) == bool(s.get('url')):
            errors.append(f'catalog.json: mcpServers[{sid}] needs exactly one of command/url')
        if 'args' in s and not isinstance(s['args'], list):
            errors.append(f'catalog.json: mcpServers[{sid}].args must be array')
        if 'envKey' in s and not isinstance(s['envKey'], str):
            errors.append(f'catalog.json: mcpServers[{sid}].envKey must be string')
        if 'transport' in s and s['transport'] not in ('http', 'sse'):
            errors.append(f'catalog.json: mcpServers[{sid}].transport must be http|sse')
        elif s.get('url') and 'transport' not in s:
            errors.append(f'catalog.json: mcpServers[{sid}] url requires explicit transport')
        if 'disabledByDefault' in s and not isinstance(s['disabledByDefault'], bool):
            errors.append(f'catalog.json: mcpServers[{sid}].disabledByDefault must be boolean')
        if 'disabledTools' in s:
            dt = s['disabledTools']
            if not (isinstance(dt, list)
                    and all(isinstance(t, str) for t in dt)):
                errors.append(f'catalog.json: mcpServers[{sid}].disabledTools must be array of strings')
            elif any(not t for t in dt):
                errors.append(f'catalog.json: mcpServers[{sid}].disabledTools contains empty string')
    return errors


SEMVER_RE = re.compile(r'^refs/tags/v?(\d+)\.(\d+)(?:\.(\d+))?')


def _latest_tag(repo_url):
    try:
        out = subprocess.run(
            ['git', 'ls-remote', '--tags', repo_url],
            capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return None, 'ls-remote failed'
    best = None
    for line in out.splitlines():
        m = SEMVER_RE.search(line.split('\t')[-1].strip())
        if m:
            v = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
            if best is None or v > best:
                best = v
    return best, None


UPSTREAM_VERSION_RE = re.compile(r'upstream-version:\s*v?(\d+)\.(\d+)(?:\.(\d+))?', re.I)


def _documented_version(skill_text):
    """Pinned version: explicit `upstream-version:` marker wins over the number heuristic."""
    m = UPSTREAM_VERSION_RE.search(skill_text)
    if m:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    versions = [(int(a), int(b), int(c or 0)) for a, b, c in
                re.findall(r'(?<![\w.])(\d+)\.(\d+)(?:\.(\d+))?(?![\w.])', skill_text)]
    versions = [v for v in versions if v[0] < 100]  # drop Unity/.NET versions like 6000.x / 8.0
    return max(versions) if versions else None


PINNED_VERSION_RE = re.compile(r'^v?(\d+)\.(\d+)(?:\.(\d+))?$')


def _pinned_version(entry):
    """`pinnedVersion` ("vX.Y.Z") on a catalog plugins[] entry, or None."""
    m = PINNED_VERSION_RE.match(entry.get('pinnedVersion') or '')
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def check_freshness():
    """Upstream tags for catalog libraries/plugins vs pinned versions.

    catalog.json libraries carry an `upstream` ("owner/repo") field; their
    documented version is parsed from SKILL.md files. plugins[] entries take
    part only when they have `upstream` and pin via `pinnedVersion`
    (falling back to the SKILL.md scan when absent). Libraries without
    `upstream` (Unity-internal packages) are counted as unchecked.
    """
    cat = json.load(open(os.path.join(ROOT, 'catalog.json')))
    rows = []
    entries = [(e, True) for e in cat.get('libraries', [])]
    entries += [(e, False) for e in cat.get('plugins', []) if e.get('upstream')]
    for entry, is_lib in entries:
        lib_id = entry.get('id', '?')
        repo = entry.get('upstream')
        if not repo:
            rows.append((lib_id, 'NONE', None, None, None))
            continue
        latest, err = _latest_tag('https://github.com/' + repo)
        if err or latest is None:
            rows.append((lib_id, 'SKIP', f'{repo}: {err or "no semver tags"}', None, None))
            continue
        documented = _pinned_version(entry)
        if documented is None:
            sdir = os.path.join(ROOT, entry.get('pluginPath', ''), 'skills')
            explicit, heuristic = [], []
            for dirpath, _, files in os.walk(sdir) if os.path.isdir(sdir) else []:
                for f in sorted(files):
                    if f != 'SKILL.md':
                        continue
                    text = open(os.path.join(dirpath, f), encoding='utf8').read()
                    m = UPSTREAM_VERSION_RE.search(text)
                    if m:
                        explicit.append((int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)))
                    else:
                        v = _documented_version(text)
                        if v is not None:
                            heuristic.append(v)
            # explicit upstream-version markers win over per-file number heuristics;
            # without them the max heuristic is at least deterministic across files.
            if explicit:
                documented = max(explicit)
            elif heuristic:
                documented = max(heuristic)
        if documented is None:
            rows.append((lib_id, 'INFO', 'no version pinned', latest, None))
        elif documented >= latest:
            rows.append((lib_id, 'OK', None, latest, documented))
        else:
            delta = next(i for i in range(3) if latest[i] != documented[i])
            rows.append((lib_id, 'OUTDATED', f'severity:{("major", "minor", "patch")[delta]}', latest, documented))
    return rows


CLAIM_RE = re.compile(
    r'запрещ|нельзя|не использ|всегда|никогда|обязан|не заявля|не допуска|'
    r'только |must not|never |always |forbidden|do not|don\'t|anti-?pattern',
    re.I)


def collect_claims():
    """Extract imperative rules from all shipped docs for semantic contradiction review."""
    claims = []
    for dirpath, dirnames, files in os.walk(PLUGINS):
        dirnames[:] = [x for x in dirnames if not x.startswith('.')]
        for f in files:
            if not f.endswith('.md'):
                continue
            path = os.path.join(dirpath, f)
            for i, line in enumerate(open(path, encoding='utf8'), 1):
                text = line.strip().lstrip('-*#> ')
                if text and CLAIM_RE.search(text) and len(text) < 400:
                    claims.append({'file': rel(path), 'line': i, 'text': text})
    return claims


def _repo_claims_path(path):
    candidate = path if os.path.isabs(path) else os.path.join(ROOT, path)
    resolved = os.path.realpath(candidate)
    root = os.path.realpath(ROOT)
    try:
        inside = os.path.commonpath([resolved, root]) == root
    except ValueError:
        inside = False
    if not inside:
        raise ValueError(f'{path}: path must be inside repository')
    return resolved


def read_claims_export(path):
    """Read a plain `file:line: text` export of the claims command."""
    rows = []
    try:
        with open(_repo_claims_path(path), encoding='utf-8-sig') as f:
            lines = f.readlines()
    except OSError as e:
        raise ValueError(f'{path}: {e.strerror or e}')
    for i, line in enumerate(lines, 1):
        line = line.rstrip('\r\n')
        if not line.strip():
            continue
        parts = line.split(':', 2)
        if len(parts) != 3 or not parts[1].isdigit():
            raise ValueError(f'{path}:{i}: expected `file:line: text`')
        rows.append({'file': parts[0], 'line': int(parts[1]),
                     'text': parts[2].lstrip(' ')})
    return rows


def _claim_index(rows):
    counts = Counter((r['file'], r['text']) for r in rows)
    lines = {}
    for r in rows:
        lines.setdefault((r['file'], r['text']), []).append(r['line'])
    return counts, lines


def _pair_rows(pairs, counts, lines, label):
    out = []
    for pair in sorted(pairs):
        nums = ','.join(str(x) for x in lines[pair])
        out.append(f'- {pair[0]}: {pair[1]} [{label} x{counts[pair]} lines {nums}]')
    return out


def _count_change_rows(pairs, base_counts, current_counts, base_lines, current_lines):
    out = []
    for pair in sorted(pairs):
        b_nums = ','.join(str(x) for x in base_lines[pair])
        c_nums = ','.join(str(x) for x in current_lines[pair])
        out.append(f'- {pair[0]}: {pair[1]} '
                   f'[base x{base_counts[pair]} lines {b_nums} -> '
                   f'current x{current_counts[pair]} lines {c_nums}]')
    return out


def format_claims_diff(base_rows, current_rows):
    """Human report of an exact (file, text) claims diff.

    Line numbers are report-only: matching ignores them because they drift after
    any edit. The mechanical FAIL status means "review needed": exact losses or
    increased duplicates may still be intentional moves/reformulations.
    """
    base_counts, base_lines = _claim_index(base_rows)
    current_counts, current_lines = _claim_index(current_rows)
    lost = set(base_counts) - set(current_counts)
    new = set(current_counts) - set(base_counts)
    common = set(base_counts) & set(current_counts)
    duplicated = {p: current_counts[p] - base_counts[p] for p in common
                  if current_counts[p] > base_counts[p]}
    deduplicated = {p: base_counts[p] - current_counts[p] for p in common
                    if base_counts[p] > current_counts[p]}

    def totals(counts):
        return (sum(counts.values()), len(counts),
                sum(n - 1 for n in counts.values() if n > 1))

    b_rows, b_unique, b_dups = totals(base_counts)
    c_rows, c_unique, c_dups = totals(current_counts)
    lost_rows = sum(base_counts[p] for p in lost)
    new_rows = sum(current_counts[p] for p in new)
    dup_rows = sum(duplicated.values())
    dedup_rows = sum(deduplicated.values())
    failed = bool(lost or duplicated)
    lines = [
        f'claims-diff: {"FAIL" if failed else "PASS"} — '
        f'lost {len(lost)} pairs ({lost_rows} rows), '
        f'new {len(new)} pairs ({new_rows} rows), '
        f'duplicated {len(duplicated)} pairs ({dup_rows} extra rows), '
        f'deduplicated {len(deduplicated)} pairs ({dedup_rows} removed rows)',
        f'base: {b_rows} rows, {b_unique} unique pairs, {b_dups} duplicate rows',
        f'current: {c_rows} rows, {c_unique} unique pairs, {c_dups} duplicate rows',
        f'common: {len(common)} pairs',
        '',
        f'LOST pairs ({len(lost)}):',
    ]
    lines += _pair_rows(lost, base_counts, base_lines, 'base') or ['- none']
    lines += ['', f'NEW pairs ({len(new)}):']
    lines += _pair_rows(new, current_counts, current_lines, 'current') or ['- none']
    if duplicated:
        lines += ['', f'DUPLICATED pairs ({len(duplicated)}):']
        lines += _count_change_rows(duplicated, base_counts, current_counts,
                                    base_lines, current_lines)
    if deduplicated:
        lines += ['', f'DEDUPLICATED pairs ({len(deduplicated)}):']
        lines += _count_change_rows(deduplicated, base_counts, current_counts,
                                    base_lines, current_lines)
    return '\n'.join(lines), failed


def run_claims_diff(base_path, current_path=None):
    """Compare a base claims export with another export or the live tree."""
    base_rows = read_claims_export(base_path)
    current_rows = (read_claims_export(current_path) if current_path
                    else collect_claims())
    return format_claims_diff(base_rows, current_rows)


def fmt_version(v):
    return '.'.join(map(str, v)) if v else '?'


DESC_WARN_LIMIT = 500


def check_descriptions():
    """WARN for skill/agent `description` over the soft budget; not an error —
    upstream-synced plugins (ide-rider, lib-mirror) may regrow past it."""
    warnings = []
    for d in plugin_dirs():
        pdir = os.path.join(PLUGINS, d)
        sdir = os.path.join(pdir, 'skills')
        if os.path.isdir(sdir):
            for s in sorted(os.listdir(sdir)):
                sf = os.path.join(sdir, s, 'SKILL.md')
                if os.path.isfile(sf):
                    n = len(description_of(sf))
                    if n > DESC_WARN_LIMIT:
                        warnings.append(f'{rel(sf)}: description {n} chars > {DESC_WARN_LIMIT}')
        adir = os.path.join(pdir, 'agents')
        if os.path.isdir(adir):
            for f in sorted(os.listdir(adir)):
                p = os.path.join(adir, f)
                if f.endswith('.md') and os.path.isfile(p):
                    n = len(description_of(p))
                    if n > DESC_WARN_LIMIT:
                        warnings.append(f'{rel(p)}: description {n} chars > {DESC_WARN_LIMIT}')
    return warnings


def run_validate():
    e1, w1 = check_meta()
    return {'errors': e1 + check_structure(),
            'warnings': w1 + check_descriptions()}


def run_freshness():
    rows = check_freshness()
    outdated = [r for r in rows if r[1] == 'OUTDATED']
    info = [r for r in rows if r[1] in ('INFO', 'SKIP')]
    lines = [f'{d}: documented {fmt_version(doc)} -> latest {fmt_version(lat)} ({note})'
             for d, _, note, lat, doc in outdated]
    for d, st, note, lat, doc in info:
        lines.append(f'{d}: {note}')
    ok = len([r for r in rows if r[1] == 'OK'])
    unchecked = len([r for r in rows if r[1] == 'NONE'])
    lines.append(f'-- {ok} libs up to date, {len(outdated)} outdated, {unchecked} unchecked (no upstream)')
    return '\n'.join(lines)


def main(argv):
    what = argv[1] if len(argv) > 1 else 'all'
    if what in ('all', 'validate'):
        rep = run_validate()
        for e in rep['errors']:
            print('ERROR ' + e)
        for w in rep['warnings']:
            print('WARN  ' + w)
        print(f'validate: {len(rep["errors"])} errors, {len(rep["warnings"])} warnings')
    if what in ('all', 'meta'):
        e, w = check_meta()
        for x in e:
            print('ERROR ' + x)
        for x in w:
            print('WARN  ' + x)
    if what in ('all', 'freshness'):
        print(run_freshness())
    if what in ('all', 'claims'):
        for c in collect_claims():
            print(f'{c["file"]}:{c["line"]}: {c["text"]}')
    if what == 'claims-diff':
        if len(argv) not in (3, 4):
            print('usage: python3 scripts/audit.py claims-diff <base-export> [current-export]',
                  file=sys.stderr)
            return 1
        try:
            report, failed = run_claims_diff(argv[2], argv[3] if len(argv) == 4 else None)
        except ValueError as e:
            print('ERROR ' + str(e), file=sys.stderr)
            return 1
        print(report)
        return 1 if failed else 0
    if what == 'budget':
        print(check_budget())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
