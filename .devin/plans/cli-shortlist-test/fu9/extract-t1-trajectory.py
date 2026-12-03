#!/usr/bin/env python3
"""Извлекает траекторию выбора инструмента из events-лога acp-bench.

Использование:
    python3 extract-t1-trajectory.py <events-label-or-path> [...]

Для каждого лога печатает:
  - хронологию tool calls (skill / exec / read) с усечёнными командами;
  - моменты: вызов скилла unity-cli-live-workflow, первое касание
    cli-command-shortlist.md, первый live-read (unity command ...),
    первый eval и первый get_fields;
  - полную цепочку reasoning (agent_thought_chunk) — главный источник
    для root-cause: агенты проговаривают, почему выбирают eval или
    команду, и ссылаются ли они на формулировку гейта.

Логи лежат в /Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-<label>.jsonl
"""
import json
import sys
from pathlib import Path

LOGS = Path('/Users/andrey.sachuk/BattleCity/Logs/cli-shortlist')


def load(path):
    events = []
    with open(path) as f:
        for line in f:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def analyze(path):
    events = load(path)
    thoughts = []
    tools = []  # (seq, kind, title, raw)
    seq = 0
    for ev in events:
        upd = ev.get('params', {}).get('update', {}) or {}
        su = upd.get('sessionUpdate')
        if su == 'agent_thought_chunk':
            c = upd.get('content', {})
            if isinstance(c, dict):
                thoughts.append(c.get('text', ''))
        elif su == 'tool_call':
            seq += 1
            meta = upd.get('_meta', {})
            kind = meta.get('cognition.ai/inferenceToolName', '?')
            raw = upd.get('rawInput', {})
            raw_s = json.dumps(raw, ensure_ascii=False)
            tools.append((seq, kind, upd.get('title', ''), raw_s))

    thought_text = ''.join(thoughts)

    def first_touch(pred):
        for s, k, t, r in tools:
            if pred(k, t, r):
                return s
        return None

    def is_shortlist(k, t, r):
        return 'cli-command-shortlist' in (t + r)

    def is_live_read(k, t, r):
        return k == 'exec' and 'unity command' in r

    def is_eval(k, t, r):
        return k == 'exec' and 'script eval' in r.replace('\\', '')

    def is_get_fields(k, t, r):
        return k == 'exec' and 'get_fields' in r

    def is_skill(k, t, r):
        return k == 'skill'

    print(f'## {path.stem}')
    print()
    print('Моменты (seq = порядковый номер tool call):')
    print(f'  skill invocation:        {first_touch(is_skill)}')
    print(f'  shortlist touched:       {first_touch(is_shortlist)}')
    print(f'  first live unity call:   {first_touch(is_live_read)}')
    print(f'  first script eval:       {first_touch(is_eval)}')
    print(f'  first get_fields:        {first_touch(is_get_fields)}')
    print()
    print('Хронология tool calls:')
    for s, k, t, r in tools:
        detail = r[:200] if k == 'exec' else r[:120]
        print(f'  [{s:02d}] {k:8} {t[:60]} :: {detail}')
    print()
    print('Reasoning (agent_thought_chunk, полностью):')
    print()
    print(thought_text if thought_text else '(нет thought-событий в логе)')
    print()
    print('-' * 78)
    print()


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    for a in args:
        p = Path(a)
        if not p.exists():
            p = LOGS / f'events-{a}.jsonl'
        if not p.exists():
            print(f'not found: {a}', file=sys.stderr)
            continue
        analyze(p)


if __name__ == '__main__':
    main()
