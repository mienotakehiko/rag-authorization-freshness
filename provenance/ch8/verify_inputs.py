"""Offline audit of the supplied, pinned inputs and four archived concrete runs."""
from collections import deque
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parent
def load(path):return json.loads((ROOT/path).read_text())
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def require(ok,detail):
    if not ok:raise ValueError(detail)
def text(path):return (ROOT/path).read_text()
def facts(part):
    return [(f,*[a.strip() for a in args.split(',')]) for f,args in re.findall(r'(\w+)\(([^()]*)\)',part)]
def small(policy):
    rules=[(name,facts(a),facts(b),facts(c)) for name,a,b,c in re.findall(r'rule (\w+):\s*\[(.*?)\]\s*--\[(.*?)\]->\s*\[(.*?)\]',policy,re.S)]
    require(len(rules)==policy.count('\nrule '),'unsupported policy syntax')
    # One fresh request token. No further requests/non-policy messages are generated.
    seed=((('Fr','request1'),),(),False,());seen={seed};todo=deque([seed])
    stale=offline=edges=0;normal=interval=False
    def instantiate(f,env):return tuple(env.get(x,x) for x in f)
    def matches(pre,state,env):
        if not pre:yield state,env;return
        name,*args=pre[0]
        for i,f in enumerate(state):
            if name!=f[0] or len(args)!=len(f)-1:continue
            bindings=dict(env)
            for a,b in zip(args,f[1:]):
                if a.startswith("'") and a!=b or a in bindings and bindings[a]!=b:break
                if not a.startswith("'"):bindings[a]=b
            else:yield from matches(pre[1:],state[:i]+state[i+1:],bindings)
    while todo:
        state,rev,down,both=todo.popleft()
        for name,pre,actions,post in rules:
            for remaining,env in matches(pre,state,{}):
                act=[instantiate(f,env) for f in actions];edges+=1
                added=[instantiate(f,env) for f in post]
                require(all(x=='request1' or x.startswith("'") for f in added+act for x in f[1:]),'unbound symbolic value')
                inputs={f[3] for f in act if f[0]=='Input'}
                stale+=bool(inputs.intersection(rev))
                offline+=bool(down and any(f[0]=='GeneratorCalled' for f in act))
                interval|=name=='Commit_AB' and "'A'" in inputs.intersection(rev)
                workers=set(both)
                if inputs=={"'A'","'B'"}:workers.update(f[4] for f in act if f[0]=='Input')
                revoked=set(rev)|{f[3] for f in act if f[0]=='Revoked'}
                unavailable=down or any(f[0]=='Unavailable' for f in act)
                normal|=len(workers)==2 and not revoked and not unavailable
                nxt=(tuple(sorted((*remaining,*added))),tuple(sorted(revoked)),unavailable,tuple(sorted(workers)))
                if nxt not in seen:seen.add(nxt);todo.append(nxt)
    return dict(reachable_states=len(seen),enabled_transitions=edges,stale_transitions=stale,offline_call_transitions=offline,normal_both=normal,split_interval_possible=interval)
def rules(s):
    s=re.sub(r'/\*.*?\*/','',s,flags=re.S);s=re.sub(r'(?m)//.*','',s)
    return {name:re.sub(r'\s+','',body) for name,body in re.findall(r'(?ms)^rule (\w+):\s*(.*?)(?=^rule |^restriction |^lemma |^end\s*$|\Z)',s)}
def restrictions(s):return dict(re.findall(r'(?m)^restriction (\w+):\s*"([^"]+)"',s))
def original_lemma(s,n):
    found=re.search(r'(?m)^lemma '+n+r':\s*exists-trace\s*"([^"]+)"',s)
    require(found,n);return found[1]
def audit_trace(path,scenario):
    trace=load(path)
    events=[(v['i'],a) for v in trace for a in v['actions']]
    def at(name):return [(i,f[1:]) for i,f in events if f[0]==name]
    def only(lst):require(len(lst)==1,'expected one event, got '+repr(lst));return lst[0]
    oldi,(old,)=only(at('RevealNode'));up,(old2,new)=only(at('FS_Update'))
    a,(_,na)=only(at('S5_Alice_syncW'));b,(nb,)=only(at('S5_Bob_syncW'));send,(r,u)=only(at('Searched'))
    require(old==old2 and na==nb==new and oldi<up<a<b<send and old!=new and u=="'reader'",'P premise')
    require(any(i==send and req==r and ns==new for i,(req,m,ns) in at('RagPayload')),'fresh send')
    require(all(x!=[new] for i,x in at('RevealNode')),'new-state non-exposure')
    stores={w:i for i,(req,w) in at('Stored') if req==r}
    inputs=[(i,f,w) for i,(req,reader,f,w) in at('Input') if req==r and reader==u]
    target="'A'" if scenario=='normal' else "'B'"
    i1=only([i for i,f,w in inputs if f==target and w=="'W1'"])
    i2=only([i for i,f,w in inputs if f==target and w=="'W2'"])
    c,d=stores["'W1'"],stores["'W2'"]
    require(send<c<d<i1<i2 and not at('Unavailable'),'guided order')
    if scenario=='normal':require(not at('Revoked'),'normal')
    else:
        v,data=only(at('Revoked'));require(data==[r,u,"'A'"] and d<v<i1,'pre-input revocation')
    return dict(steps=len(trace),send=send,stores=[c,d],worker_inputs=[i1,i2],matches_guided_conditions=True)
def check():
    for p,h in load('input_sha256.json').items():require(digest(ROOT/p)==h,'SHA mismatch: '+p)
    atomic=small(text('base/q_B.spthy'));split=small(text('models/q_split.spthy'))
    require(atomic['normal_both'] and split['normal_both'] and atomic['stale_transitions']==0 and split['stale_transitions']>0 and split['split_interval_possible'],'E1 offline audit')
    b=text('base/combined_B.spthy');base_rules=rules(b)
    for n in ('Q_fresh','Q_available'):
        s=text('models/B_induct_'+n+'.spthy');erased=re.sub(r'\s*,\s*E2PolicyOut\([^)]*\)(?=\s*\]\->)','',s)
        require(rules(erased)==base_rules and restrictions(s)==restrictions(b),'E2 erasure')
    tr={}
    for mode in 'AB':
        orig=text('base/combined_'+mode+'.spthy');g=text('models/guided_'+mode+'.spthy')
        require(rules(orig)==rules(g) and len(rules(g))==37,'E3 rules')
        rs=restrictions(g);require('E3_single_request' in rs,'missing request restriction')
        del rs['E3_single_request'];require(rs==restrictions(orig),'E3 old restrictions')
        for n,label in [('P_path_both','normal'),('healed_cached_revoke','revoked')]:
            prefix,body=original_lemma(orig,n).split('. ',1)
            gp,gb=original_lemma(g,n+'_guided').split('. ',1)
            require(set(prefix.split())<=set(gp.split()) and gb.startswith(body+' & '),'E3 formula not a strengthening')
            tr[mode+'_'+label]=audit_trace('reference/trace_'+mode+'_'+label+'.json',label)
    return dict(method='Python finite symbolic policy enumeration and archived concrete action audit; no Tamarin invocation',E1_atomic=atomic,E1_split=split,E2_instrumentation_erases_to_input=True,E3_original_rules_and_formulas_checked=True,E3_reference_actions=tr)
if __name__=='__main__':print(json.dumps(check(),indent=2))
