#!/usr/bin/env python3
"""process-contracts: реестр контрактов документов + проверка ссылок.

Модель: правило живёт один раз в файле-определителе под стабильным именем;
производные документы ссылаются на имя, а не пересказывают текст. Чекер
извлекает имена из определителей (sources.marker, группа 1 = имя), собирает
ссылки из производных (references.pattern, группа 1 = имя) и сообщает:
битые ссылки, производные файлы без единой ссылки (requireRef), дубли имён,
пропавшие файлы-определители. Не проверяет семантику — пересказ без ссылки
невидим для чекера; конвенцию держит агент (см. SKILL/rules).

Конфиг проекта: .devin/docs-contracts.json
{
  "sources":    {"files": ["Docs/TDD/decisions.md"],
                 "marker": "\\\\*\\\\*([\\\\w.-]+)\\\\*\\\\*"},
  "references": {"pattern": "contract:([\\\\w](?:[\\\\w.-]*[\\\\w])?)"},
  "derived":    ["Docs/Plan-*.md",
                 {"glob": "Docs/tasks/**/checklist.md", "requireRef": true}],
  "unreferenced": "info",
  "editWarn":     {"sources": true, "derived": true}
}
Без конфига всё — тихий no-op.

CLI:
  contracts-check.py check [--root DIR] [--staged]   отчёт; exit 1 при находках
  contracts-check.py names [--root DIR]              реестр имён
Бэкенды хуков (stdin — JSON-payload Devin, всегда exit 0):
  contracts-check.py hook-pretool  [--root DIR] [--warn]
      git commit → staged-контент индекса (worktree при -a/--all, для
      pathspec'ов `git commit <paths>` и для pathspec'ов git add из той
      же команды); git add → worktree.
      --warn: {"decision":"approve","reason":...} + exit 0;
      без --warn: {"decision":"block","reason":...} + exit 0
      (block — полем decision, как у commit-guard process-verify).
  contracts-check.py hook-posttool [--root DIR]
      additionalContext при правке определителя или производного файла.
"""

import glob as globmod
import json
import os
import re
import shlex
import subprocess
import sys

CONFIG_REL = os.path.join('.devin', 'docs-contracts.json')
DEFAULT_MARKER = r'\*\*([\w.-]+)\*\*'
DEFAULT_REF_PATTERN = r'contract:([\w](?:[\w.-]*[\w])?)'


def norm(p):
    p = p.replace('\\', '/')
    while p.startswith('./'):
        p = p[2:]
    return p


def _resolve(root, rel):
    if os.path.isabs(rel):
        return rel
    return os.path.join(root, *rel.split('/'))


def under_root(root, path):
    """True, если path резолвится внутри root (защита от ../ и абсолютных путей)."""
    try:
        abs_path = path if os.path.isabs(path) else os.path.join(root, path)
        abs_path = os.path.abspath(abs_path)
        return os.path.commonpath([abs_path, os.path.abspath(root)]) == os.path.abspath(root)
    except Exception:
        return False


def _as_bool(v):
    if isinstance(v, bool):
        return v
    return str(v).lower() in ('true', '1', 'yes')


def load_config(root):
    path = os.path.join(root, CONFIG_REL)
    try:
        with open(path, encoding='utf8') as f:
            cfg = json.load(f)
    except Exception:
        return None
    return cfg if isinstance(cfg, dict) else None


def glob_pattern(pat):
    """fnmatch-глоб с поддержкой `**` -> строка regex для re.fullmatch."""
    out, i, n = '', 0, len(pat)
    while i < n:
        c = pat[i]
        if c == '*':
            if pat[i:i + 2] == '**':
                i += 2
                if i < n and pat[i] == '/':
                    i += 1
                    out += '(?:[^/]+/)*'
                else:
                    out += '.*'
            else:
                out += '[^/]*'
                i += 1
        elif c == '?':
            out += '[^/]'
            i += 1
        elif c == '[':
            j = i + 1
            if j < n and pat[j] in '!^':
                j += 1
            if j < n and pat[j] == ']':
                j += 1
            while j < n and pat[j] != ']':
                j += 1
            if j >= n:
                out += re.escape(c)
                i += 1
            else:
                cls = pat[i + 1:j]
                if cls.startswith('!'):
                    cls = '^' + cls[1:]
                out += '[' + cls + ']'
                i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return out


def derived_entries(cfg):
    derived = cfg.get('derived')
    if not isinstance(derived, list):
        return []
    out = []
    for d in derived:
        if isinstance(d, str):
            out.append((d, False))
        elif isinstance(d, dict) and isinstance(d.get('glob'), str):
            out.append((d['glob'], _as_bool(d.get('requireRef'))))
    return out


def source_files(cfg):
    src = cfg.get('sources')
    files = src.get('files') if isinstance(src, dict) else None
    if not isinstance(files, list):
        return []
    return [norm(p) for p in files if isinstance(p, str)]


def scope_res(cfg):
    """Имена файлов-определителей + regex'ы производных глобов."""
    return source_files(cfg), [glob_pattern(norm(g)) for g, _ in derived_entries(cfg)]


def in_scope(cfg, rel):
    rel = norm(rel)
    if rel.startswith('..') or os.path.isabs(rel):
        return False
    if rel == norm(CONFIG_REL):
        return True
    srcs, pats = scope_res(cfg)
    if rel in srcs:
        return True
    return any(re.fullmatch(p, rel) for p in pats)


def read_file(root, rel, staged, force_worktree=False):
    if not under_root(root, rel):
        return None
    if staged and not force_worktree:
        try:
            out = subprocess.run(['git', 'show', ':' + rel], cwd=root,
                                 capture_output=True, timeout=10)
            if out.returncode == 0:
                return out.stdout.decode('utf8', 'replace')
        except Exception:
            pass
    try:
        with open(_resolve(root, rel), encoding='utf8') as f:
            return f.read()
    except OSError:
        return None


def expand(root, pat):
    base = _resolve(root, norm(pat))
    return sorted({norm(os.path.relpath(f, root))
                   for f in globmod.glob(base, recursive=True)
                   if os.path.isfile(f) and under_root(root, f)})


def build_registry(cfg, root, staged, wt_files=()):
    src = cfg.get('sources')
    if src is not None and not isinstance(src, dict):
        return {}, ['invalid sources: must be an object']
    if isinstance(src, dict):
        files = src.get('files')
        if files is not None and not isinstance(files, list):
            return {}, ['invalid sources.files: must be a list']
    marker_pat = src.get('marker') if isinstance(src, dict) else None
    try:
        marker = re.compile(marker_pat or DEFAULT_MARKER)
    except re.error as e:
        return {}, [f'invalid sources.marker regex: {e}']
    reg, errors = {}, []
    for rel in source_files(cfg):
        if not under_root(root, rel):
            errors.append(f'source file outside root: {rel}')
            continue
        text = read_file(root, rel, staged, rel in wt_files)
        if text is None:
            errors.append(f'source file missing: {rel}')
            continue
        for m in marker.finditer(text):
            if not m.groups():
                errors.append('sources.marker has no capture group (group 1 = contract name)')
                break
            name = m.group(1)
            if not name:
                continue
            if name in reg:
                errors.append(f'duplicate contract {name!r}: {reg[name]} + {rel}')
            else:
                reg[name] = rel
    return reg, errors


def run_checks(cfg, root, staged=False, wt_files=()):
    """(registry, findings, infos): findings ломают проверку, infos — FYI."""
    findings, infos = [], []
    reg, errs = build_registry(cfg, root, staged, wt_files)
    findings += errs
    derived = cfg.get('derived')
    if derived is not None and not isinstance(derived, list):
        findings.append('invalid derived: must be a list of globs')
    ref_cfg = cfg.get('references')
    ref_pat = ref_cfg.get('pattern') if isinstance(ref_cfg, dict) else None
    try:
        refpat = re.compile(ref_pat or DEFAULT_REF_PATTERN)
    except re.error as e:
        findings.append(f'invalid references.pattern regex: {e}')
        return reg, findings, infos
    referenced = set()
    seen = {}
    for g, req in derived_entries(cfg):
        for rel in expand(root, g):
            seen[rel] = seen.get(rel, False) or req
    for rel in sorted(seen):
        text = read_file(root, rel, staged, rel in wt_files)
        if text is None:
            continue
        refs = []
        for m in refpat.finditer(text):
            if not m.groups():
                findings.append('references.pattern has no capture group (group 1 = contract name)')
                break
            if m.group(1):
                refs.append(m.group(1))
        referenced.update(refs)
        for name in sorted(set(refs) - set(reg)):
            findings.append(f'{rel}: unresolved reference {name!r}')
        if seen[rel] and not refs:
            findings.append(f'{rel}: requireRef — ни одной ссылки на контракт')
    unused = sorted(set(reg) - referenced)
    mode = cfg.get('unreferenced', 'info')
    if mode not in ('off', 'info', 'warn'):
        findings.append(f'invalid unreferenced mode: {mode!r}')
        mode = 'info'
    if unused and mode != 'off':
        shown = ', '.join(unused[:8]) + (', …' if len(unused) > 8 else '')
        line = f'{len(unused)} contracts unreferenced: {shown}'
        (findings if mode == 'warn' else infos).append(line)
    return reg, findings, infos


# --- git command analysis -------------------------------------------------

_GIT_ARG = r'(?:"[^"]*"|\'[^\']*\'|\S+)'
GIT_SUB_RE = re.compile(
    r'\bgit\s+'
    r'(?:-(?:C|c)\s+' + _GIT_ARG + r'\s+'
    r'|--(?:git-dir|work-tree|exec-path|namespace)=' + _GIT_ARG + r'\s+'
    r'|--(?:git-dir|work-tree|exec-path|namespace)\s+' + _GIT_ARG + r'\s+'
    r'|-[^\s|;&]+\s+)*'
    r'([a-z][a-z-]*)')


def git_subcommands(cmd):
    """Первые не-флаговые токены после каждого вызова git в команде."""
    return {m.group(1) for m in GIT_SUB_RE.finditer(cmd)}


def _split_tokens(cmd):
    """shlex-токены с выделением shell-операторов `&& | ; ( ) > <` в свои
    токены (`a.md;` -> `a.md` + `;`). Фолбэк на обычный split."""
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars='();<>|&')
        lex.whitespace_split = True
        return list(lex)
    except (AttributeError, TypeError):
        return shlex.split(cmd)


def has_dash_all(cmd):
    try:
        toks = _split_tokens(cmd)
    except ValueError:
        toks = cmd.split()
    for t in toks:
        if t == '--all':
            return True
        if t.startswith('-') and not t.startswith('--') and 'a' in t[1:]:
            return True
    return False


def git_lines(root, args):
    try:
        out = subprocess.run(['git'] + args, cwd=root,
                             capture_output=True, text=True, timeout=10)
        return [p for p in out.stdout.splitlines() if p.strip()]
    except Exception:
        return []


_GIT_OPT_ARG = {'-C', '-c', '--git-dir', '--work-tree', '--exec-path', '--namespace'}
_SHELL_OPS = ('&&', '||', '|', ';', '(', ')', '>', '>>', '<')


def add_pathspecs(cmd):
    """Аргументы-pathspec после `git add`; None — 'всё/непонятно'.

    Парсит токены стейт-машиной: pathspec собирается только из реального
    `git <опции> add ...`, а не из любого токена `add` в команде.
    """
    try:
        toks = _split_tokens(cmd)
    except ValueError:
        return None
    specs = []
    i, n = 0, len(toks)
    while i < n:
        if toks[i] != 'git':
            i += 1
            continue
        i += 1
        while i < n and toks[i].startswith('-'):
            i += 2 if toks[i] in _GIT_OPT_ARG else 1
        if i < n and toks[i] == 'add':
            i += 1
            add_specs = []
            while i < n and toks[i] not in _SHELL_OPS:
                t = toks[i]
                if t == '--':
                    i += 1
                    continue
                if t.startswith('-'):
                    if t in ('-A', '--all', '-u', '--update'):
                        return None
                    i += 1
                    continue
                if t in ('.', './'):
                    return None
                add_specs.append(t)
                i += 1
            if not add_specs:
                return None
            specs.extend(add_specs)
            continue
        i += 1
    return specs


# флаги `git commit`, забирающие следующий токен как значение
_COMMIT_VALUE_FLAGS = {
    '-m', '--message', '-F', '--file', '--author', '--date', '-t',
    '--template', '-c', '-C', '--reuse-message', '--reedit-message',
    '--fixup', '--squash', '--cleanup', '--pathspec-from-file',
    '--trailer',
}


def commit_pathspecs(cmd):
    """Pathspec-аргументы `git commit` (коммитится worktree-версия этих
    путей, остальной индекс не входит в коммит). None — разбора нет,
    список (возможно пустой) — иначе."""
    try:
        toks = _split_tokens(cmd)
    except ValueError:
        return None
    specs = []
    seen = False
    i, n = 0, len(toks)
    while i < n:
        if toks[i] != 'git':
            i += 1
            continue
        i += 1
        while i < n and toks[i].startswith('-'):
            i += 2 if toks[i] in _GIT_OPT_ARG else 1
        if i >= n or toks[i] != 'commit':
            i += 1
            continue
        seen = True
        i += 1
        after_dd = False
        while i < n and toks[i] not in _SHELL_OPS:
            t = toks[i]
            if not after_dd and t == '--':
                after_dd = True
            elif not after_dd and t.startswith('-'):
                i += 2 if t in _COMMIT_VALUE_FLAGS else 1
                continue
            else:
                specs.append(t)
            i += 1
    return specs if seen else None


def staged_set(root):
    return {norm(p) for p in git_lines(root, ['diff', '--cached', '--name-only'])}


def relevant_paths(root, cmd):
    """(paths, wt_files): файлы в индексе/коммите + файлы, которые этот
    `git add` возьмёт из worktree. paths=None — скоуп определить не удалось."""
    subs = git_subcommands(cmd)
    paths = set(staged_set(root))
    wt_files = set()
    if 'commit' in subs and has_dash_all(cmd):
        paths.update(norm(p) for p in git_lines(root, ['diff', '--name-only']))
    if 'commit' in subs:
        # `git commit <paths>` коммитит worktree-версию указанных путей,
        # остальной staged-индекс в коммит не входит
        cspecs = commit_pathspecs(cmd)
        if cspecs:
            for spec in cspecs:
                hits = [norm(h) for h in
                        git_lines(root, ['ls-files', '--', spec]) if h.strip()]
                expanded = set(hits) if hits else {norm(spec)}
                paths.update(expanded)
                wt_files.update(expanded)
    if 'add' in subs:
        specs = add_pathspecs(cmd)
        if specs is None:
            return None, wt_files
        for spec in specs:
            hits = [l[4:].strip().strip("'\"")
                    for l in git_lines(root, ['add', '--dry-run', '--', spec])
                    if l.startswith('add ')]
            if hits:
                expanded = {norm(h) for h in hits}
                paths.update(expanded)
                wt_files.update(expanded)
            else:
                paths.add(norm(spec))
    return paths, wt_files


# --- hook backends --------------------------------------------------------

def emit_ctx(text):
    print(json.dumps({'hookSpecificOutput': {'additionalContext': text}},
                     ensure_ascii=False))


def hook_pretool(root, warn):
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (payload.get('tool_input') or {}).get('command') or ''
    if not isinstance(cmd, str):
        return 0
    subs = git_subcommands(cmd) if 'git' in cmd else set()
    if not subs & {'commit', 'add'}:
        return 0
    cfg = load_config(root)
    if not cfg:
        return 0
    relevant, wt_files = relevant_paths(root, cmd)
    if relevant is not None and not any(in_scope(cfg, p) for p in relevant):
        return 0
    staged = ('commit' in subs and not has_dash_all(cmd)
              and not commit_pathspecs(cmd))
    _, findings, _ = run_checks(cfg, root, staged=staged, wt_files=wt_files)
    if not findings:
        return 0
    reason = 'docs-contracts:\n' + '\n'.join('- ' + f for f in findings[:20])
    print(json.dumps({'decision': 'approve' if warn else 'block',
                      'reason': reason}, ensure_ascii=False))
    # block выражается полем decision в JSON — как у commit-guard
    # process-verify; ненулевой exit не используется
    return 0


def hook_posttool(root):
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    fp = (payload.get('tool_input') or {}).get('file_path') or ''
    if not isinstance(fp, str) or not fp:
        return 0
    cfg = load_config(root)
    if not cfg:
        return 0
    rel = norm(os.path.relpath(fp, root)) if os.path.isabs(fp) else norm(fp)
    if rel.startswith('..') or not under_root(root, rel):
        return 0
    ew = cfg.get('editWarn')
    ew = ew if isinstance(ew, dict) else {}
    if rel in source_files(cfg):
        if _as_bool(ew.get('sources', True)):
            emit_ctx(
                f'{rel} — файл-определитель контрактов. Имена стабильны: '
                'переименование/удаление имени ломает `contract:`-ссылки в '
                'производных. После правки — прогон contracts-check.py check.')
        return 0
    if _as_bool(ew.get('derived', True)):
        pats = [glob_pattern(norm(g)) for g, _ in derived_entries(cfg)]
        if any(re.fullmatch(p, rel) for p in pats):
            emit_ctx(
                f'{rel} — производный документ контрактов. Правило из '
                'определителя ссылать по имени (`contract:Имя`), не '
                'пересказывать текстом — иначе чекер на коммите не видит дрейф.')
    return 0


# --- CLI ------------------------------------------------------------------

def main(argv):
    mode = argv[1] if len(argv) > 1 else 'check'
    rest = argv[2:]
    warn = '--warn' in rest
    staged = '--staged' in rest
    root = os.environ.get('DEVIN_PROJECT_DIR') or os.getcwd()
    if '--root' in rest:
        idx = rest.index('--root')
        if idx + 1 >= len(rest):
            print('ERROR --root требует значение', file=sys.stderr)
            return 2
        root = rest[idx + 1]
    root = os.path.abspath(root)

    if mode == 'hook-pretool':
        return hook_pretool(root, warn)
    if mode == 'hook-posttool':
        return hook_posttool(root)
    if mode not in ('check', 'names'):
        print(f'ERROR unknown mode {mode!r}; usage: check|names|hook-pretool|hook-posttool',
              file=sys.stderr)
        return 2

    cfg = load_config(root)
    if cfg is None:
        print(f'no config: {os.path.join(root, CONFIG_REL)}')
        return 0
    reg, findings, infos = run_checks(cfg, root, staged=staged)
    if mode == 'names':
        for n, src in sorted(reg.items()):
            print(f'{n}\t{src}')
        return 0
    print(f'contracts: {len(reg)} names in {", ".join(source_files(cfg))}')
    for f in findings:
        print('ERROR ' + f)
    for i in infos:
        print('INFO  ' + i)
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
