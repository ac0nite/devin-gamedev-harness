#!/usr/bin/env python3
"""MCP stdio server exposing harness audit checks as tools.

Newline-delimited JSON-RPC 2.0 (MCP stdio transport). No dependencies.
Registered via .devin/mcp_config.json in this repository.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit  # noqa: E402

TOOLS = [
    {
        'name': 'validate',
        'description': 'Structural audit of the harness repo: manifests, catalog '
            'consistency, skill frontmatter, hooks.json events/matchers/scripts, '
            '.meta coverage, GUID duplicates, orphan references. Returns errors/warnings.',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'freshness',
        'description': 'Check lib-* plugins against upstream GitHub tags: documented '
            'version in SKILL.md vs latest tag, with severity (major/minor/patch). '
            'Network-dependent (git ls-remote). Quiet report: only outdated/skip lines.',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'meta_audit',
        'description': 'Unity .meta integrity: missing metas, orphan metas '
            '(meta without file), duplicate GUIDs across the repo.',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'budget',
        'description': 'Static context budget report: per-plugin AGENTS.md bytes, '
            'always_on rules count/bytes, skill/subagent description lengths '
            '(top-5), and profile totals (P-default/P-rider/P-full) with ~token '
            'estimate (bytes/4 latin, /2.5 cyrillic).',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'collect_claims',
        'description': 'Extract imperative rules (must/never/запрещено/всегда) from '
            'all shipped .md files as JSON [{file,line,text}]. Use for semantic '
            'contradiction review: group by topic and judge consistency yourself.',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'claims_diff',
        'description': 'Compare a plain claims export (file:line: text) with another '
            'export or the live tree by exact (file, text) pairs, ignoring line '
            'numbers. Reports lost/new/duplicated pairs and totals; FAIL means '
            'semantic review is needed, not necessarily a rule regression.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'base_file': {'type': 'string',
                              'description': 'Path to the base claims export inside the repository'},
                'current_file': {'type': 'string',
                                 'description': 'Optional path to the current claims export inside '
                                 'the repository; omitted means live collect_claims'},
            },
            'required': ['base_file'],
        },
    },
]


def tool_result(text, is_error=False):
    result = {'content': [{'type': 'text', 'text': text}]}
    if is_error:
        result['isError'] = True
    return result


def call_tool(name, arguments=None):
    arguments = arguments or {}
    if name == 'validate':
        rep = audit.run_validate()
        lines = ['ERROR ' + e for e in rep['errors']] + ['WARN  ' + w for w in rep['warnings']]
        lines.append(f'{len(rep["errors"])} errors, {len(rep["warnings"])} warnings')
        return tool_result('\n'.join(lines))
    if name == 'freshness':
        return tool_result(audit.run_freshness())
    if name == 'meta_audit':
        errors, warnings = audit.check_meta()
        lines = ['ERROR ' + e for e in errors] + ['WARN  ' + w for w in warnings]
        lines.append(f'{len(errors)} errors, {len(warnings)} warnings')
        return tool_result('\n'.join(lines))
    if name == 'budget':
        return tool_result(audit.check_budget())
    if name == 'collect_claims':
        return tool_result(json.dumps(audit.collect_claims(), ensure_ascii=False, indent=1))
    if name == 'claims_diff':
        base_file = arguments.get('base_file')
        if not base_file:
            return tool_result('ERROR missing required argument: base_file', is_error=True)
        try:
            report, failed = audit.run_claims_diff(base_file, arguments.get('current_file') or None)
        except ValueError as e:
            return tool_result('ERROR ' + str(e), is_error=True)
        return tool_result(report, is_error=failed)
    raise ValueError(f'unknown tool {name}')


FRAMED = False


def respond(msg_id, result=None, error=None):
    msg = {'jsonrpc': '2.0', 'id': msg_id}
    if error is not None:
        msg['error'] = error
    else:
        msg['result'] = result
    body = json.dumps(msg, ensure_ascii=False)
    if FRAMED:
        sys.stdout.write(f'Content-Length: {len(body)}\r\n\r\n' + body)
    else:
        sys.stdout.write(body + '\n')
    sys.stdout.flush()


def _messages():
    """Yield parsed JSON-RPC messages; supports newline-delimited JSON and
    Content-Length framed transport."""
    global FRAMED
    buf = sys.stdin.buffer
    while True:
        line = buf.readline()
        if not line:
            return
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith(b'content-length:'):
            try:
                length = int(stripped.split(b':', 1)[1])
            except ValueError:
                continue
            buf.readline()  # blank line after headers
            body = buf.read(length)
            FRAMED = True
            yield body
        else:
            yield stripped


def main():
    for raw in _messages():
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        method = req.get('method', '')
        msg_id = req.get('id')
        if msg_id is None:  # notification — no response
            continue
        try:
            if method == 'initialize':
                respond(msg_id, {
                    'protocolVersion': req.get('params', {}).get('protocolVersion', '2024-11-05'),
                    'capabilities': {'tools': {}},
                    'serverInfo': {'name': 'harness-check', 'version': '0.1.0'},
                })
            elif method == 'ping':
                respond(msg_id, {})
            elif method == 'tools/list':
                respond(msg_id, {'tools': TOOLS})
            elif method == 'tools/call':
                params = req.get('params', {})
                respond(msg_id, call_tool(params.get('name', ''), params.get('arguments') or {}))
            else:
                respond(msg_id, error={'code': -32601, 'message': f'method not found: {method}'})
        except Exception as e:
            respond(msg_id, error={'code': -32603, 'message': str(e)})


if __name__ == '__main__':
    main()
