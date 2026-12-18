"""Check the fixed replay inputs, trace projection, and all private control edges."""
import hashlib
import json
import re
from pathlib import Path
from reference import replay_reference as replay

ROOT = Path(__file__).resolve().parent

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))

def source(path):
    text = (ROOT / path).read_text(encoding='utf-8')
    return re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', text, flags=re.S))

def formula(text, name):
    return re.search(r'(?m)^lemma '+name+r':\s*exists-trace\s*"([^"]+)"', text)[1]

def check_case(mode, case):
    original = source(f'base/combined_{mode}.spthy')
    guide = source(f'reference/guided_{mode}.spthy')
    selected = source(f'models/replay_{mode}_{case}.spthy')
    req = replay.require
    req(replay.HASHES[mode] == digest(ROOT / f'base/combined_{mode}.spthy'), 'Original model hash')
    decl = r'(?m)^(?:builtins|functions):[^\n]*'
    req(re.findall(decl, original) == re.findall(decl, selected), 'Function signature')
    res = r'(?m)^restriction (\w+):\s*"([^"]+)"'
    orig_limits = dict(re.findall(res, original))
    guide_limits = dict(re.findall(res, guide))
    limits = dict(re.findall(res, selected))
    req(all(guide_limits[k] == v for k, v in orig_limits.items()), 'Original restrictions')
    req(limits.pop('ReplayOneStart') == "All #i #j. ReplAt('p01') @ i & ReplAt('p01') @ j ==> #i = #j", 'Unique start')
    req(limits == guide_limits, 'Guided restrictions')
    target = 'P_path_both' if case == 'normal' else 'healed_cached_revoke'
    strong = formula(guide, target+'_guided')
    old_vars, old_body = formula(original, target).split('. ', 1)
    new_vars, new_body = strong.split('. ', 1)
    req(set(old_vars.split()) <= set(new_vars.split()) and new_body.startswith(old_body+' & '), 'Strong formula')
    req(formula(selected, target+'_replay') == strong, 'Witness formula')
    schedule = replay.schedule(case)
    originals = {n:replay.build_rule(original,n) for n,_ in schedule}
    real = replay.replay(originals, schedule)
    replay.check_trace(mode,case,real)
    req(json.loads(json.dumps(real)) == load(f'reference/trace_{mode}_{case}.json'), 'Archived trace')
    names = re.findall(r'(?m)^rule (\w+):', selected)
    req(names == [f"Replay{s['i']:02d}_{s['rule']}" for s in real], 'Rule order')
    edge = []
    carry = {}
    for row, name in zip(real, names):
        i = row['i']
        derived = replay.build_rule(selected, name)
        bindings = {**row['substitution'], **carry}
        projected = []
        extra = []
        for side in derived:
            projected.append([t for t in side if not t[0].startswith('Repl')])
            extra.append([replay.substitute(t,bindings) for t in side if t[0].startswith('Repl')])
        req(tuple(projected) == originals[row['rule']], f'Erasure at step {i}')
        before, marks, after = extra
        req(before == edge and marks == [('ReplAt',f"'p{i:02d}'")], f'Control input at {i}')
        if i < len(real):
            req(len(after) == 1 and after[0][0] == f'ReplFlow{i:02d}' and replay.ground(after[0]), f'Control output at {i}')
        else:
            req(after == [], 'Last control output')
        edge = after
        for k,v in row['substitution'].items():
            if k.startswith('~'):
                carry['replayK'+v.split('-')[1]] = v
    return dict(projected_rules=len(real),ground_replay=True,control_edges=len(real)-1,public_inputs=sum(len(r['public_inputs']) for r in real),formula=target)

def check():
    for path, expected in load('input_sha256.json').items():
        replay.require(digest(ROOT/path) == expected, 'SHA mismatch: '+path)
    return {f'{m}_{k}':check_case(m,k) for m in 'BA' for k in ('normal','revoked')}
