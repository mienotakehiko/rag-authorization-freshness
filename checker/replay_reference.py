"""Ground replay and per-request policy enumeration for two SHA-pinned theories only."""
import csv
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
import re

HASHES = {"A":"0b43eabec578d12097deb7b0a9c5d79d28a13bc4dd9d44df4f7ba44ce313f4dc",
          "B":"b872896104a6f25b8dd019673ce40dc7255556701f8f9df0e05954a5b0b63ccd"}
PREFIX = """AS_Setup Alice_LTK Bob_generates_kp Charlie_generates_kp AS_validates_Bob_kp
AS_validates_Charlie_kp Alice_resolution_key Bob_resolution_key S1_Alice_creates_group
S2_Alice_invites_Bob S2_Bob_joins S3_Bob_update S3_Alice_receives_commit S4_Alice_invites_Charlie
S4_Charlie_joins S4_Bob_syncs Reveal_NodeState S5_Charlie_update S5_Alice_sync S5_Bob_sync
RAG_Distribute RAG_Decode_W1 RAG_Decode_W2 RAG_Store RAG_Store""".split()
# Each recipe selects an earlier public Out. Only RAG uses a pair projection.
RECIPES = {"S2_Alice_invites_Bob":"Bob_generates_kp", "S2_Bob_joins":"S2_Alice_invites_Bob",
           "S3_Alice_receives_commit":"S3_Bob_update","S4_Alice_invites_Charlie":"Charlie_generates_kp",
           "S4_Charlie_joins":"S4_Alice_invites_Charlie","S5_Alice_sync":"S5_Charlie_update",
           "S5_Bob_sync":"S5_Charlie_update","RAG_Decode_W1":"RAG_Distribute","RAG_Decode_W2":"RAG_Distribute"}
def require(ok, message):
    if not ok:
        raise ValueError(message)

def terms(s):
    lex=r"'[^']*'|!?~?[a-zA-Z][a-zA-Z0-9_]*|[<>,()]"
    tokens=re.findall(lex,s)
    require("".join(tokens)==re.sub(r"\s+","",s),"unsupported term syntax")
    pos=0
    def sequence(stop):
        nonlocal pos
        values=[]
        while pos<len(tokens) and tokens[pos]!=stop:
            if values:
                require(tokens[pos]==",","missing comma"); pos+=1
            values.append(term())
        if stop:
            require(pos<len(tokens) and tokens[pos]==stop,"missing "+stop); pos+=1
        return values
    def term():
        nonlocal pos
        t=tokens[pos];pos+=1
        if t=="<":
            parts=sequence(">")
            require(len(parts)>=2,"a pair requires at least 2 terms")
            result=parts.pop()
            for part in reversed(parts): result=("pair",part,result)
            return result
        if pos<len(tokens) and tokens[pos]=="(":
            pos+=1
            return (t,*sequence(")"))
        return t if t.startswith("'") or t=="true" else ("var",t)
    return sequence(None)

def build_rule(s,name):
    blocks=re.findall(r"(?ms)^rule "+re.escape(name)+r":\s*(.*?)\[([^\]]*)\]\s*--\[([^\]]*)\]->\s*\[([^\]]*)\]",s)
    require(len(blocks)==1,"rule "+name)
    lets,pre,acts,post=blocks[0]
    macros={}
    if lets.strip():
        require(lets.strip().startswith("let ") and lets.strip().endswith("in"),"let syntax")
        for key,expr in re.findall(r"(\w+)\s*=\s*(.*?)(?=\s+\w+\s*=|\s+in\b)",lets,re.S):
            parsed=terms(expr);require(len(parsed)==1,"let: "+key)
            macros[key]=substitute(parsed[0],macros)
    return tuple([substitute(t,macros) for t in terms(txt)] for txt in (pre,acts,post))

def substitute(t,env):
    if isinstance(t,str):return t
    if t[0]=="var":return env.get(t[1],t)
    tag=t[0];args=[substitute(v,env) for v in t[1:]]
    if tag=="adec":
        c,k=args
        if isinstance(c,tuple) and c[0]=="aenc" and c[2]==("pk",k):return c[1]
    elif tag=="verify":
        sig,m,key=args
        if isinstance(sig,tuple) and sig[0]=="sign" and sig[1]==m and ("pk",sig[2])==key:return "true"
    return (tag,*args)

def ground(t):
    return isinstance(t,str) or (t[0]!="var" and all(ground(x) for x in t[1:]))
def bind(pat,value,env):
    if isinstance(pat,str):return pat==value
    if pat[0]=="var":return env.setdefault(pat[1],value)==value
    return (isinstance(value,tuple) and pat[0]==value[0] and len(pat)==len(value)
            and all(bind(a,b,env) for a,b in zip(pat[1:],value[1:])))
def atom(s):return "'"+s+"'"

def load_models(root):
    models={}
    for mode,sha in HASHES.items():
        data=(root/"models"/("combined_"+mode+".spthy")).read_bytes()
        require(sha256(data).hexdigest()==sha,"original model hash: "+mode)
        text=re.sub(r"//[^\n]*","",re.sub(r"/\*.*?\*/","",data.decode(),flags=re.S))
        restrictions=re.findall(r'^restriction\s+(\w+):\s*"([^"]+)"',text,re.M)
        require(restrictions==[("eq_check","All x y #i. Eq(x,y) @ i ==> x = y")],"restriction scope")
        models[mode]={n:build_rule(text,n) for n in re.findall(r"^rule (\w+):",text,re.M)}
    return models

def schedule(kind):
    steps=[(n,None) for n in PREFIX[:-2]]+[("RAG_Store","W1"),("RAG_Store","W2")]
    tails={"normal":[("Use_AB_up","W1"),("Use_AB_up","W2")],
           "revoked":[("RevokeA",None),("Use_B_up","W1"),("Use_B_up","W2")],
           "between":[("Use_AB_up","W1"),("RevokeA",None),("Use_B_up","W2")],
           "offline":[("LoseAuthority",None),("Use_AB_down","W1"),("Use_AB_down","W2")]}
    return steps+tails[kind]

def replay(rules,steps):
    facts=Counter(); outputs={}; trace=[]; fresh=0
    for i,(name,w) in enumerate(steps,1):
        pre,acts,post=rules[name]
        rows=[({"w":atom(w)} if w else {},facts.copy())]
        network=[]
        for pat in pre:
            if pat[0]=="Fr":
                require(pat[1][0]=="var" and pat[1][1].startswith("~"),"fresh sort")
                fresh+=1
                for env,_ in rows:
                    require(pat[1][1] not in env,"fresh name rebound")
                    env[pat[1][1]]=f"fresh-{fresh}"
                continue
            if pat[0]=="In":
                origin=RECIPES[name];src,value=outputs[origin];projection=[]
                if origin=="RAG_Distribute":
                    require(value[0]=="pair","wire pair");value=value[2];projection=[2]
                network.append(dict(out_step=src,projection=projection,value=value))
                matches=[(env,st) for env,st in rows if bind(pat[1],value,env)]
            else:
                matches=[]
                for env,st in rows:
                    for f,count in st.items():
                        trial=env.copy()
                        if count>0 and bind(pat,f,trial):
                            remain=st.copy()
                            if not f[0].startswith("!"):remain[f]-=1
                            matches.append((trial,remain))
            rows=matches
        require(len(rows)==1,f"{i} {name}: expected one ground instantiation; found {len(rows)}")
        env,facts=rows[0]
        lhs,actions,rhs=[[substitute(t,env) for t in side] for side in (pre,acts,post)]
        require(all(ground(t) for t in lhs+actions+rhs),"unbound variable in "+name)
        for a in actions:
            if a[0]=="Eq":require(a[1]==a[2],"Eq restriction in "+name)
        for f in rhs:
            if f[0]=="Out":outputs[name]=(i,f[1])
            elif f[0].startswith("!"):facts[f]=1
            else:facts[f]+=1
        trace.append(dict(i=i,rule=name,substitution=env,premises=lhs,actions=actions,results=rhs,public_inputs=network))
    return trace

def check_trace(mode,kind,trace):
    def events(name):
        return [(t["i"],a[1:]) for t in trace for a in t["actions"] if a[0]==name]
    def unique(name):
        x=events(name);require(len(x)==1,name);return x[0]
    h,(old,)=unique("RevealNode");u,(p,n)=unique("FS_Update")
    a,(_,na)=unique("S5_Alice_syncW");b,(nb,)=unique("S5_Bob_syncW")
    payload=events("RagPayload"); require(len(payload)==2,"payload count")
    s,(r,x,nx)=payload[0];t,(r2,y,ny)=payload[1]
    require(old==p and p!=n and n==na==nb==nx==ny and r==r2 and x!=y,"epoch/request/payload")
    require(h<u<min(a,b) and max(a,b)<s==t,"send chronology")
    stored=events("Stored")
    require(len(stored)==2 and {z for _,z in stored}=={(r,atom("W1")),(r,atom("W2"))}
            and min(i for i,_ in stored)>s,"cache chronology")
    revoke=events("Revoked"); down=events("Unavailable")
    def phase(name):
        return [s["i"] for s in trace if s["rule"].startswith("Use_")]
    uses=phase("Use_")
    require(len(uses)==2 and uses[0]>max(i for i,_ in stored),"uses")
    if kind in ("revoked","between"):
        require(len(revoke)==1 and revoke[0][1]==(r,atom("reader"),atom("A")),"wrong revocation")
        k=revoke[0][0]
        require((max(i for i,_ in stored)<k<uses[0]) if kind=="revoked" else uses[0]<k<uses[1],"revoke order")
    else:require(not revoke,"unexpected revoke")
    if kind=="offline":
        require(len(down)==1 and down[0][1]==(r,) and max(i for i,_ in stored)<down[0][0]<uses[0],"outage order")
    else:require(not down,"unexpected outage")
    receipts=[]
    for j,w in enumerate(("W1","W2")):
        ids=[]
        for idx,(q,user,f,worker) in events("Input"):
            require(q==r and user==atom("reader") and worker in (atom("W1"),atom("W2")),"input identity")
            if worker==atom(w):
                require(idx==uses[j],"input time");ids.append(f.strip("'"))
        got="".join(ids) or "-"
        want="AB"
        if mode=="B":
            if kind=="offline":want="-"
            if kind=="revoked" or (kind=="between" and w=="W2"):want="B"
        require(got==want,f"expected {want} got {got}")
        for event,expected in [("GeneratorCalled",got!="-"),("Rejected",got=="-")]:
            seen=[i for i,z in events(event) if z==(r,atom(w))]
            require(seen==([uses[j]] if expected else []),event)
        receipts.append(got)
    return dict(mode=mode,scenario=kind,rule_steps=len(trace),W1=receipts[0],W2=receipts[1])

def save_table(path,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter="\t");w.writeheader();w.writerows(rows)
def policy_graph(mode,rules):
    init=rules["RAG_Distribute"]
    initial=("Policy","r",atom("AB"),atom("up"))
    require(("Fr",("var","~r")) in init[0],"request freshness")
    require([t for t in init[2] if t[0]=="Policy"]==[("Policy",("var","~r"),atom("AB"),atom("up"))],"policy initialization")
    relevant={"Revoked","Unavailable","Input","GeneratorCalled","Rejected"}
    policy_rules={name:(pre,act,out) for name,(pre,act,out) in rules.items()
                  if any(t[0]=="Policy" for t in pre+out) or any(t[0] in relevant for t in act)}
    expected={"RAG_Distribute","RevokeA","RevokeB","LoseAuthority"} | {
        f"Use_{p}_{a}" for p in ("AB","A","B") for a in ("up","down")}
    require(set(policy_rules)==expected,"policy action coverage")
    require(not any(t[0] in relevant for t in init[1]),"init emits monitored event")
    decoders=set()
    for name,(pre,act,out) in rules.items():
        for f in out:
            if f[0]=="Decoded":
                require(f[1] in {atom("W1"),atom("W2")},"decoder worker");decoders.add(f[1])
            if f[0]=="Cached":
                require(name=="RAG_Store" and f==("Cached",("var","r"),("var","w")) and
                        any(t[0]=="Decoded" and t[1]==("var","w") for t in pre),"cache provenance")
    require(len(decoders)==2,"expected both workers")
    # A monitor remembers prior events independently of Policy's current arguments.
    start=(initial,frozenset(),False);seen={start};todo=deque([start]);edges=[]
    while todo:
        state,revoked,past_down=todo.popleft()
        for name,(pre,act,out) in policy_rules.items():
            if name=="RAG_Distribute":continue
            gate=name.startswith("Use_")
            require([t[0] for t in pre]==(["Cached","Policy"] if gate else ["Policy"])
                    and [t[0] for t in out]==["Policy"],"policy guard/source "+name)
            if gate:require(pre[0]==("Cached",("var","r"),("var","w")),"guard "+name)
            for worker in (("W1","W2") if gate else ("",)):
                env={"w":atom(worker)} if worker else {}
                if not bind(pre[-1],state,env):continue
                actions=[substitute(t,env) for t in act];new_state=substitute(out[0],env)
                require(ground(new_state) and new_state[1]=="r" and all(ground(t) and t[1]=="r" for t in actions),"request projection")
                newly=set(revoked);newdown=past_down;stale=offline=False
                for t in actions:
                    if t[0]=="Revoked":newly.add((t[2],t[3]))
                    if t[0]=="Unavailable":newdown=True
                    if t[0]=="Input" and (t[2],t[3]) in revoked:stale=True
                    if t[0]=="GeneratorCalled" and past_down:offline=True
                next_state=(new_state,frozenset(newly),newdown)
                if next_state not in seen:todo.append(next_state);seen.add(next_state)
                edges.append(dict(mode=mode,policy=state[2],availability=state[3],rule=name,worker=worker,
                                  prior_revoked=",".join(f.strip("'") for _,f in sorted(revoked)),prior_down=int(past_down),
                                  next_policy=new_state[2],next_availability=new_state[3],actions=repr(actions),
                                  stale_edge=int(stale),offline_edge=int(offline)))
    count=dict(mode=mode,states=len(seen),transitions=len(edges),stale_edges=sum(e["stale_edge"] for e in edges),
               offline_edges=sum(e["offline_edge"] for e in edges))
    require((count["states"],count["transitions"])==(6,17),"coverage")
    require((count["stale_edges"],count["offline_edges"])==((0,0) if mode=="B" else (8,6)),"policy verdict")
    return count,edges

def run(root,out):
    models=load_models(root);receipts=[];counts=[];edges=[]
    for mode,rules in models.items():
        for kind in ("normal","revoked","between","offline"):
            trace=replay(rules,schedule(kind));receipts.append(check_trace(mode,kind,trace))
            (out/f"trace_{mode}_{kind}.json").write_text(json.dumps(trace,indent=1)+"\n")
        count,items=policy_graph(mode,rules);counts.append(count);edges.extend(items)
    save_table(out/"receipts.tsv",receipts);save_table(out/"policy_counts.tsv",counts);save_table(out/"policy_edges.tsv",edges)
    return receipts,counts
