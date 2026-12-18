"""Static checks on the packaged originals and the four supplied replay paths."""
import hashlib
import json
import re
from pathlib import Path
from reference import replay_reference as replay

ROOT = Path(__file__).resolve().parent
CASES = ('A_offline', 'B_between', 'A_between', 'B_offline')

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _hash_old(f)

def _hash_old(stream):
    h=hashlib.sha256()
    for part in iter(lambda: stream.read(1<<20),b''):
        h.update(part)
    return h.hexdigest()

def load(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))

def source(path):
    txt=Path(path).read_text(encoding='utf-8-sig')
    return re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',txt,flags=re.S))

def check_archived_formula(model, trace, case):
    events=[(row['i'],a) for row in trace for a in row['actions']]
    def args(label):
        return next(a[1:] for _,a in events if a[0]==label)
    old,new=args('FS_Update')
    request,payload,_=args('RagPayload')
    bindings={'ps_old':old,'ps_new':new,'r':request,'m':payload,'g':args('S5_Alice_syncW')[0]}
    times=dict(h=17,u=18,a=19,b=20,s=21,c=24,d=25)
    times.update(dict(i=26,v=27,j=28) if case=='between' else dict(x=26,i=27,j=28))
    def holds(expr,free):
        m=re.fullmatch(r"(\w+)\(([^()]*)\) @ (\w+)",expr)
        if not m:raise ValueError('Unsupported event clause: '+expr)
        label,params,t=m.groups()
        for i,action in events:
            if action[0]!=label or (t not in free and times[t]!=i):continue
            env=dict(bindings)
            matched=True
            for k,value in zip(params.split(','),action[1:]):
                if k.startswith("'"):expected=k
                elif k in free:expected=env.setdefault(k,value)
                else:expected=env[k]
                if expected!=value:matched=False
            if matched and len(params.split(','))==len(action)-1:return True
        return False
    formula=re.search(r'(?m)^lemma\s+\w+:\s*exists-trace\s*"([^"]+)"',model)[1]
    for expr in formula.split('. ',1)[1].split(' & '):
        if expr.startswith('not (Ex '):
            vars_,body=expr[8:-1].split('. ',1)
            ok=not holds(body,{v.lstrip('#') for v in vars_.split()})
        elif ' < ' in expr:
            left,right=expr.split(' < ')
            ok=times[left[1:]]<times[right[1:]]
        else:ok=holds(expr,set())
        replay.require(ok,'Archived trace fails formula clause: '+expr)

def verify_projection(path, mode, case, check_formula=False):
    req=replay.require
    orig=source(ROOT/'base'/f'combined_{mode}.spthy')
    model=source(path)
    decl=r'(?m)^(?:builtins|functions):[^\n]*'
    compact=lambda x: re.sub(r'\s+','',x)
    req(list(map(compact,re.findall(decl,orig)))==list(map(compact,re.findall(decl,model))),'function declarations')
    decls=r'(?m)^restriction\s+(\w+):\s*"([^"]+)"'
    limits={k:compact(v) for k,v in re.findall(decls,model)}
    for k,v in re.findall(decls,orig):req(limits.get(k)==compact(v),'missing original restriction: '+k)
    schedule=replay.schedule(case)
    rules={n:replay.build_rule(orig,n) for n,_ in schedule}
    trace=replay.replay(rules,schedule)
    summary=replay.check_trace(mode,case,trace)
    summary['control_edges']=len(trace)-1
    summary['public_inputs']=sum(len(r['public_inputs']) for r in trace)
    req(json.loads(json.dumps(trace))==load(f'reference/trace_{mode}_{case}.json'),'archived trace differs')
    names=re.findall(r'(?m)^rule\s+(\w+):',model)
    req(len(names)==len(trace),'number of rules')
    carry={}; edge=[]
    for row,name in zip(trace,names):
        i=row['i']
        parsed=replay.build_rule(model,name)
        projected=[]; extra=[]
        for side in parsed:
            projected.append([v for v in side if not v[0].startswith('Repl')])
            extra.append([replay.substitute(v,{**row['substitution'],**carry}) for v in side if v[0].startswith('Repl')])
        req(tuple(projected)==rules[row['rule']],f'base rule projection at {i}')
        before, marks, after=extra
        req(before==edge and marks==[('ReplAt',f"'p{i:02d}'")], f'control inputs at {i}')
        if i<len(trace):req(len(after)==1 and after[0][0]==f'ReplFlow{i:02d}' and replay.ground(after[0]), f'control output at {i}')
        else:req(not after,'control output at last position')
        edge=after
        for k,v in row['substitution'].items():
            if k.startswith('~'):carry['replayK'+v.split('-')[1]]=v
    if check_formula:
        check_archived_formula(model,trace,case)
        summary['archived_trace_satisfies_formula']=True
    return summary

def check():
    for path,h in load('input_sha256.json').items():
        replay.require(digest(ROOT/path)==h,'SHA-256 mismatch: '+path)
    results={}
    for name in CASES:
        mode,case=name.split('_')
        results[name]=verify_projection(ROOT/'models'/f'replay_{name}.spthy',mode,case,check_formula=True)
    return {'method':'static checks; no Tamarin invocation','source':'supplied_report_templates','models':results}
