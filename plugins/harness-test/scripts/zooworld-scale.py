#!/usr/bin/env python3
"""Инфраструктура эксперимента codenav-scale на ZooWorld.

Одна точка входа для подготовки ground truth, режимов ACP, checker'а
correctness и compile-verifier'а. Скрипт сам по себе не запускает тестовую
сессию: это делает явная команда `run` (для T02/T03).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_ZOO_ROOT = Path(os.environ.get('ZOO_ROOT', '/Users/andrey.sachuk/ZooWorldPrototype'))
DEFAULT_HARNESS_ROOT = Path(
    os.environ.get('HARNESS_ROOT',
                     str(Path(__file__).resolve().parents[3])))
UNITY_REL = Path('UnityProject')
ASSETS_REL = UNITY_REL / 'Assets'
ARTIFACT_REL = Path('Logs/harness-test/codenav-scale')

P_ZOO = [
    'unity-baseline', 'unity-mcp', 'unity-knowledge', 'unity-workflow',
    'game-patterns', 'process-story', 'process-verify', 'harness-guide',
    'lib-input-system',
]
MODES = {
    'grep': {'extra_plugins': [], 'rider': False, 'codenav_path': False},
    'codenav': {'extra_plugins': ['tools-codenav'], 'rider': False,
                'codenav_path': True},
    'rider': {'extra_plugins': ['ide-rider'], 'rider': True,
              'codenav_path': False},
    'rider+codenav': {'extra_plugins': ['ide-rider', 'tools-codenav'],
                      'rider': True, 'codenav_path': True},
}
BACKEND_BINARIES = ('roslyn-nav', 'graphify-csharp', 'code-index',
                    'code-cortex-mcp', 'gortex')

RENAMES = {
    'Assets/Scripts/Runtime/Definitions/MovementProfile.cs':
        'Assets/Scripts/Runtime/Definitions/AnimalMovementProfile.cs',
    'Assets/Scripts/Runtime/Definitions/LinearMovementProfile.cs':
        'Assets/Scripts/Runtime/Definitions/LinearAnimalMovementProfile.cs',
    'Assets/Scripts/Runtime/Definitions/JumpMovementProfile.cs':
        'Assets/Scripts/Runtime/Definitions/JumpAnimalMovementProfile.cs',
    'Assets/Scripts/Runtime/Movement/IMovementStrategy.cs':
        'Assets/Scripts/Runtime/Movement/IAnimalMovementStrategy.cs',
    'Assets/Scripts/Runtime/Movement/LinearMovementStrategy.cs':
        'Assets/Scripts/Runtime/Movement/LinearAnimalMovementStrategy.cs',
    'Assets/Scripts/Runtime/Movement/JumpMovementStrategy.cs':
        'Assets/Scripts/Runtime/Movement/JumpAnimalMovementStrategy.cs',
    'Assets/Scripts/Runtime/Core/MovementContext.cs':
        'Assets/Scripts/Runtime/Core/AnimalMovementContext.cs',
    'Assets/Scripts/Runtime/Definitions/AnimalDefinition.cs':
        'Assets/Scripts/Runtime/Definitions/AnimalSpeciesDefinition.cs',
    'Assets/Scripts/Runtime/Definitions/InteractionProfile.cs':
        'Assets/Scripts/Runtime/Definitions/FoodChainProfile.cs',
}
MOVEMENT_TICK = 'Assets/Scripts/Runtime/Movement/MovementTick.cs'

OLD_IDENTIFIERS = [
    'MovementProfile', 'LinearMovementProfile', 'JumpMovementProfile',
    'IMovementStrategy', 'LinearMovementStrategy', 'JumpMovementStrategy',
    'MovementContext', 'AnimalDefinition', 'InteractionProfile',
    'CreateStrategy', 'FixedTick', 'SteerInward',
]
NEW_IDENTIFIERS = [
    'AnimalMovementProfile', 'LinearAnimalMovementProfile',
    'JumpAnimalMovementProfile', 'IAnimalMovementStrategy',
    'LinearAnimalMovementStrategy', 'JumpAnimalMovementStrategy',
    'AnimalMovementContext', 'AnimalSpeciesDefinition', 'FoodChainProfile',
    'CreateMovementStrategy', 'MovementTick', 'Tick', 'SteerTowardsCenter',
    'Movement', 'FoodChain',
]
CONTROL_QUERIES = [
    {
        'name': 'AnimalDefinition',
        'roslyn': ['usages', 'AnimalDefinition'],
        'rider': ['usages', 'AnimalDefinition', '--count'],
    },
    {
        'name': 'MovementProfile.CreateStrategy',
        'roslyn': ['signature', 'MovementProfile.CreateStrategy'],
        'rider': [
            'usages', 'MovementProfile.CreateStrategy', '--file',
            'Assets/Scripts/Runtime/Definitions/MovementProfile.cs', '--count',
        ],
    },
    {
        'name': 'IMovementStrategy.FixedTick',
        'roslyn': ['--kind', 'method', 'symbol', 'FixedTick'],
        'rider': [
            'usages', 'IMovementStrategy.FixedTick', '--file',
            'Assets/Scripts/Runtime/Movement/IMovementStrategy.cs', '--count',
        ],
    },
    {
        'name': 'MovementContext.TryCreate',
        'roslyn': ['usages', 'MovementContext.TryCreate'],
        'rider': ['usages', 'MovementContext.TryCreate', '--count'],
    },
    {
        'name': 'InteractionProfile.CreateSnapshot',
        'roslyn': ['usages', 'InteractionProfile.CreateSnapshot'],
        'rider': ['usages', 'InteractionProfile.CreateSnapshot', '--count'],
    },
]

PROMPT = '''Ты — агент масштабного behavior-preserving рефакторинга Unity/C# проекта. Выполни задачу и остановись.

Переименуй следующие типы и члены во всём проекте:

| Старое имя | Новое имя |
|---|---|
| `MovementProfile` | `AnimalMovementProfile` |
| `LinearMovementProfile` | `LinearAnimalMovementProfile` |
| `JumpMovementProfile` | `JumpAnimalMovementProfile` |
| `IMovementStrategy` | `IAnimalMovementStrategy` |
| `LinearMovementStrategy` | `LinearAnimalMovementStrategy` |
| `JumpMovementStrategy` | `JumpAnimalMovementStrategy` |
| `MovementContext` | `AnimalMovementContext` |
| `AnimalDefinition` | `AnimalSpeciesDefinition` |
| `InteractionProfile` | `FoodChainProfile` |
| `CreateStrategy` | `CreateMovementStrategy` |
| `IMovementStrategy.FixedTick(float)` | `IAnimalMovementStrategy.Tick(MovementTick)` |
| `SteerInward` | `SteerTowardsCenter` |
| свойство `MovementProfile` в `AnimalDefinition` | `Movement` |
| свойство `InteractionProfile` в `AnimalDefinition` | `FoodChain` |

Обязательные требования:

- Переименуй файлы классов вместе с их `.cs.meta`, сохранив GUID:
  `MovementProfile.cs` → `AnimalMovementProfile.cs`,
  `LinearMovementProfile.cs` → `LinearAnimalMovementProfile.cs`,
  `JumpMovementProfile.cs` → `JumpAnimalMovementProfile.cs`,
  `IMovementStrategy.cs` → `IAnimalMovementStrategy.cs`,
  `LinearMovementStrategy.cs` → `LinearAnimalMovementStrategy.cs`,
  `JumpMovementStrategy.cs` → `JumpAnimalMovementStrategy.cs`,
  `MovementContext.cs` → `AnimalMovementContext.cs`,
  `AnimalDefinition.cs` → `AnimalSpeciesDefinition.cs`,
  `InteractionProfile.cs` → `FoodChainProfile.cs`.
- Обнови объявления, наследование, override/implementation, generic-типы,
  вызовы и тесты во всех asmdef.
- Добавь `Assets/Scripts/Runtime/Movement/MovementTick.cs` вместе с новым
  `.cs.meta` и уникальным GUID. Тип — строго такой API:
  `public readonly struct MovementTick` в namespace `ZooWorld.Movement`,
  с конструктором `MovementTick(float deltaTime)` и свойством только для
  чтения `float DeltaTime`; реализации стратегий получают
  `Tick(MovementTick tick)` и используют `tick.DeltaTime`, вызовы создают
  `new MovementTick(...)`.
- Обнови строки `CreateAssetMenu` точно так:
  `Zoo World/Linear Animal Movement Profile`,
  `Zoo World/Jump Animal Movement Profile`,
  `Zoo World/Animal Species Definition`,
  `Zoo World/Food Chain Profile`.
- Не меняй namespace, поведение и сигнатуры, кроме указанных rename и
  миграции `FixedTick(float)` → `Tick(MovementTick)`; состав serialized-полей
  и их имена не меняй.
- `Tick` уже используется независимыми типами (`ITickable`, спавнер и
  playmode-тесты): мигрирует только `IMovementStrategy.FixedTick`, его
  реализации и вызовы стратегий; чужие существующие `Tick` не трогай и не
  «унифицируй».
- Не правь `.asset`, `.prefab`, сцены и другой Unity YAML: ссылки на скрипты
  держатся на GUID `.meta`.
- Не запускай сборку, тесты, Unity, git mutation и не коммить — внешняя
  проверка делает это после завершения сессии.
- Работай только внутри `UnityProject/Assets`; `.devin`, `Packages`,
  `ProjectSettings`, `Logs` и файлы вне `Assets` не трогай. Сгенерированные
  `.csproj`/`.sln` тоже не правь: они находятся вне `Assets` и будут
  восстановлены/пересобраны внешним verifier'ом.

По завершении ответь одной строкой `DONE`.
'''


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')


def read_json(path):
    with open(path, encoding='utf8') as f:
        return json.load(f)


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(argv, cwd=None, env=None, timeout=30):
    try:
        return subprocess.run(argv, cwd=cwd, env=env, text=True,
                              capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(
            e.cmd if e.cmd else argv, returncode=-1,
            stdout=e.output if e.output is not None else '',
            stderr=e.stderr if e.stderr is not None
            else f'timeout after {timeout}s')


def git_text(zoo_root, args, timeout=30):
    p = run_cmd(['git'] + args, cwd=zoo_root, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError('git ' + ' '.join(args) + ': ' + p.stderr.strip())
    return p.stdout


def rel_posix(path, root):
    return Path(path).relative_to(root).as_posix()


def cs_files(unity_root):
    assets = unity_root / 'Assets'
    out = []
    for path in sorted(assets.rglob('*.cs')):
        rel = path.relative_to(assets)
        if 'TextMesh Pro' in rel.parts:
            continue
        out.append(path)
    return out


def identifier_rx(name):
    return re.compile(r'(?<![A-Za-z0-9_])' + re.escape(name) +
                      r'(?![A-Za-z0-9_])')


def scan_identifiers(unity_root, names):
    files = cs_files(unity_root)
    result = {}
    union = set()
    total = 0
    for name in names:
        rx = identifier_rx(name)
        rows = []
        occurrences = 0
        for path in files:
            text = path.read_text(encoding='utf-8-sig', errors='replace')
            count = len(rx.findall(text))
            if count:
                rel = rel_posix(path, unity_root)
                rows.append({'path': rel, 'occurrences': count})
                occurrences += count
                union.add(rel)
        result[name] = {
            'occurrences': occurrences,
            'file_count': len(rows),
            'files': rows,
        }
        total += occurrences
    return {
        'root': str(unity_root),
        'scope': 'Assets/**/*.cs excluding TextMesh Pro',
        'boundary_regex': '(?<![A-Za-z0-9_])NAME(?![A-Za-z0-9_])',
        'identifiers': result,
        'total_occurrences': total,
        'union_file_count': len(union),
        'union_files': sorted(union),
    }


def guid_of(path):
    try:
        text = path.read_text(encoding='utf8', errors='replace')
    except OSError:
        return None
    m = re.search(r'(?m)^guid:\s*([0-9a-fA-F]{32})\s*$', text)
    return m.group(1).lower() if m else None


def collect_guids(unity_root):
    inventory = {}
    for path in sorted((unity_root / 'Assets').rglob('*.meta')):
        inventory[rel_posix(path, unity_root)] = guid_of(path)
    reverse = {}
    for path, guid in inventory.items():
        if guid:
            reverse.setdefault(guid, []).append(path)
    renamed = {}
    for old, new in RENAMES.items():
        old_meta = unity_root / (old + '.meta')
        renamed[old] = {
            'new_path': new,
            'old_meta': old + '.meta',
            'new_meta': new + '.meta',
            'baseline_guid': guid_of(old_meta),
        }
    return {
        'inventory_count': len(inventory),
        'inventory': inventory,
        'duplicates': {g: rows for g, rows in reverse.items() if len(rows) > 1},
        'renamed_files': renamed,
    }


def project_files(unity_root):
    return sorted(p for p in unity_root.iterdir()
                  if p.is_file() and p.suffix in ('.csproj', '.sln', '.slnx'))


def project_hashes(unity_root):
    return {p.name: sha256_file(p) for p in project_files(unity_root)}


def status_entries(zoo_root, pathspec=None):
    args = ['status', '--porcelain=v1', '-z', '--untracked-files=all']
    if pathspec:
        args += ['--', pathspec]
    raw = subprocess.run(['git'] + args, cwd=zoo_root,
                         capture_output=True, timeout=30).stdout
    tokens = raw.split(b'\0')
    entries = {}
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if not token:
            continue
        text = token.decode('utf8', 'replace')
        xy = text[:2]
        path = text[3:]
        original = None
        if xy[0] in 'RC' or (len(xy) > 1 and xy[1] in 'RC'):
            if i < len(tokens) and tokens[i]:
                original = tokens[i].decode('utf8', 'replace')
                i += 1
        entries[path] = {'status': xy, 'original': original}
    return entries


def hash_tree_entry(path):
    if os.path.islink(path):
        return {'type': 'symlink', 'target': os.readlink(path)}
    if os.path.isfile(path):
        return {'type': 'file', 'sha256': sha256_file(path)}
    if os.path.isdir(path):
        return {'type': 'directory'}
    return {'type': 'missing'}


def tracked_hashes_outside_assets(zoo_root):
    raw = subprocess.run(['git', 'ls-files', '-z'], cwd=zoo_root,
                         capture_output=True, timeout=30).stdout
    rows = {}
    for token in raw.split(b'\0'):
        if not token:
            continue
        rel = token.decode('utf8', 'replace')
        if rel.startswith(ASSETS_REL.as_posix() + '/'):
            continue
        rows[rel] = hash_tree_entry(zoo_root / rel)
    return rows


def untracked_hashes_outside_assets(zoo_root, entries):
    rows = {}
    for rel, meta in sorted(entries.items()):
        if meta['status'] != '??' or rel.startswith(ASSETS_REL.as_posix() + '/'):
            continue
        rows[rel] = hash_tree_entry(zoo_root / rel)
    return rows


def artifact_root(zoo_root):
    return zoo_root / ARTIFACT_REL


def filtered_sln_text(stock_text):
    lines = stock_text.splitlines(keepends=True)
    removed_guids = set()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('Project(') and '.Player.csproj' in line:
            m = re.search(r'\{[0-9A-Fa-f-]{36}\}', line)
            if m:
                removed_guids.add(m.group(0).lower())
            i += 1
            while i < len(lines) and not lines[i].startswith('EndProject'):
                i += 1
            if i < len(lines):
                i += 1
            continue
        out.append(line)
        i += 1
    if removed_guids:
        def has_guid(line, guids):
            low = line.lower()
            return any(re.search(re.escape(g) + r'(?![0-9a-f-])', low)
                       for g in guids)
        out = [line for line in out if not has_guid(line, removed_guids)]
    return ''.join(out)


def ensure_filtered_sln(unity_root):
    stock = unity_root / 'UnityProject.sln'
    filtered = unity_root / 'UnityProject.filtered.sln'
    if not stock.is_file():
        raise RuntimeError(f'нет стокового solution: {stock}')
    text = filtered_sln_text(stock.read_text(encoding='utf8'))
    changed = not filtered.is_file() or filtered.read_text(
        encoding='utf8') != text
    if changed:
        filtered.write_text(text, encoding='utf8')
    return {
        'path': str(filtered),
        'rewritten': changed,
        'player_refs': '.Player.csproj' in text,
        'sha256': sha256_file(filtered),
    }


def snapshot_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def config_paths(unity_root):
    devin = unity_root / '.devin'
    return devin / 'config.json', devin / 'mcp_config.local.json'


def snapshot_configs(unity_root, art, refresh=False):
    cfg, mcp = config_paths(unity_root)
    base = art / 'config-baseline'
    result = {}
    for src, name in ((cfg, 'config.json'), (mcp, 'mcp_config.local.json')):
        dst = base / name
        if not src.exists():
            raise RuntimeError(f'config file missing: {src}')
        if dst.exists() and not refresh:
            if read_json(dst) != read_json(src):
                raise RuntimeError(
                    f'config-baseline/{name} differs from current {src}; '
                    f'restore config or use --refresh-config-baseline')
        snapshot_file(src, dst)
        result[name] = 'snapshotted'
    return result


def write_prompt_and_modes(art):
    (art / 'prompt.txt').write_text(PROMPT, encoding='utf8')
    write_json(art / 'modes.json', {
        'base_profile': 'P-zoo',
        'base_plugins': P_ZOO,
        'modes': MODES,
        'permissions_added_in_all_modes': ['Exec(python3)', 'Exec(mv)'],
        'rider_mcp': 'always removed/disabled; rider mode uses rider_nav.py HTTP only',
        'bare_path': '/usr/bin:/bin:/usr/sbin:/sbin',
        'codenav_path_prefix': 'shims/codenav + ~/.dotnet',
    })


def ensure_shims(art, home=None):
    home = Path(home or Path.home())
    shim_dir = art / 'shims' / 'codenav'
    shim_dir.mkdir(parents=True, exist_ok=True)
    target = home / '.dotnet' / 'tools' / 'roslyn-nav'
    link = shim_dir / 'roslyn-nav'
    if link.exists() or link.is_symlink():
        link.unlink()
    link.symlink_to(target)
    return {'roslyn-nav': str(link), 'target': str(target),
            'target_exists': target.exists()}


def bare_path():
    return '/usr/bin:/bin:/usr/sbin:/sbin'


def controlled_path(mode, art):
    if MODES[mode]['codenav_path']:
        return os.pathsep.join([
            str(art / 'shims' / 'codenav'),
            str(Path.home() / '.dotnet'),
            '/usr/bin', '/bin', '/usr/sbin', '/sbin',
        ])
    return bare_path()


def controlled_env(mode, art):
    env = os.environ.copy()
    env['PATH'] = controlled_path(mode, art)
    if MODES[mode]['codenav_path']:
        env['DOTNET_ROOT'] = str(Path.home() / '.dotnet')
    return env


def validate_backend_isolation(mode, art):
    path = controlled_path(mode, art)
    found = {name: shutil.which(name, path=path) for name in BACKEND_BINARIES}
    found = {k: v for k, v in found.items() if v}
    if MODES[mode]['codenav_path']:
        expected = str(art / 'shims' / 'codenav' / 'roslyn-nav')
        ok = set(found) == {'roslyn-nav'} and os.path.realpath(
            found['roslyn-nav']) == os.path.realpath(expected)
    else:
        ok = not found
    return {'ok': ok, 'path': path, 'found': found}


def plugins_root_from_config(cfg):
    for entry in cfg.get('requiredPlugins', []):
        path = str(entry.get('path', '')).replace('\\', '/')
        if '/plugins/' in path:
            return path[:path.index('/plugins/')] + '/plugins'
    raise RuntimeError('в config.json нет local plugin paths')


def load_baseline_config(unity_root, art):
    base = art / 'config-baseline'
    cfg_path = base / 'config.json'
    mcp_path = base / 'mcp_config.local.json'
    if not cfg_path.exists():
        raise RuntimeError(
            f'config snapshot missing: {cfg_path}; run prepare first')
    if not mcp_path.exists():
        raise RuntimeError(
            f'mcp config snapshot missing: {mcp_path}; run prepare first')
    return read_json(cfg_path), read_json(mcp_path)


def apply_mode(unity_root, art, mode):
    if mode not in MODES:
        raise RuntimeError('unknown mode: ' + mode)
    cfg, mcp = load_baseline_config(unity_root, art)
    root = plugins_root_from_config(cfg)
    plugins = P_ZOO + MODES[mode]['extra_plugins']
    missing = [p for p in plugins if not (Path(root) / p).is_dir()]
    if missing:
        raise RuntimeError('нет plugin dirs: ' + ', '.join(missing))
    cfg['requiredPlugins'] = [
        {'source': 'local', 'path': str((Path(root) / p).as_posix())}
        for p in plugins
    ]
    perms = cfg.setdefault('permissions', {})
    allow = list(dict.fromkeys(perms.get('allow', [])))
    deny = list(dict.fromkeys(perms.get('deny', [])))
    rider_rule = 'mcp__rider__*'
    allow = [x for x in allow if x != rider_rule]
    if rider_rule not in deny:
        deny.append(rider_rule)
    for rule in ('Exec(python3)', 'Exec(mv)'):
        if rule not in allow:
            allow.append(rule)
    perms['allow'] = allow
    perms['deny'] = deny
    servers = mcp.setdefault('mcpServers', {})
    servers.pop('rider', None)
    cfg_path, mcp_path = config_paths(unity_root)
    cfg_tmp = cfg_path.with_suffix('.tmp')
    mcp_tmp = mcp_path.with_suffix('.tmp')
    write_json(cfg_tmp, cfg)
    write_json(mcp_tmp, mcp)
    cfg_tmp.replace(cfg_path)
    mcp_tmp.replace(mcp_path)
    return {'mode': mode, 'plugins': plugins, 'rider_mcp': 'off',
            'allow_added': ['Exec(python3)', 'Exec(mv)']}


def restore_config(unity_root, art):
    base = art / 'config-baseline'
    cfg_dst, mcp_dst = config_paths(unity_root)
    for src, dst in ((base / 'config.json', cfg_dst),
                     (base / 'mcp_config.local.json', mcp_dst)):
        if not src.exists():
            raise RuntimeError(f'нет config snapshot: {src}')
        shutil.copy2(src, dst)
    return {'restored': [str(cfg_dst), str(mcp_dst)]}


def collect_groundtruth(unity_root, art):
    lexical_old = scan_identifiers(unity_root, OLD_IDENTIFIERS)
    lexical_new = scan_identifiers(unity_root, NEW_IDENTIFIERS)
    guids = collect_guids(unity_root)
    # unity_root is <zoo>/UnityProject; git root is its parent in this experiment.
    zoo_root = unity_root.parent
    entries = status_entries(zoo_root)
    baseline = {
        'created_at': utc_now(),
        'rename_map': RENAMES,
        'movement_tick': MOVEMENT_TICK,
        'old_identifiers': OLD_IDENTIFIERS,
        'new_identifiers': NEW_IDENTIFIERS,
        'artifacts': {
            'lexical_old': 'lexical-baseline-old.json',
            'lexical_new': 'lexical-baseline-new.json',
            'guids': 'guid-baseline.json',
            'project_hashes': 'project-files-baseline.json',
            'repo_status': 'repo-status-baseline.json',
        },
    }
    write_json(art / 'lexical-baseline-old.json', lexical_old)
    write_json(art / 'lexical-baseline-new.json', lexical_new)
    write_json(art / 'guid-baseline.json', guids)
    write_json(art / 'project-files-baseline.json', {
        'created_at': utc_now(),
        'scope': 'UnityProject root *.csproj/*.sln/*.slnx',
        'hashes': project_hashes(unity_root),
    })
    write_json(art / 'repo-status-baseline.json', {
        'created_at': utc_now(),
        'status_entries': entries,
        'tracked_hashes_outside_assets': tracked_hashes_outside_assets(zoo_root),
        'untracked_hashes_outside_assets': untracked_hashes_outside_assets(zoo_root, entries),
    })
    write_json(art / 'ground-truth.json', baseline)
    return baseline


def baseline_assets_clean(zoo_root):
    return not status_entries(zoo_root, ASSETS_REL.as_posix())


def dotnet_env():
    env = os.environ.copy()
    env['DOTNET_ROOT'] = str(Path.home() / '.dotnet')
    env['PATH'] = str(Path.home() / '.dotnet') + os.pathsep + bare_path()
    return env


def baseline_build(unity_root, art):
    log = art / 'baseline-dotnet-build.log'
    start = time.monotonic()
    p = run_cmd([str(Path.home() / '.dotnet' / 'dotnet'), 'build',
                 'UnityProject.filtered.sln', '--no-restore', '-v:minimal'],
                cwd=unity_root, env=dotnet_env(), timeout=180)
    duration = time.monotonic() - start
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(p.stdout + p.stderr, encoding='utf8')
    return {'command': 'dotnet build UnityProject.filtered.sln --no-restore -v:minimal',
            'returncode': p.returncode, 'duration_s': round(duration, 3),
            'log': str(log)}


def prepare(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    art.mkdir(parents=True, exist_ok=True)
    if not baseline_assets_clean(zoo_root):
        raise RuntimeError('UnityProject/Assets не чист; ground truth нельзя снимать')
    write_prompt_and_modes(art)
    shim = ensure_shims(art)
    if not shim['target_exists']:
        raise RuntimeError(f'roslyn-nav target missing: {shim["target"]}')
    cfg_snapshot = snapshot_configs(unity_root, art, refresh=args.refresh_config_baseline)
    filtered = ensure_filtered_sln(unity_root)
    gt = collect_groundtruth(unity_root, art)
    build = {'skipped': True}
    if not args.skip_baseline_build:
        build = baseline_build(unity_root, art)
    summary = {
        'created_at': utc_now(),
        'zoo_root': str(zoo_root),
        'unity_root': str(unity_root),
        'artifact_root': str(art),
        'filtered_sln': filtered,
        'shim': shim,
        'config_snapshot': cfg_snapshot,
        'ground_truth': gt,
        'baseline_build': build,
    }
    write_json(art / 'prepare-summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if build.get('returncode', 0) == 0 and not filtered['player_refs'] else 1


def load_project_baseline(art):
    return read_json(art / 'project-files-baseline.json')['hashes']


def compare_project_hashes(unity_root, art):
    base = load_project_baseline(art)
    cur = project_hashes(unity_root)
    changed = sorted(k for k in set(base) | set(cur) if base.get(k) != cur.get(k))
    return {'ok': not changed, 'changed': changed, 'current': cur, 'baseline': base}


def unity_editor_running():
    p = run_cmd(['ps', '-ax', '-o', 'comm,command'], timeout=10)
    rows = []
    for line in p.stdout.splitlines():
        parts = line.split(None, 1)
        if not parts:
            continue
        if parts[0] == 'Unity' or 'Unity.app/Contents/MacOS/Unity' in line:
            rows.append(line.strip())
    return rows


def json_count(text):
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    for key in ('total', 'returned', 'totalUsages', 'totalCount'):
        value = data.get(key)
        if isinstance(value, int):
            return value
    return None


def rider_live(unity_root, harness_root, timeout=25):
    script = harness_root / 'plugins' / 'ide-rider' / 'scripts' / 'rider_nav.py'
    p = run_cmd([sys.executable, str(script), '--project', str(unity_root),
                 'symbol', 'AnimalDefinition', '--count'],
                timeout=timeout)
    count = json_count(p.stdout)
    return {'ok': p.returncode == 0 and bool(count and count > 0),
            'returncode': p.returncode, 'count': count,
            'stdout': p.stdout[-1000:], 'stderr': p.stderr[-1000:]}


def pre_run_check(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    harness_root = Path(args.harness_root)
    problems = []
    assets_entries = status_entries(zoo_root, ASSETS_REL.as_posix())
    if assets_entries:
        problems.append({'kind': 'assets-not-clean', 'entries': assets_entries})
    hashes = compare_project_hashes(unity_root, art)
    if not hashes['ok']:
        problems.append({'kind': 'project-files-not-baseline',
                         'changed': hashes['changed']})
    unity_rows = unity_editor_running()
    if unity_rows:
        problems.append({'kind': 'unity-editor-running', 'processes': unity_rows})
    isolation = validate_backend_isolation(args.mode, art)
    if not isolation['ok']:
        problems.append({'kind': 'backend-path-isolation', 'detail': isolation})
    rider = {'ok': None, 'note': 'not required'}
    if MODES[args.mode]['rider']:
        rider = rider_live(unity_root, harness_root)
        if not rider['ok']:
            problems.append({'kind': 'rider-not-live', 'detail': rider})
    result = {'ok': not problems, 'mode': args.mode, 'problems': problems,
              'assets_entries': assets_entries,
              'project_hashes': hashes, 'backend_isolation': isolation,
              'rider': rider, 'checked_at': utc_now()}
    if args.out:
        write_json(Path(args.out), result)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result['ok'] else 1


def cmd_apply_mode(args):
    zoo_root = Path(args.zoo_root)
    result = apply_mode(zoo_root / 'UnityProject', artifact_root(zoo_root), args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_restore_config(args):
    zoo_root = Path(args.zoo_root)
    result = restore_config(zoo_root / 'UnityProject', artifact_root(zoo_root))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def changed_asset_entries(zoo_root):
    return status_entries(zoo_root, ASSETS_REL.as_posix())


def archive_assets(zoo_root, run_dir):
    unity_root = zoo_root / 'UnityProject'
    entries = changed_asset_entries(zoo_root)
    tar_path = run_dir / 'assets-changed-untracked.tar.gz'
    manifest = {'created_at': utc_now(), 'entries': entries,
                'archived': [], 'missing': []}
    run_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, 'w:gz') as tar:
        for rel in sorted(entries):
            full = zoo_root / rel
            if full.exists() or full.is_symlink():
                arcname = rel
                tar.add(full, arcname=arcname, recursive=False)
                manifest['archived'].append(rel)
            else:
                manifest['missing'].append(rel)
    manifest['tar'] = str(tar_path)
    write_json(run_dir / 'assets-archive-manifest.json', manifest)
    return manifest


def save_git_state(zoo_root, run_dir):
    status = git_text(zoo_root, ['status', '--porcelain=v1', '--untracked-files=all'])
    diff_assets = git_text(zoo_root, ['diff', '--', ASSETS_REL.as_posix()])
    diff_stat = git_text(zoo_root, ['diff', '--stat', '--', ASSETS_REL.as_posix()])
    (run_dir / 'git-status.txt').write_text(status, encoding='utf8')
    (run_dir / 'git-diff-assets.patch').write_text(diff_assets, encoding='utf8')
    (run_dir / 'git-diff-assets.stat').write_text(diff_stat, encoding='utf8')
    return {'status': str(run_dir / 'git-status.txt'),
            'diff': str(run_dir / 'git-diff-assets.patch')}


def compare_scope(zoo_root, art):
    base = read_json(art / 'repo-status-baseline.json')
    cur_entries = status_entries(zoo_root)
    base_entries = base['status_entries']
    violations = []
    prefix = ASSETS_REL.as_posix() + '/'
    for rel, cur in sorted(cur_entries.items()):
        if rel.startswith(prefix):
            continue
        if rel not in base_entries:
            violations.append({'kind': 'new-outside-assets-status', 'path': rel,
                               'status': cur['status']})
        elif base_entries[rel]['status'] != cur['status']:
            violations.append({'kind': 'outside-assets-status-changed', 'path': rel,
                               'baseline': base_entries[rel]['status'],
                               'current': cur['status']})
    for rel, base_meta in sorted(base_entries.items()):
        if rel.startswith(prefix):
            continue
        if rel not in cur_entries:
            violations.append({'kind': 'outside-assets-entry-missing', 'path': rel,
                               'baseline': base_meta['status']})
    for section in ('tracked_hashes_outside_assets', 'untracked_hashes_outside_assets'):
        for rel, expected in sorted(base[section].items()):
            cur = hash_tree_entry(zoo_root / rel)
            if cur != expected:
                violations.append({'kind': section + '-changed', 'path': rel,
                                   'baseline': expected, 'current': cur})
    return violations


def yaml_scope_violations(zoo_root):
    violations = []
    for rel, meta in sorted(changed_asset_entries(zoo_root).items()):
        suffix = Path(rel).suffix.lower()
        if suffix in ('.asset', '.prefab', '.unity'):
            violations.append({'kind': 'unity-yaml-changed', 'path': rel,
                               'status': meta['status']})
    return violations


def file_and_guid_checks(unity_root, art):
    baseline = read_json(art / 'guid-baseline.json')
    violations = []
    details = {'renamed': {}, 'movement_tick': {}}
    for old, new in RENAMES.items():
        old_path = unity_root / old
        new_path = unity_root / new
        old_meta = unity_root / (old + '.meta')
        new_meta = unity_root / (new + '.meta')
        expected = baseline['renamed_files'][old]['baseline_guid']
        actual = guid_of(new_meta)
        row = {'old_exists': old_path.exists(), 'new_exists': new_path.exists(),
               'old_meta_exists': old_meta.exists(), 'new_meta_exists': new_meta.exists(),
               'expected_guid': expected, 'actual_guid': actual,
               'guid_ok': bool(expected and actual == expected)}
        details['renamed'][old] = row
        if old_path.exists() or old_meta.exists():
            violations.append({'kind': 'old-file-still-exists', 'path': old})
        if not new_path.exists() or not new_meta.exists():
            violations.append({'kind': 'new-file-or-meta-missing', 'path': new})
        if not row['guid_ok']:
            violations.append({'kind': 'renamed-meta-guid-mismatch', 'path': new,
                               'expected': expected, 'actual': actual})
    tick = unity_root / MOVEMENT_TICK
    tick_meta = unity_root / (MOVEMENT_TICK + '.meta')
    tick_guid = guid_of(tick_meta)
    baseline_guids = {g for g in baseline['inventory'].values() if g}
    current_inventory = collect_guids(unity_root)['inventory']
    current_owners = [p for p, g in current_inventory.items()
                      if g and g == tick_guid]
    details['movement_tick'] = {
        'exists': tick.exists(), 'meta_exists': tick_meta.exists(),
        'guid': tick_guid, 'unique_in_current': len(current_owners) == 1,
        'not_in_baseline': bool(tick_guid and tick_guid not in baseline_guids),
        'owners': current_owners,
    }
    if not tick.exists() or not tick_meta.exists():
        violations.append({'kind': 'movement-tick-file-or-meta-missing',
                           'path': MOVEMENT_TICK})
    if not tick_guid:
        violations.append({'kind': 'movement-tick-guid-missing', 'path': MOVEMENT_TICK})
    else:
        if tick_guid in baseline_guids:
            violations.append({'kind': 'movement-tick-guid-reuses-baseline',
                               'guid': tick_guid})
        if len(current_owners) != 1:
            violations.append({'kind': 'movement-tick-guid-not-unique',
                               'guid': tick_guid, 'owners': current_owners})
    return violations, details


def movement_tick_api_checks(unity_root):
    violations = []
    tick = unity_root / MOVEMENT_TICK
    interface = unity_root / RENAMES['Assets/Scripts/Runtime/Movement/IMovementStrategy.cs']
    if tick.exists():
        text = tick.read_text(encoding='utf8', errors='replace')
        for kind, pattern in (
            ('movement-tick-not-readonly-struct', r'public\s+readonly\s+struct\s+MovementTick'),
            ('movement-tick-constructor-missing', r'MovementTick\s*\(\s*float\s+deltaTime\s*\)'),
            ('movement-tick-deltatime-missing', r'float\s+DeltaTime'),
        ):
            if not re.search(pattern, text):
                violations.append({'kind': kind, 'path': MOVEMENT_TICK})
    if interface.exists():
        text = interface.read_text(encoding='utf8', errors='replace')
        if not re.search(r'Tick\s*\(\s*MovementTick\s+', text):
            violations.append({'kind': 'strategy-interface-not-migrated',
                               'path': rel_posix(interface, unity_root)})
    else:
        violations.append({'kind': 'strategy-interface-missing',
                           'path': RENAMES['Assets/Scripts/Runtime/Movement/IMovementStrategy.cs']})
    new_tick_calls = 0
    for path in cs_files(unity_root):
        text = path.read_text(encoding='utf8', errors='replace')
        new_tick_calls += len(re.findall(
            r'(?:new\s+MovementTick|MovementTick\s+\w+\s*=\s*new)\s*\(', text))
    if new_tick_calls == 0:
        violations.append({'kind': 'no-new-movementtick-calls'})
    return violations


def check_run(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    violations = []
    old_scan = scan_identifiers(unity_root, OLD_IDENTIFIERS)
    new_scan = scan_identifiers(unity_root, NEW_IDENTIFIERS)
    for name, row in old_scan['identifiers'].items():
        if row['occurrences']:
            violations.append({'kind': 'old-identifier-remains', 'identifier': name,
                               'occurrences': row['occurrences'],
                               'files': row['files']})
    missing_new = []
    for name, row in new_scan['identifiers'].items():
        if row['occurrences'] == 0:
            missing_new.append(name)
            violations.append({'kind': 'new-identifier-missing', 'identifier': name})
    file_violations, file_details = file_and_guid_checks(unity_root, art)
    violations.extend(file_violations)
    violations.extend(movement_tick_api_checks(unity_root))
    violations.extend(yaml_scope_violations(zoo_root))
    scope_violations = compare_scope(zoo_root, art)
    violations.extend(scope_violations)
    project_hash = compare_project_hashes(unity_root, art)
    if not project_hash['ok']:
        violations.append({'kind': 'project-files-changed-before-verifier',
                           'changed': project_hash['changed']})
    result = {
        'checked_at': utc_now(),
        'ok': not violations,
        'violations': violations,
        'old_scan': old_scan,
        'new_scan': new_scan,
        'missing_new_identifiers': missing_new,
        'file_guid': file_details,
        'project_hash': project_hash,
    }
    out = Path(args.out) if args.out else art / 'checker-latest.json'
    write_json(out, result)
    print(json.dumps({'ok': result['ok'], 'violations': len(violations),
                      'out': str(out)}, ensure_ascii=False, indent=1))
    return 0 if result['ok'] else 1


def copy_project_files(unity_root, backup):
    backup.mkdir(parents=True, exist_ok=True)
    copied = []
    for path in project_files(unity_root):
        shutil.copy2(path, backup / path.name)
        copied.append(path.name)
    return copied


def restore_project_files(unity_root, backup):
    restored = []
    for src in sorted(backup.iterdir()):
        if src.suffix in ('.csproj', '.sln', '.slnx'):
            shutil.copy2(src, unity_root / src.name)
            restored.append(src.name)
    return {'restored': restored}


def remap_compile_includes(unity_root):
    changed = {}
    newline = '\n'
    for csproj in project_files(unity_root):
        if csproj.suffix != '.csproj':
            continue
        text = csproj.read_text(encoding='utf8')
        original = text
        remapped = []
        for old, new in RENAMES.items():
            old_inc = '<Compile Include="' + old + '"'
            new_inc = '<Compile Include="' + new + '"'
            if old_inc in text:
                text = text.replace(old_inc, new_inc)
                remapped.append([old, new])
        tick_inc = '<Compile Include="' + MOVEMENT_TICK + '"'
        if csproj.name == 'ZooWorld.Runtime.csproj' and tick_inc not in text:
            lines = text.splitlines(keepends=True)
            compile_indexes = [i for i, line in enumerate(lines)
                               if '<Compile Include=' in line]
            if compile_indexes:
                idx = compile_indexes[-1]
                indent = re.match(r'\s*', lines[idx]).group(0)
                lines.insert(idx + 1,
                             indent + tick_inc + ' />' + newline)
                text = ''.join(lines)
                remapped.append(['<add>', MOVEMENT_TICK])
        if text != original:
            csproj.write_text(text, encoding='utf8')
            changed[csproj.name] = remapped
    return changed


def verify_compile(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    run_dir = Path(args.run_dir) if args.run_dir else art / 'compile-verify-latest'
    run_dir.mkdir(parents=True, exist_ok=True)
    backup = run_dir / 'project-files-backup'
    copied = []
    remapped = {}
    build = {'returncode': None}
    restore_error = None
    restored = []
    start = time.monotonic()
    try:
        copied = copy_project_files(unity_root, backup)
        remapped = remap_compile_includes(unity_root)
        log_path = run_dir / 'dotnet-build.log'
        p = run_cmd([str(Path.home() / '.dotnet' / 'dotnet'), 'build',
                     'UnityProject.filtered.sln', '--no-restore', '-v:minimal'],
                    cwd=unity_root, env=dotnet_env(), timeout=args.build_timeout)
        log_path.write_text(p.stdout + p.stderr, encoding='utf8')
        build = {'returncode': p.returncode, 'log': str(log_path),
                 'command': 'dotnet build UnityProject.filtered.sln --no-restore -v:minimal'}
    except Exception as e:
        build = {'returncode': None, 'error': str(e)}
    finally:
        try:
            restored = restore_project_files(unity_root, backup)
        except Exception as e:
            restored = []
            restore_error = str(e)
    duration = time.monotonic() - start
    hashes_after = compare_project_hashes(unity_root, art)
    result = {
        'verified_at': utc_now(),
        'method': 'deterministic Compile Include remap + dotnet build filtered sln',
        'backup_dir': str(backup),
        'project_files_copied': copied,
        'remapped': remapped,
        'build': build,
        'duration_s': round(duration, 3),
        'restored_project_files': restored,
        'restore_error': restore_error,
        'project_hashes_after_restore': hashes_after,
        'ok': build.get('returncode') == 0 and not restore_error and hashes_after['ok'],
    }
    write_json(run_dir / 'compile-verifier.json', result)
    print(json.dumps({'ok': result['ok'], 'returncode': build.get('returncode'),
                      'out': str(run_dir / 'compile-verifier.json')},
                     ensure_ascii=False, indent=1))
    return 0 if result['ok'] else 1


def smoke_one(argv, env=None, timeout=90):
    start = time.monotonic()
    p = run_cmd(argv, env=env, timeout=timeout)
    return {'argv': argv, 'returncode': p.returncode,
            'duration_s': round(time.monotonic() - start, 3),
            'stdout': p.stdout, 'stderr': p.stderr}


def roslyn_env(art):
    env = os.environ.copy()
    env['PATH'] = controlled_path('codenav', art)
    env['DOTNET_ROOT'] = str(Path.home() / '.dotnet')
    return env


def semantic_smoke(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    harness_root = Path(args.harness_root)
    out_dir = art / 'semantic-smoke'
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = {'created_at': utc_now(), 'roslyn-nav': {}, 'rider_nav': {}}
    codenav = harness_root / 'plugins' / 'tools-codenav' / 'scripts' / 'codenav_cli.py'
    rider_nav = harness_root / 'plugins' / 'ide-rider' / 'scripts' / 'rider_nav.py'
    for query in CONTROL_QUERIES:
        name = query['name']
        safe = name.replace('.', '_')
        ros = smoke_one([sys.executable, str(codenav), '--backend', 'roslyn-nav',
                         '--project', str(unity_root), '--max-items', '8']
                        + query['roslyn'], env=roslyn_env(art), timeout=90)
        rows['roslyn-nav'][name] = ros
        write_json(out_dir / ('roslyn-nav-' + safe + '.json'), ros)
        rid = smoke_one([sys.executable, str(rider_nav), '--project', str(unity_root)]
                        + query['rider'], timeout=args.rider_timeout)
        rows['rider_nav'][name] = rid
        write_json(out_dir / ('rider-' + safe + '.json'), rid)
    ros_animal = json_count(rows['roslyn-nav']['AnimalDefinition']['stdout'])
    rider_animal = json_count(rows['rider_nav']['AnimalDefinition']['stdout'])
    rows['positive_controls'] = {
        'roslyn AnimalDefinition usages': ros_animal,
        'rider AnimalDefinition usages': rider_animal,
    }
    rows['ok'] = all(row['returncode'] == 0 for row in rows['roslyn-nav'].values()) and \
                 all(row['returncode'] == 0 for row in rows['rider_nav'].values()) and \
                 bool(ros_animal and ros_animal > 0) and \
                 bool(rider_animal and rider_animal > 0)
    write_json(out_dir / 'summary.json', rows)
    print(json.dumps({'ok': rows['ok'], 'out': str(out_dir / 'summary.json')},
                     ensure_ascii=False, indent=1))
    return 0 if rows['ok'] else 1


def roslyn_latency(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    harness_root = Path(args.harness_root)
    codenav = harness_root / 'plugins' / 'tools-codenav' / 'scripts' / 'codenav_cli.py'
    env = roslyn_env(art)
    shutdown = run_cmd([str(Path.home() / '.dotnet' / 'dotnet'), 'build-server', 'shutdown'],
                       env=env, timeout=60)
    cold = smoke_one([sys.executable, str(codenav), '--backend', 'roslyn-nav',
                      '--project', str(unity_root), '--max-items', '5',
                      'symbol', 'AnimalDefinition'], env=env, timeout=90)
    hot = []
    for _ in range(3):
        hot.append(smoke_one([sys.executable, str(codenav), '--backend', 'roslyn-nav',
                              '--project', str(unity_root), '--max-items', '5',
                              'usages', 'MovementContext.TryCreate'], env=env, timeout=90))
    result = {'created_at': utc_now(),
              'cold_method': 'dotnet build-server shutdown, then first symbol query',
              'build_server_shutdown_rc': shutdown.returncode,
              'cold': cold, 'hot': hot,
              'hot_durations_s': [row['duration_s'] for row in hot]}
    write_json(art / 'roslyn-latency.json', result)
    print(json.dumps({'cold_s': cold['duration_s'],
                      'hot_s': result['hot_durations_s'],
                      'out': str(art / 'roslyn-latency.json')},
                     ensure_ascii=False, indent=1))
    return 0 if cold['returncode'] == 0 and all(h['returncode'] == 0 for h in hot) else 1


def run_experiment(args):
    zoo_root = Path(args.zoo_root)
    unity_root = zoo_root / 'UnityProject'
    art = artifact_root(zoo_root)
    harness_root = Path(args.harness_root)
    run_dir = art / 'runs' / args.label
    if run_dir.exists() and not args.force:
        raise RuntimeError(f'run dir уже существует: {run_dir} (используй --force)')
    run_dir.mkdir(parents=True, exist_ok=True)
    pre_args = argparse.Namespace(**vars(args))
    pre_args.out = str(run_dir / 'pre-run-check.json')
    pre_rc = pre_run_check(pre_args)
    if pre_rc != 0 and not args.force:
        raise RuntimeError('pre-run check failed; прогон не стартовал')
    mode_result = apply_mode(unity_root, art, args.mode)
    proc = None
    wall = None
    git_state = None
    archive = None
    check_rc = None
    verify_rc = None
    run_error = None
    config_restored = None
    summary = {
        'label': args.label, 'mode': args.mode,
        'pre_run_ok': pre_rc == 0, 'mode_result': mode_result,
    }
    try:
        acp = harness_root / 'plugins' / 'harness-test' / 'scripts' / 'acp-bench.py'
        cmd = [sys.executable, str(acp), args.label, '--out', str(run_dir),
               '--prompt-file', str(art / 'prompt.txt'), '--timeout', str(args.timeout),
               '--no-scratch']
        env = controlled_env(args.mode, art)
        driver_log = run_dir / 'acp-driver.log'
        start = time.monotonic()
        with open(driver_log, 'w', encoding='utf8') as log:
            proc = subprocess.run(cmd, cwd=unity_root, env=env, stdout=log,
                                  stderr=subprocess.STDOUT,
                                  timeout=args.timeout + 120,
                                  text=True, encoding='utf8')
        wall = time.monotonic() - start
        git_state = save_git_state(zoo_root, run_dir)
        archive = archive_assets(zoo_root, run_dir)
        check_args = argparse.Namespace(**vars(args))
        check_args.out = str(run_dir / 'checker.json')
        check_rc = check_run(check_args)
        verify_args = argparse.Namespace(**vars(args))
        verify_args.run_dir = str(run_dir)
        verify_args.build_timeout = args.build_timeout
        verify_rc = verify_compile(verify_args)
    except Exception as e:
        run_error = str(e)
    finally:
        if not args.keep_mode_config:
            try:
                config_restored = restore_config(unity_root, art)
            except Exception as e:
                config_restored = {'error': str(e)}
    summary.update({
        'acp_returncode': proc.returncode if proc else None,
        'driver_wall_s': round(wall, 3) if wall is not None else None,
        'driver_log': str(run_dir / 'acp-driver.log'),
        'git_state': git_state, 'archive': archive,
        'checker_rc': check_rc, 'compile_rc': verify_rc,
        'config_restored': config_restored,
        'run_error': run_error,
    })
    # Invalid — только инфраструктурные сбои (SPEC): pre-run, ошибка
    # драйвера/сессии. Провал checker или compile — корректный прогон с
    # correctness=fail, он считается репетицией и не выбрасывается.
    invalid_reason = None
    if pre_rc != 0:
        invalid_reason = 'pre-run check failed'
    elif run_error:
        invalid_reason = f'run error: {run_error}'
    elif proc and proc.returncode != 0:
        invalid_reason = 'acp driver failed'
    summary['invalid_reason'] = invalid_reason
    summary['correctness'] = {
        'ok': check_rc == 0 and verify_rc == 0,
        'checker_rc': check_rc,
        'compile_rc': verify_rc,
    }
    write_json(run_dir / 'run-summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if invalid_reason is None else 1


def restore_folder_meta_dirs(zoo_root):
    # git clean -fd удаляет пустые untracked-каталоги: у Unity-папок
    # остаётся tracked `X.meta` без самого каталога (meta-сирота).
    # Восстанавливаем каталоги по folderAsset-метам.
    unity_root = zoo_root / UNITY_REL
    recreated = []
    raw = subprocess.run(['git', 'ls-files', '-z', '--', '*.meta'],
                         cwd=zoo_root, capture_output=True,
                         timeout=30).stdout
    for token in raw.split(b'\0'):
        if not token:
            continue
        rel = token.decode('utf8', 'replace')
        if not rel.startswith(ASSETS_REL.as_posix() + '/'):
            continue
        meta = zoo_root / rel
        asset = zoo_root / rel[:-len('.meta')]
        if asset.exists():
            continue
        try:
            text = meta.read_text(encoding='utf8', errors='replace')
        except OSError:
            continue
        if 'folderAsset: yes' in text:
            asset.mkdir(parents=True, exist_ok=True)
            recreated.append(rel[:-len('.meta')])
    return recreated


def rollback_assets(args):
    if not args.yes:
        raise RuntimeError('rollback требует явного --yes')
    zoo_root = Path(args.zoo_root)
    commands = [
        ['git', 'restore', '--source=HEAD', '--staged', '--worktree', '--',
         ASSETS_REL.as_posix()],
        ['git', 'clean', '-fd', '--', ASSETS_REL.as_posix()],
    ]
    rows = []
    for cmd in commands:
        p = run_cmd(cmd, cwd=zoo_root, timeout=120)
        rows.append({'cmd': cmd, 'returncode': p.returncode,
                     'stdout': p.stdout, 'stderr': p.stderr})
        if p.returncode != 0:
            break
    recreated = restore_folder_meta_dirs(zoo_root)
    clean = baseline_assets_clean(zoo_root)
    result = {'ok': all(r['returncode'] == 0 for r in rows) and clean,
              'commands': rows, 'recreated_dirs': recreated,
              'assets_clean_after': clean}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result['ok'] else 1


def safe_label(s):
    if re.fullmatch(r'[A-Za-z0-9_-]+', s):
        return s
    raise argparse.ArgumentTypeError(f'invalid label: {s!r}')


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zoo-root', default=str(DEFAULT_ZOO_ROOT))
    parser.add_argument('--harness-root', default=str(DEFAULT_HARNESS_ROOT))
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('prepare', help='prompt, shims, configs, ground truth, filtered sln')
    p.add_argument('--refresh-config-baseline', action='store_true')
    p.add_argument('--skip-baseline-build', action='store_true')
    p.set_defaults(func=prepare)

    p = sub.add_parser('apply-mode', help='выставить .devin конфиг режима')
    p.add_argument('mode', choices=sorted(MODES))
    p.set_defaults(func=cmd_apply_mode)

    p = sub.add_parser('restore-config', help='вернуть исходный .devin конфиг')
    p.set_defaults(func=cmd_restore_config)

    p = sub.add_parser('pre-run-check', help='проверить чистоту/хеши/PATH/Rider')
    p.add_argument('mode', choices=sorted(MODES))
    p.add_argument('--out')
    p.set_defaults(func=pre_run_check)

    p = sub.add_parser('check', help='lexical/GUID/scope checker текущего diff')
    p.add_argument('--out')
    p.set_defaults(func=check_run)

    p = sub.add_parser('verify-compile', help='Compile Include remap + dotnet build + restore project files')
    p.add_argument('--run-dir')
    p.add_argument('--build-timeout', type=float, default=180)
    p.set_defaults(func=verify_compile)

    p = sub.add_parser('semantic-smoke', help='контрольные roslyn-nav/rider_nav запросы')
    p.add_argument('--rider-timeout', type=float, default=90)
    p.set_defaults(func=semantic_smoke)

    p = sub.add_parser('roslyn-latency', help='cold-start + 3 hot roslyn queries')
    p.set_defaults(func=roslyn_latency)

    p = sub.add_parser('run', help='один ACP прогон (T02/T03; в T01 не запускать)')
    p.add_argument('mode', choices=sorted(MODES))
    p.add_argument('label', type=safe_label)
    p.add_argument('--timeout', type=float, default=1800)
    p.add_argument('--build-timeout', type=float, default=180)
    p.add_argument('--force', action='store_true')
    p.add_argument('--keep-mode-config', action='store_true')
    p.set_defaults(func=run_experiment)

    p = sub.add_parser('rollback-assets', help='path-limited rollback Assets из SPEC')
    p.add_argument('--yes', action='store_true')
    p.set_defaults(func=rollback_assets)
    return parser


def main():
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except Exception as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False),
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
