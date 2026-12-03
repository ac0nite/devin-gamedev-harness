#!/usr/bin/env python3
"""Read-only code-navigation CLI over local index backends.

Single entry point for the tools-codenav plugin: the skill calls only this
wrapper; backend binaries are never invoked directly. Every query takes an
explicit --project (absolute path); cwd inference is forbidden.

Backends (auto-detected, deterministic priority):
  Roslyn/MSBuild tier: graphify-csharp -> roslyn-nav -> code-index
  tree-sitter tier:    code-cortex-mcp -> gortex

Operations are a fixed whitelist; anything else — including backend-native
destructive subcommands (change, delete_project, dotnet add/remove, ...) —
is rejected before exec.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

PROBE_TIMEOUT = 5
RUN_TIMEOUT_DEFAULT = 180

# Backend-native destructive surface, rejected before any exec even if it
# arrives as an operation name.
DENIED_OPS = {
    'change', 'edit', 'write', 'delete', 'delete_project', 'delete-file',
    'manage_adr', 'remove', 'update', 'scaffold', 'add', 'apply', 'rename',
    'move', 'inline', 'fix_all', 'install', 'init', 'uninstall', 'track',
    'untrack', 'reindex', 'clean', 'stop', 'refresh', 'export', 'watch',
}

OPS = ('overview', 'symbol', 'usages', 'callers', 'calls', 'chain',
       'blast', 'signature', 'source', 'detect')


class NavError(Exception):
    pass


class Unsupported(NavError):
    pass


def emit_error(kind, message, pretty=False, code=2):
    out = {'ok': False, 'error': {'kind': kind, 'message': str(message)}}
    print(json.dumps(out, ensure_ascii=False,
                     indent=2 if pretty else None))
    return code


def run(argv, timeout, cwd=None):
    try:
        p = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        raise NavError(f'binary not found: {argv[0]}')
    except subprocess.TimeoutExpired:
        raise NavError(f'timeout {timeout}s: {" ".join(argv[:3])}')


def find_sln(project, explicit=None):
    if explicit:
        path = explicit if os.path.isabs(explicit) else os.path.join(project, explicit)
        if not os.path.isfile(path):
            raise NavError(f'--sln not a file: {path}')
        return os.path.abspath(path)
    candidates = []
    roots = [project]
    unity = os.path.join(project, 'UnityProject')
    if os.path.isdir(unity):
        roots.append(unity)
    for root in roots:
        try:
            for name in sorted(os.listdir(root)):
                if name.endswith(('.sln', '.slnx')) and not name.startswith('.'):
                    candidates.append(os.path.join(root, name))
        except OSError:
            pass
    if not candidates:
        raise NavError(
            f'no .sln/.slnx in {project} (or UnityProject/); generate one in '
            'the Unity Editor or pass --sln')
    # Unity-generated solutions embed *.Player.csproj duplicates whose
    # display names collide — Roslyn-based backends reject them ("two
    # projects named ..."). A filtered copy without .Player.csproj
    # references (see codenav-setup) wins when present.
    def player_refs(p):
        try:
            with open(p, encoding='utf8', errors='replace') as f:
                return '.Player.csproj' in f.read()
        except OSError:
            return False

    # prefer a solution without .Player.csproj duplicates, then one named
    # after the directory, then shortest path
    def score(p):
        base = os.path.splitext(os.path.basename(p))[0].lower()
        return (1 if player_refs(p) else 0,
                0 if base == os.path.basename(os.path.dirname(p)).lower()
                else 1, len(p))
    return min(candidates, key=score)


def find_index_dir(project, sln):
    for d in (os.path.dirname(sln), project,
              os.path.join(project, 'UnityProject')):
        cand = os.path.join(d, '.code-index')
        if os.path.isfile(os.path.join(cand, 'code-index.meta.json')):
            return cand
    raise NavError(
        'code-index artifact not found: expected .code-index/ next to the '
        f'.sln under {project}; build it first: code-index build <sln> '
        '--out <dir>/.code-index')


def json_symbol_candidates(text, names=('name', 'label', 'displayName',
                                         'display_name')):
    """Candidate {id, name...} nodes from a backend JSON payload."""
    try:
        data = json.loads(text)
    except ValueError:
        return []
    hits = []

    def walk(node):
        if isinstance(node, dict):
            if node.get('id') and any(k in node for k in names):
                hits.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return hits


def pick_symbol_id(hits, symbol):
    """Best id for `symbol`: exact/leaf-name match first, else first hit."""
    if not hits:
        return None
    leaf = symbol.split('.')[-1]
    for h in hits:
        label = str(h.get('name') or h.get('label')
                    or h.get('displayName') or h.get('display_name') or '')
        if label == symbol or label.split('.')[-1] == leaf:
            return h['id']
    return hits[0]['id']


def truncate_output(text, max_items, max_bytes):
    """Bound backend output. JSON: slice long result arrays, halving the
    limit until the payload fits max_bytes; keep metadata. Non-JSON: hard
    byte cap. Freshness/trust fields are scalars/small structures — kept."""
    stripped = text.strip()
    is_json = stripped[:1] in ('{', '[')
    if is_json:
        try:
            data = json.loads(stripped)
        except ValueError:
            is_json = False
        else:
            limit = max_items
            while True:
                note = {'truncated': False, 'arrays': {}}

                def slim(node, path='', lim=limit):
                    if isinstance(node, dict):
                        out = {}
                        for k, v in node.items():
                            if isinstance(v, list) and len(v) > lim:
                                out[k] = v[:lim]
                                note['arrays'][path + '/' + k] = {
                                    'shown': lim, 'total': len(v)}
                                note['truncated'] = True
                            else:
                                out[k] = slim(v, path + '/' + k)
                        return out
                    if isinstance(node, list):
                        if len(node) > lim:
                            note['arrays'][path or '/'] = {
                                'shown': lim, 'total': len(node)}
                            note['truncated'] = True
                        return [slim(v, path) for v in node[:lim]]
                    return node

                slimmed = slim(data)
                if note['truncated']:
                    trunc = dict(note['arrays'])
                    if isinstance(slimmed, dict):
                        slimmed.setdefault('_codenav', {})[
                            'truncation'] = trunc
                    else:
                        slimmed = {'_codenav': {'truncation': trunc},
                                   'items': slimmed}
                out = json.dumps(slimmed, ensure_ascii=False)
                if len(out.encode('utf8')) <= max_bytes or limit <= 1:
                    text = out if len(out.encode('utf8')) <= max_bytes else (
                        json.dumps(
                            {'_codenav': {
                                'truncated': True,
                                'reason': f'output exceeded {max_bytes} '
                                          'bytes'},
                             'preview': out[:max_bytes // 2]},
                            ensure_ascii=False))
                    break
                limit = max(1, limit // 2)
    if not is_json and len(text.encode('utf8')) > max_bytes:
        head = text.encode('utf8')[:max_bytes].decode('utf8', 'replace')
        text = head + f'\n... [codenav: output truncated at {max_bytes} bytes]'
    return text


class Backend:
    name = ''
    binaries = ()

    def installed(self):
        return any(shutil.which(b) for b in self.binaries)

    def binary(self):
        for b in self.binaries:
            path = shutil.which(b)
            if path:
                return path
        return None

    def live(self, project, timeout=PROBE_TIMEOUT):
        """Read-only probe: is there a usable live index right now?"""
        return self.installed()

    def available(self, ns):
        raise NotImplementedError

    def build(self, ns, op, pos, sln, index_dir):
        """Return list of argv lists to exec in order; last one's stdout is
        the answer. May run earlier commands for symbol resolution."""
        raise NotImplementedError


class GortexBackend(Backend):
    name = 'gortex'
    binaries = ('gortex',)

    def live(self, project, timeout=PROBE_TIMEOUT):
        if not self.installed():
            return False
        try:
            rc, out, _ = run([self.binary(), 'daemon', 'status',
                              '--format', 'json'], timeout)
        except NavError:
            return False
        if rc != 0:
            return False
        try:
            data = json.loads(out)
        except ValueError:
            return 'running' in out.lower() or 'pid' in out.lower()
        if isinstance(data, dict):
            return bool(data.get('running') or data.get('pid'))
        return 'running' in out.lower() or 'pid' in out.lower()

    def available(self, ns):
        if not self.installed():
            raise NavError('gortex binary not found (install: see '
                           '/tools-codenav:codenav-setup)')

    def _call(self, tool, args, ns):
        argv = [self.binary(), 'call', tool]
        for k, v in args.items():
            argv += ['--arg', f'{k}={v}']
        argv += ['--repo', ns.project, '--format', 'json']
        return argv

    def _resolve_id(self, ns, symbol):
        if '::' in symbol:
            return symbol
        rc, out, err = run(self._call('search_symbols',
                                      {'query': symbol}, ns),
                           ns.timeout)
        if rc != 0:
            raise NavError(f'gortex search_symbols failed: {err.strip()[:300]}')
        sid = pick_symbol_id(json_symbol_candidates(out), symbol)
        if not sid:
            raise NavError(f'gortex: symbol not found: {symbol}')
        return sid

    def build(self, ns, op, pos, sln, index_dir):
        if op == 'overview':
            return [[self.binary(), 'query', 'stats', '--repo', ns.project,
                     '--format', 'json']]
        if op == 'symbol':
            return [self._call('search_symbols', {'query': pos[0]}, ns)]
        if op == 'detect':
            return [[self.binary(), 'daemon', 'status', '--format', 'json']]
        table = {
            'usages': 'find_usages',
            'callers': 'get_callers',
            'calls': 'get_call_chain',
            'blast': 'get_dependents',
            'signature': 'get_symbol',
            'source': 'get_symbol_source',
        }
        if op == 'chain':
            raise Unsupported('gortex: call-path query between two symbols '
                              'is not exposed; use callers/calls')
        tool = table.get(op)
        if not tool:
            raise Unsupported(f'gortex: unsupported operation {op}')
        if op == 'blast' and getattr(ns, 'depth', None) is not None:
            raise Unsupported(
                'gortex blast: get_dependents has no depth parameter; '
                'omit --depth')
        sid = self._resolve_id(ns, pos[0])
        return [self._call(tool, {'id': sid}, ns)]


class CodeCortexBackend(Backend):
    name = 'code-cortex'
    binaries = ('code-cortex-mcp',)

    def live(self, project, timeout=PROBE_TIMEOUT):
        if not self.installed():
            return False
        try:
            rc, out, _ = run([self.binary(), 'cli', 'index_status',
                              '--project', project], timeout)
        except NavError:
            return False
        return rc == 0 and '"error"' not in out

    def available(self, ns):
        if not self.installed():
            raise NavError('code-cortex-mcp binary not found (install: see '
                           '/tools-codenav:codenav-setup)')

    def cli(self, tool, args, ns):
        argv = [self.binary(), 'cli', tool, '--project', ns.project]
        for k, v in args.items():
            argv += [f'--{k.replace("_", "-")}', str(v)]
        return argv

    def build(self, ns, op, pos, sln, index_dir):
        if op == 'overview':
            return [self.cli('get_architecture', {}, ns)]
        if op == 'symbol':
            return [self.cli('search_graph', {
                'name_pattern': '.*' + re.escape(pos[0]) + '.*',
                'limit': ns.limit}, ns)]
        if op == 'usages':
            return [self.cli('inspect_symbol', {
                'symbol': pos[0], 'callers_limit': ns.limit,
                'max_bytes': ns.max_bytes}, ns)]
        if op in ('callers', 'calls'):
            return [self.cli('trace_path', {
                'function_name': pos[0],
                'direction': 'inbound' if op == 'callers' else 'outbound',
                'depth': 1}, ns)]
        if op == 'chain':
            if len(pos) < 2:
                raise NavError('chain needs two symbols: <from> <to>')
            return [self.cli('trace_path', {
                'function_name': pos[1], 'from_function': pos[0],
                'direction': 'inbound', 'mode': 'calls',
                'depth': ns.depth or 4}, ns)]
        if op == 'signature':
            return [self.cli('inspect_symbol', {
                'symbol': pos[0], 'source_lines': 8,
                'callers_limit': 1, 'max_bytes': 8000}, ns)]
        if op == 'source':
            return [self.cli('get_code_snippet', {
                'qualified_name': pos[0], 'include_neighbors': True}, ns)]
        if op == 'blast':
            raise Unsupported('code-cortex: no transitive-callers query; '
                              'use callers or detect_changes on a diff')
        if op == 'detect':
            return [self.cli('index_status', {}, ns)]
        raise Unsupported(f'code-cortex: unsupported operation {op}')


class GraphifyCSharpBackend(Backend):
    name = 'graphify-csharp'
    binaries = ('graphify-csharp',)

    def _input_args(self, ns, sln):
        return ['--input', sln, '--root', ns.project]

    def available(self, ns):
        if not self.installed():
            raise NavError('graphify-csharp not found (install: see '
                           '/tools-codenav:codenav-setup; needs .NET 10 SDK)')
        find_sln(ns.project, ns.sln)

    def live(self, project, timeout=PROBE_TIMEOUT):
        # cold queries work without a watch session or prior export:
        # binary + a .sln under the project is a usable index
        if not self.installed():
            return False
        try:
            find_sln(project)
            return True
        except NavError:
            return False

    def _resolve_symbol_id(self, ns, sln, symbol):
        rc, out, err = run(
            [self.binary(), 'query', 'symbols', symbol, '--json']
            + self._input_args(ns, sln), ns.timeout)
        if rc != 0:
            raise NavError(f'graphify-csharp query symbols failed: '
                           f'{err.strip()[:300]}')
        try:
            data = json.loads(out)
        except ValueError:
            raise NavError('graphify-csharp: unparseable symbols response')
        items = []

        def walk(node):
            if isinstance(node, dict):
                if node.get('id') and any(
                        k in node for k in ('name', 'label', 'symbol')):
                    items.append(node)
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(data)
        if not items:
            raise NavError(f'graphify-csharp: symbol not found: {symbol}')
        leaf = symbol.split('.')[-1]
        for it in items:
            label = str(it.get('name') or it.get('label') or it.get('symbol'))
            if label == leaf or label.endswith('.' + leaf):
                return it['id']
        return items[0]['id']

    def build(self, ns, op, pos, sln, index_dir):
        tail = self._input_args(ns, sln) + ['--json']
        if op == 'overview':
            return [[self.binary(), 'query', 'usage-summary', '--kind',
                     'method', '--group-by', 'project,namespace'] + tail]
        if op == 'symbol':
            return [[self.binary(), 'query', 'symbols', pos[0]] + tail]
        if op == 'detect':
            return [[self.binary(), 'ps', '--json']]
        if op in ('usages', 'callers', 'signature'):
            sid = self._resolve_symbol_id(ns, sln, pos[0])
            verb = {'usages': 'usages', 'callers': 'callers',
                    'signature': 'signature'}[op]
            return [[self.binary(), 'query', verb, '--symbol', sid] + tail]
        for op_ in ('calls', 'chain', 'blast', 'source'):
            if op == op_:
                raise Unsupported(
                    f'graphify-csharp: {op} is not exposed by the pinned '
                    'CLI (verbs: symbols/signature/callers/usages/'
                    'hierarchy/arguments/usage-summary)')
        raise Unsupported(f'graphify-csharp: unsupported operation {op}')


class RoslynNavBackend(Backend):
    name = 'roslyn-nav'
    binaries = ('roslyn-nav',)

    def available(self, ns):
        if not self.installed():
            raise NavError('roslyn-nav not found (install: see '
                           '/tools-codenav:codenav-setup; clone + dotnet pack)')
        find_sln(ns.project, ns.sln)

    def _sln_arg(self, ns, sln):
        return ['--solution', sln]

    def build(self, ns, op, pos, sln, index_dir):
        sln_args = self._sln_arg(ns, sln)
        if op == 'overview':
            return [[self.binary(), 'get-namespace-structure'] + sln_args]
        if op == 'symbol':
            argv = [self.binary(), 'find-symbol', '--name', pos[0]] + sln_args
            if getattr(ns, 'kind', None):
                argv += ['--kind', ns.kind]
            return [argv]
        if op == 'usages':
            return [[self.binary(), 'find-usages', '--symbol', pos[0]]
                    + sln_args]
        if op == 'callers':
            return [[self.binary(), 'find-callers', '--symbol', pos[0]]
                    + sln_args]
        if op == 'signature':
            # "Class.Method" -> get-method; otherwise declaration info
            if '.' in pos[0]:
                cls, _, meth = pos[0].rpartition('.')
                return [[self.binary(), 'get-method', '--class', cls,
                         '--method', meth] + sln_args]
            return [[self.binary(), 'find-symbol', '--name', pos[0]]
                    + sln_args]
        if op == 'source':
            if '.' not in pos[0]:
                raise NavError('roslyn-nav source needs "Class.Method"; '
                               'got ' + pos[0])
            cls, _, meth = pos[0].rpartition('.')
            return [[self.binary(), 'get-method', '--class', cls,
                     '--method', meth] + sln_args]
        if op == 'detect':
            return [[self.binary(), '--version']]
        raise Unsupported(
            f'roslyn-nav: {op} is not exposed by the pinned CLI '
            '(navigation verbs only; dotnet * mutations are denied)')


class CodeIndexBackend(Backend):
    name = 'code-index'
    binaries = ('code-index',)

    def available(self, ns):
        if not self.installed():
            raise NavError('code-index not found (install: see '
                           '/tools-codenav:codenav-setup; clone + dotnet pack)')
        find_sln(ns.project, ns.sln)

    def live(self, project, timeout=PROBE_TIMEOUT):
        # queries read a pre-built artifact: binary + .sln + .code-index
        if not self.installed():
            return False
        try:
            find_index_dir(project, find_sln(project))
            return True
        except NavError:
            return False

    def _index_args(self, ns, sln, index_dir):
        if index_dir is None:
            index_dir = find_index_dir(ns.project, sln)
        return ['--index', index_dir]

    def build(self, ns, op, pos, sln, index_dir):
        idx = self._index_args(ns, sln, index_dir)
        if op == 'overview':
            return [[self.binary(), 'inspect', sln]]
        if op == 'symbol':
            return [[self.binary(), 'find-symbol', pos[0]] + idx
                    + ['--limit', str(ns.limit)]]
        if op == 'usages':
            return [[self.binary(), 'find-references', pos[0]] + idx
                    + ['--limit', str(ns.limit)]]
        if op == 'callers':
            return [[self.binary(), 'get-callers', pos[0]] + idx
                    + ['--kind', 'method', '--limit', str(ns.limit)]]
        if op == 'calls':
            return [[self.binary(), 'get-callees', pos[0]] + idx
                    + ['--kind', 'method', '--limit', str(ns.limit)]]
        if op == 'signature':
            return [[self.binary(), 'get-symbol', pos[0]] + idx]
        if op == 'source':
            raise Unsupported(
                'code-index source needs file+lines; use get-excerpt via '
                'the skill after get-symbol, or op "signature"')
        if op == 'detect':
            return [[self.binary(), 'find-symbol', '__codenav_probe__'] + idx
                    + ['--limit', '1']]
        raise Unsupported(
            f'code-index: {op} is not exposed by the pinned CLI '
            '(direct callers/callees only; no transitive chain)')


BACKENDS = {
    'gortex': GortexBackend,
    'code-cortex': CodeCortexBackend,
    'graphify-csharp': GraphifyCSharpBackend,
    'roslyn-nav': RoslynNavBackend,
    'code-index': CodeIndexBackend,
}
# deterministic auto-detect priority: Roslyn/MSBuild first, then tree-sitter
DETECT_ORDER = ['graphify-csharp', 'roslyn-nav', 'code-index',
                'code-cortex', 'gortex']
# every backend exposes live(): resident daemons probe their status,
# on-demand backends degrade to installed()+inputs checks


def detect(ns):
    rows = []
    for name in DETECT_ORDER:
        b = BACKENDS[name]()
        inst = b.installed()
        live = False
        err = ''
        if inst:
            try:
                b.available(ns)
                live = b.live(ns.project)
            except NavError as e:
                err = str(e)
        rows.append({'backend': name, 'installed': inst, 'live': live,
                     'error': err or None})
    return rows


def pick_backend(ns):
    if ns.backend:
        if ns.backend not in BACKENDS:
            raise NavError(f'unknown --backend {ns.backend!r}; known: '
                           + ', '.join(DETECT_ORDER))
        b = BACKENDS[ns.backend]()
        b.available(ns)
        return b
    rows = detect(ns)
    live = [r['backend'] for r in rows if r['live']]
    if not live:
        raise NavError('no live code index: ' + json.dumps(rows,
                       ensure_ascii=False))
    return BACKENDS[live[0]]()


def build_parser():
    p = argparse.ArgumentParser(
        description='Read-only code navigation over local index backends')
    p.add_argument('operation', choices=OPS,
                   help='whitelisted navigation operation')
    p.add_argument('args', nargs='*', help='operation arguments '
                   '(symbol names; chain takes <from> <to>)')
    p.add_argument('--project', required=True,
                   help='absolute path of the target project root')
    p.add_argument('--backend', choices=DETECT_ORDER,
                   help='force backend (default: auto-detect by priority)')
    p.add_argument('--sln', help='explicit .sln/.slnx path (default: '
                   'discover in project root / UnityProject/)')
    p.add_argument('--kind', help='symbol kind hint (roslyn-nav find-symbol)')
    p.add_argument('--depth', type=int, default=None,
                   help='chain traversal depth hint (code-cortex chain '
                   'only; unsupported elsewhere)')
    p.add_argument('--limit', type=int, default=25)
    p.add_argument('--timeout', type=float, default=RUN_TIMEOUT_DEFAULT)
    p.add_argument('--max-items', type=int, default=50,
                   help='per-array truncation limit in JSON replies')
    p.add_argument('--max-bytes', type=int, default=60000,
                   help='output byte cap')
    p.add_argument('--pretty', action='store_true')
    return p


def main():
    argv = sys.argv[1:]
    # destructive probe: reject known backend mutation verbs before argparse
    for tok in argv[:1]:
        if tok in DENIED_OPS:
            return emit_error(
                'destructive',
                f'operation {tok!r} is outside the read-only whitelist; '
                'codenav_cli.py never proxies backend mutations', 2)
    ns = build_parser().parse_args(argv)
    project = os.path.abspath(os.path.expanduser(ns.project))
    if not os.path.isdir(project):
        return emit_error('arguments',
                          f'--project is not a directory: {project}', 2)
    ns.project = project

    pos = ns.args
    need = {'symbol': 1, 'usages': 1, 'callers': 1, 'calls': 1,
            'blast': 1, 'signature': 1, 'source': 1, 'overview': 0}
    if ns.operation == 'chain':
        need['chain'] = 2
    want = need.get(ns.operation, 0)
    if len(pos) < want:
        return emit_error('arguments',
                          f'{ns.operation} needs {want} argument(s)', 2)
    if len(pos) > want:
        return emit_error('arguments',
                          f'{ns.operation} takes {want} argument(s), '
                          f'got {len(pos)}', 2)
    for a in pos:
        if a.startswith('-'):
            return emit_error('arguments',
                              f'argument {a!r} looks like a flag; symbol '
                              'names must not start with "-"', 2)

    if ns.operation == 'detect':
        print(json.dumps({'ok': True, 'backends': detect(ns)},
                         ensure_ascii=False, indent=2 if ns.pretty else None))
        return 0

    try:
        backend = pick_backend(ns)
        sln = index_dir = None
        # only resolve .sln for backends that need it
        if backend.name in ('graphify-csharp', 'roslyn-nav', 'code-index'):
            sln = find_sln(project, ns.sln)
            if backend.name == 'code-index':
                index_dir = find_index_dir(project, sln)
        steps = backend.build(ns, ns.operation, pos, sln, index_dir)
        last_rc = out = err = ''
        for step in steps:
            last_rc, out, err = run(step, ns.timeout)
            if last_rc != 0:
                raise NavError(
                    f'{backend.name} exited {last_rc}: '
                    f'{(err or out).strip()[:500]}')
        text = truncate_output(out, ns.max_items, ns.max_bytes)
        print(text)
        return 0
    except Unsupported as e:
        return emit_error('unsupported', e, ns.pretty, 3)
    except NavError as e:
        return emit_error('backend', e, ns.pretty, 3)
    except Exception as e:  # noqa: BLE001 - wrapper must never traceback
        return emit_error('internal', e, ns.pretty, 4)


if __name__ == '__main__':
    sys.exit(main())
