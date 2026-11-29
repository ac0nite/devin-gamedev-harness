#!/usr/bin/env python3
"""Compact read-only Rider MCP client.

Direct Streamable HTTP calls without tools/list discovery. The target Unity/Rider
root is always explicit (--project/--root); the process cwd is irrelevant.
"""
import argparse
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

PROTOCOL_VERSION = '2025-03-26'
CLIENT_INFO = {'name': 'devin-harness-rider-nav', 'version': '1'}
DEFAULT_URL = 'http://127.0.0.1:64482/stream'


class NavError(Exception):
    pass


def compact(obj, pretty=False):
    if pretty:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def emit_error(kind, message, pretty=False, **extra):
    out = {'ok': False, 'error': {'kind': kind, 'message': str(message)}}
    out['error'].update(extra)
    print(compact(out, pretty))


def parse_json_message(raw):
    text = raw.strip()
    if not text:
        return None
    if text.startswith('{'):
        return json.loads(text)
    events, data = [], []
    for line in text.splitlines():
        if line.startswith('data:'):
            data.append(line[5:].lstrip())
        elif not line.strip() and data:
            events.append('\n'.join(data))
            data = []
    if data:
        events.append('\n'.join(data))
    for event in events:
        try:
            return json.loads(event)
        except json.JSONDecodeError:
            continue
    raise NavError('unparseable MCP response: ' + text[:200])


def post(url, message, session_id=None, timeout=30):
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json, text/event-stream',
    }
    if session_id:
        headers['mcp-session-id'] = session_id
    req = urllib.request.Request(
        url, data=json.dumps(message).encode('utf8'), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, response.headers, response.read().decode('utf8', 'replace')
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf8', 'replace')[:300]
        raise NavError(f'HTTP {e.code} from {url}: {body}')
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise NavError(f'{url}: {e}')


class RiderClient:
    def __init__(self, url, session_id, server_info):
        self.url = url
        self.session_id = session_id
        self.server_info = server_info
        self.next_id = 1

    def call(self, tool, arguments, timeout):
        self.next_id += 1
        msg = {
            'jsonrpc': '2.0',
            'id': self.next_id,
            'method': 'tools/call',
            'params': {'name': tool, 'arguments': arguments},
        }
        _, _, raw = post(self.url, msg, self.session_id, timeout)
        response = parse_json_message(raw) or {}
        if response.get('error'):
            raise NavError(compact(response['error']))
        return response.get('result') or {}


def endpoint_candidates(project, explicit_url=None):
    candidates = []
    if explicit_url:
        candidates.append(explicit_url)
    env_url = os.environ.get('RIDER_MCP_URL')
    if env_url:
        candidates.append(env_url)
    for name in ('.devin/mcp_config.local.json', '.devin/mcp_config.json'):
        path = os.path.join(project, name)
        try:
            cfg = json.load(open(path, encoding='utf8'))
            url = (cfg.get('mcpServers') or {}).get('rider', {}).get('url')
            if url:
                candidates.append(url)
        except (OSError, ValueError):
            pass

    xml_roots = []
    home = os.path.expanduser('~')
    if sys.platform == 'darwin':
        xml_roots.append(os.path.join(home, 'Library/Application Support/JetBrains'))
    elif sys.platform.startswith('win'):
        xml_roots.append(os.path.join(os.environ.get('APPDATA', ''), 'JetBrains'))
    else:
        xml_roots.append(os.path.join(home, '.config/JetBrains'))
    for base in xml_roots:
        for path in glob.glob(os.path.join(base, 'Rider*/options/mcpServer.xml')):
            try:
                root = ET.parse(path).getroot()
                for option in root.iter('option'):
                    if option.get('name') == 'mcpServerPort' and option.get('value'):
                        candidates.append('http://127.0.0.1:' + option.get('value') + '/stream')
            except (OSError, ET.ParseError):
                pass
    candidates.append(DEFAULT_URL)

    seen, out = set(), []
    for url in candidates:
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


def connect(project, explicit_url=None, timeout=30):
    errors = []
    for url in endpoint_candidates(project, explicit_url):
        init = {
            'jsonrpc': '2.0',
            'id': 1,
            'method': 'initialize',
            'params': {
                'protocolVersion': PROTOCOL_VERSION,
                'capabilities': {},
                'clientInfo': CLIENT_INFO,
            },
        }
        try:
            _, headers, raw = post(url, init, timeout=min(5, timeout))
            response = parse_json_message(raw) or {}
            result = response.get('result') or {}
            server_info = result.get('serverInfo') or {}
            if 'Rider' not in (server_info.get('name') or ''):
                raise NavError('not a Rider MCP server: ' + compact(server_info))
            session_id = headers.get('mcp-session-id')
            note = {'jsonrpc': '2.0', 'method': 'notifications/initialized'}
            post(url, note, session_id, timeout=min(5, timeout))
            return RiderClient(url, session_id, server_info)
        except (NavError, ValueError) as e:
            errors.append(str(e))
    raise NavError('no live Rider MCP endpoint; tried ' + ' | '.join(errors[-4:]))


def payload(result):
    structured = result.get('structuredContent')
    if structured is not None:
        return structured
    texts = [item.get('text', '') for item in result.get('content') or []
             if item.get('type') == 'text']
    if len(texts) == 1:
        text = texts[0]
        try:
            return json.loads(text)
        except ValueError:
            return text
    if texts:
        return {'texts': texts}
    return {}


def error_payload(result):
    value = payload(result)
    if isinstance(value, str):
        return value
    return compact(value)


def call_payload(client, tool, args, timeout):
    result = client.call(tool, args, timeout)
    if result.get('isError'):
        raise NavError(error_payload(result))
    return payload(result)


def norm_path(path):
    return path.replace('\\', '/').rstrip('/')


def identifier_at(project, file_path, line, column):
    path = file_path if os.path.isabs(file_path) else os.path.join(project, file_path)
    try:
        lines = open(path, encoding='utf8').read().splitlines()
        text = lines[line - 1]
        m = re.match(r'[A-Za-z_][A-Za-z0-9_]*', text[max(0, column - 1):])
        return m.group(0) if m else ''
    except (OSError, IndexError):
        return ''


def candidate_summary(items):
    return [
        {'filePath': item.get('filePath'), 'line': item.get('startLine'),
         'column': item.get('startColumn')}
        for item in items[:8]
    ]


def resolve_symbol(client, project, symbol, ns):
    leaf = re.split(r'[.:]', symbol)[-1]
    args = {'q': leaf, 'rootFolder': project, 'limit': 20}
    if ns.path:
        args['paths'] = ns.path
    found = call_payload(client, 'search_symbol', args, ns.timeout)
    items = found.get('items') if isinstance(found, dict) else None
    if not items:
        raise NavError(f'symbol not found by search_symbol: {symbol}')
    if ns.file:
        wanted = norm_path(ns.file)
        items = [item for item in items
                 if norm_path(item.get('filePath', '')).endswith(wanted) or
                 norm_path(item.get('filePath', '')) == wanted]
        if not items:
            raise NavError(f'symbol {symbol} not found in {ns.file}')
    exact = [
        item for item in items
        if identifier_at(project, item.get('filePath', ''), item.get('startLine', 0),
                         item.get('startColumn', 0)) == leaf
    ]
    choices = exact or items
    if len(choices) != 1:
        raise NavError(
            f'ambiguous symbol {symbol}: {len(choices)} candidates '
            + compact(candidate_summary(choices)),
        )
    item = choices[0]
    return {
        'filePath': item.get('filePath'),
        'line': item.get('startLine'),
        'column': item.get('startColumn'),
    }


def with_common(args, ns):
    args['rootFolder'] = ns.root
    if getattr(ns, 'path', None):
        args['paths'] = ns.path
    if getattr(ns, 'limit', None):
        args['limit'] = ns.limit
    return args


def counted(value):
    if not isinstance(value, dict):
        return value
    out = {}
    if 'total' in value:
        out['total'] = value.get('total')
    elif isinstance(value.get('items'), list):
        if value.get('more'):
            out['returned'] = len(value['items'])
        else:
            out['total'] = len(value['items'])
    else:
        return value
    if value.get('more'):
        out['more'] = value.get('more')
    if value.get('note'):
        out['note'] = value.get('note')
    return out


def try_variants(client, tool, variants, ns):
    errors = []
    for variant in variants:
        args = with_common(variant, ns)
        result = client.call(tool, args, ns.timeout)
        if not result.get('isError'):
            value = payload(result)
            return counted(value) if ns.count else value, errors
        errors.append(error_payload(result))
    return None, errors


def find_symbolic(client, tool, ns):
    file_path = ns.file
    line = ns.line
    column = ns.column
    resolution_error = None
    if not file_path or (not line and not column):
        try:
            resolved = resolve_symbol(client, ns.root, ns.symbol, ns)
        except NavError as e:
            if str(e).startswith('ambiguous symbol'):
                raise
            resolution_error = e
            resolved = None
        if resolved:
            file_path = file_path or resolved['filePath']
            line = line or resolved.get('line')
            column = column or resolved.get('column')
    variants = []
    if file_path:
        base = {'filePath': file_path, 'symbolName': ns.symbol}
        if line:
            first = dict(base)
            first['line'] = line
            variants.append(first)
        if line and column:
            variants.append({'filePath': file_path, 'line': line, 'column': column})
        variants.append(base)

    value, errors = try_variants(client, tool, variants, ns) if variants else (None, [])
    if value is not None:
        return value

    # Rider 2026.3 can fail to identify an interface on its own declaration while
    # the solution model is still loading. Any usage is enough for identification;
    # keep that fallback inside the helper so it costs no model round-trips.
    if not ns.file:
        leaf = re.split(r'[.:]', ns.symbol)[-1]
        search_args = {'q': leaf, 'rootFolder': ns.root, 'limit': 12,
                       'paths': ns.path or ['**/*.cs']}
        try:
            found = call_payload(client, 'search_text', search_args, ns.timeout)
        except NavError:
            found = {}
        for item in (found.get('items') if isinstance(found, dict) else []) or []:
            occurrence_variants = [
                {'filePath': item.get('filePath'), 'symbolName': ns.symbol,
                 'line': item.get('startLine')},
                {'filePath': item.get('filePath'), 'line': item.get('startLine'),
                 'column': item.get('startColumn')},
            ]
            value, _ = try_variants(client, tool, occurrence_variants, ns)
            if value is not None:
                return value
    if errors:
        raise NavError(errors[-1])
    if resolution_error:
        raise resolution_error
    raise NavError('no identification variant available')


def add_symbolic(sub, name):
    p = sub.add_parser(name, help=f'{name} of a C# symbol')
    p.add_argument('symbol')
    p.add_argument('--file', dest='file')
    p.add_argument('--line', type=int)
    p.add_argument('--column', type=int)
    p.add_argument('--path', action='append', help='solution-relative glob; repeatable')
    p.add_argument('--limit', type=int)
    p.add_argument('--count', action='store_true', help='return only total/more/note')
    p.set_defaults(kind='symbolic', tool='find_' + ('implementations' if name == 'implementations' else 'usages'))


def build_parser():
    parser = argparse.ArgumentParser(
        description='Compact read-only Rider MCP navigation client')
    parser.add_argument('--project', '--root', dest='root', required=True,
                        help='Unity/Rider solution root (directory with .sln)')
    parser.add_argument('--url', help='explicit Rider MCP stream endpoint')
    parser.add_argument('--timeout', type=float, default=70,
                        help='tools/call timeout seconds (default 70)')
    parser.add_argument('--pretty', action='store_true')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('symbol', help='search symbol declarations')
    p.add_argument('query')
    p.add_argument('--path', action='append')
    p.add_argument('--limit', type=int)
    p.add_argument('--include-external', action='store_true')
    p.add_argument('--count', action='store_true')

    add_symbolic(sub, 'implementations')
    add_symbolic(sub, 'usages')

    p = sub.add_parser('info', help='quick documentation / symbol info')
    p.add_argument('--file', required=True)
    p.add_argument('--line', type=int, required=True)
    p.add_argument('--column', type=int, required=True)

    for name in ('text', 'regex'):
        p = sub.add_parser(name, help=name + ' search in project files')
        p.add_argument('query')
        p.add_argument('--path', action='append')
        p.add_argument('--limit', type=int)
        p.add_argument('--count', action='store_true')
    return parser


def main():
    parser = build_parser()
    ns = parser.parse_args()
    root = os.path.abspath(os.path.expanduser(ns.root))
    if not os.path.isdir(root):
        emit_error('arguments', f'project root is not a directory: {root}', ns.pretty)
        return 2
    ns.root = root
    try:
        client = connect(root, ns.url, ns.timeout)
        if ns.command == 'symbol':
            args = with_common({'q': ns.query}, ns)
            if ns.include_external:
                args['include_external'] = True
            value = call_payload(client, 'search_symbol', args, ns.timeout)
        elif ns.command in ('implementations', 'usages'):
            value = find_symbolic(client, ns.tool, ns)
        elif ns.command == 'info':
            args = with_common({
                'filePath': ns.file,
                'line': ns.line,
                'column': ns.column,
            }, ns)
            value = call_payload(client, 'get_symbol_info', args, ns.timeout)
        elif ns.command in ('text', 'regex'):
            tool = 'search_text' if ns.command == 'text' else 'search_regex'
            value = call_payload(client, tool, with_common({'q': ns.query}, ns), ns.timeout)
        else:
            raise NavError('unsupported command')
        if getattr(ns, 'count', False) and ns.command not in ('implementations', 'usages'):
            value = counted(value)
        print(compact(value, ns.pretty))
        return 0
    except NavError as e:
        emit_error('rider-mcp', e, ns.pretty)
        return 3
    except Exception as e:
        emit_error('internal', e, ns.pretty)
        return 4


if __name__ == '__main__':
    sys.exit(main())
