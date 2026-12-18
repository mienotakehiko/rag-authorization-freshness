#!/usr/bin/env python3
"""Run and archive the E4, split-gate, and baseline clean-build measurements."""
import argparse,contextlib,csv,datetime,fcntl,hashlib,io,json,os,platform,re,shutil,signal,subprocess,sys,tempfile,time,uuid,zipfile
from pathlib import Path
from verify_inputs import ROOT,check,digest,load


RUNNER = Path(__file__).resolve()
EXPECTED_MANIFEST = 'b11a617b9f41de474ad1102a9d0d581e7b8edb28871d4fc74faa97cbf796bdfc'
RUNS=ROOT/'runs'; JOBS=load('jobs.json')
CLEAN='39cfd71ce7cd9028badbcf22729c807a78040ebc9665207d52f140994bf596a0'
ORIGINAL='9d3fcbaa65aeea244cff5b8074338d129427161cc8b02e5aee72d30ee072acc9'
MAUDE='1362b392b7b9e1671ed81bec7a9dd3ca4361e1d5adaca0c0d40abb8fbe7c33cb'
def utc():return datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def tag():return utc()+'_'+uuid.uuid4().hex[:9]
def save(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n');tmp.replace(path)
def library_info(cmd):
    done=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=25)
    if done.returncode:raise ValueError(f'Cannot run {cmd[0]} (rc={done.returncode}): '+done.stdout[:300])
    return done.stdout.strip()
def executables():
    binary=os.environ.get('TAMARIN') or shutil.which('tamarin-prover')
    maude=shutil.which('maude');timeout=shutil.which('timeout');timer='/usr/bin/time'
    if not binary or not shutil.which(binary):raise ValueError('Tamarin not found. Set TAMARIN to your known working executable.')
    if not maude or not timeout or not os.access(timer,os.X_OK):raise ValueError('Need maude and GNU timeout on PATH, and /usr/bin/time.')
    binary=str(Path(shutil.which(binary)).resolve())
    maude=str(Path(maude).resolve())
    tv=library_info([binary,'-V']);mv=library_info([maude,'--version'])
    if not re.search(r'(?<![\d.])1\.12\.0(?![\d.])',tv) or not re.search(r'(?<![\d.])3\.5\.1(?![\d.])',mv):
        print('Version differs from reference 1.12.0 / 3.5.1; explicitly report your version.',file=sys.stderr)
    def line(p,key):
        return next((s.partition(':')[2].strip() for s in Path(p).read_text().splitlines() if s.startswith(key+':') or s.startswith(key+'\t')),None)
    th=digest(Path(binary));mh=digest(Path(maude))
    return dict(tamarin=binary,tamarin_sha256=th,tamarin_version=tv,known_build={CLEAN:'clean',ORIGINAL:'historical joint'}.get(th,'other'),
                maude=maude,maude_sha256=mh,maude_version=mv,maude_matches_reference=mh==MAUDE,
                timeout=timeout,timer=timer,platform=platform.platform(),os_release=Path('/etc/os-release').read_text() if Path('/etc/os-release').exists() else None,
                python=platform.python_version(),cpu_model=line('/proc/cpuinfo','model name'),logical_cpus=os.cpu_count(),
                mem_total=line('/proc/meminfo','MemTotal'),mem_available=line('/proc/meminfo','MemAvailable'),
                swap_total=line('/proc/meminfo','SwapTotal'),GHCRTS=os.environ.get('GHCRTS',''))
def records():
    for f in sorted(RUNS.glob('*/*/result.json')):
        yield json.loads(f.read_text())
@contextlib.contextmanager
def locked():
    RUNS.mkdir(exist_ok=True)
    with (RUNS/'.lock').open('a') as fp:
        try:fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('A measurement or pack is active in this kit folder.')
        yield
def classify(log,rc,expected):
    # Proofs can be large. All lemma verdicts must be in the final target summary.
    with log.open('rb') as f:
        f.seek(0,2);size=f.tell();f.seek(max(0,size-2*1024*1024));tail=f.read().decode(errors='replace')
    section=tail.rpartition('summary of summaries:')[2] if 'summary of summaries:' in tail else ''
    wf='All wellformedness checks were successful.' in tail
    if not wf and rc==0:
        with log.open('rb') as f:wf=any(b'All wellformedness checks were successful.' in l for l in f)
    observed={}
    for name in expected:
        m=re.search(r'(?m)^\s*'+re.escape(name)+r' \((all-traces|exists-trace)\): (verified|falsified(?: - found trace)?|analysis incomplete) \((\d+) steps?\)',section)
        if m:observed[name]=dict(quantifier=m[1],verdict=m[2].split(' -')[0],steps=int(m[3]))
    if rc==124:state='TIMEOUT'
    elif rc in (-9,137):state='KILLED'
    elif rc != 0 and 'Derivation checks timed out.' in tail:
        state = 'DERIVCHECK_TIMEOUT'
    elif rc != 0 and 'the following wellformedness checks failed' in tail.lower():
        state = 'WF_ERROR'
    elif rc!=0:state='ERROR'
    elif not wf:state='WF_UNCONFIRMED'
    elif len(observed)!=len(expected) or any(r['verdict']=='analysis incomplete' for r in observed.values()):state='INCOMPLETE'
    elif any([observed[k]['quantifier'],observed[k]['verdict']]!=v for k,v in expected.items()):state='UNEXPECTED'
    else:state='MATCH'
    return state,observed,wf
def run_job(name,cfg,env,budget,force,derivcheck_seconds):
    model=ROOT/cfg['model']
    provenance='supplied_report_templates' if cfg['group']=='E4' else 'archived_model'
    h=digest(model);heur=cfg['heuristic']
    key=[h,env['tamarin_sha256'],env['maude_sha256'],env['GHCRTS'],heur,budget,cfg['expected'],cfg['all'],'C.UTF-8',derivcheck_seconds,digest(RUNNER)]
    if not force and any(r['job']==name and r.get('comparison_key')==key and r['status']=='MATCH' for r in records()):
        print(name,'SKIP previously matched',flush=True);return 'MATCH'
    attempt=tag();dest=RUNS/name/attempt;dest.mkdir(parents=True)
    cmd=[env['timer'],'-v','-o',str(dest/'resources.txt'),env['timeout'],'--foreground','--kill-after=30s',str(budget)+'s',env['tamarin'],'--quit-on-warning']
    if derivcheck_seconds is not None:cmd.append(f'--derivcheck-timeout={derivcheck_seconds}')
    if heur:cmd+=['--heuristic='+heur]
    cmd+=['--prove' if cfg['all'] else '--prove='+next(iter(cfg['expected'])),str(model)]
    meta=dict(job=name,attempt=attempt,start_utc=utc(),comparison_key=key,model=str(model.relative_to(ROOT)),model_sha256=h,source=provenance,
              budget_seconds=budget,heuristic=heur or 'default',solver_lc_all='C.UTF-8',expected=cfg['expected'],command=cmd,environment=env)
    meta.update(derivcheck_seconds=derivcheck_seconds, runner_sha256=digest(RUNNER), runner=RUNNER.name)
    save(dest/'launch.json',meta)
    print(f'{name} {attempt}  limit={budget}s  derivcheck={derivcheck_seconds or "default"}  {provenance}',flush=True)
    start=time.monotonic();state='ERROR';rc=None;obs={};wf=False
    try:
        with (dest/'proof.log').open('wb') as f:
            process=subprocess.Popen(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,env={**os.environ,'LC_ALL':'C.UTF-8'})
            try:
                rc=process.wait()
            except KeyboardInterrupt:
                with contextlib.suppress(ProcessLookupError):os.killpg(process.pid,signal.SIGTERM)
                try:rc=process.wait(5)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):os.killpg(process.pid,signal.SIGKILL)
                    rc=process.wait()
                raise
            finally:
                # timeout --foreground leaves the solver helpers in this private process group.
                with contextlib.suppress(ProcessLookupError):os.killpg(process.pid,signal.SIGKILL)
        state,obs,wf=classify(dest/'proof.log',rc,cfg['expected'])
    except KeyboardInterrupt:state='INTERRUPTED';raise
    finally:
        log=dest/'proof.log';res=dest/'resources.txt'
        rss=re.search(r'Maximum resident set size \(kbytes\):\s*(\d+)',res.read_text(errors='replace')) if res.exists() else None
        save(dest/'result.json',dict(**meta,end_utc=utc(),status=state,returncode=rc,wall_s=round(time.monotonic()-start,3),
             maxrss_kib=int(rss[1]) if rss else None,wf=wf,observed=obs,proof_log_sha256=digest(log) if log.exists() else None))
    print(' ',state,obs,flush=True)
    if state != 'MATCH':
        print(f'  rc={rc}  log={dest/"proof.log"}',flush=True)
    return state
def status():
    data=list(records())
    for k in JOBS:
        rows=[r for r in data if r['job']==k]
        detached=[p.parent.name for p in (RUNS/k).glob('*/launch.json') if not (p.parent/'result.json').exists()]
        print(k, ' | '.join(r['attempt']+' '+r['status']+' ['+r['source']+']' for r in rows) or 'NOT_RUN',('NO_FINAL_RECORD '+','.join(detached)) if detached else '')
def last(name):
    if name not in JOBS:
        raise ValueError('Select one job name from list.')
    jobs=sorted((RUNS/name).glob('*/launch.json'),key=lambda p:p.stat().st_mtime_ns)
    if not jobs:
        print(name,'NOT_RUN')
        return
    folder=jobs[-1].parent
    print(folder)
    result=folder/'result.json'
    if result.exists():
        row=json.loads(result.read_text())
        print(json.dumps({k:row.get(k) for k in ('status','returncode','observed','wall_s','maxrss_kib','wf','source','model_sha256')},indent=2))
    else:print('NO_FINAL_RECORD')
    log=folder/'proof.log'
    if log.is_file():
        with log.open('rb') as fp:
            fp.seek(0,2);fp.seek(max(0,fp.tell()-32768))
            print('\n'.join(fp.read().decode('utf-8',errors='replace').splitlines()[-30:]))

def result_tsv():
    output=io.StringIO()
    w=csv.writer(output,delimiter='\t',lineterminator='\n')
    w.writerow(['job','attempt','source','model_sha256','lemma','quantifier','verdict','steps','status','wf','returncode','wall_s','maxrss_kib'])
    for r in records():
        lemma=next(iter(r['expected']))
        obs=r.get('observed',{}).get(lemma,{})
        w.writerow([r['job'],r['attempt'],r['source'],r['model_sha256'],lemma,obs.get('quantifier'),obs.get('verdict'),obs.get('steps'),r['status'],r['wf'],r['returncode'],r['wall_s'],r['maxrss_kib']])
    return output.getvalue()

def pack(destination=None):
    stamp=tag();out=ROOT/'returns';out.mkdir(exist_ok=True)
    final=out/('rag_e4_clean_return_'+stamp+'.zip')
    with tempfile.TemporaryDirectory(dir=out) as td:
        temp=Path(td)/'return.zip'
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            for f in sorted(ROOT.rglob('*')):
                rel=f.relative_to(ROOT)
                if not f.is_file() or any(a.startswith('.') for a in rel.parts) or rel.parts[0] in ('returns','__pycache__') or '__pycache__' in rel.parts:continue
                if rel.parts[0] in ('runs','base','models','reference') or str(rel) in ('jobs.json','input_sha256.json','measure.py',RUNNER.name,'verify_inputs.py','README_JA.txt'):z.write(f,str(rel))
            z.writestr('results.tsv',result_tsv())
            z.writestr('status_index.json',json.dumps(list(records()),indent=2))
        with zipfile.ZipFile(temp) as z:
            if z.testzip() is not None:raise ValueError('ZIP integrity check failed.')
        temp.replace(final)
    final.with_suffix('.zip.sha256').write_text(digest(final)+'  '+final.name+'\n')
    side=final.with_suffix('.zip.sha256')
    if destination:
        folder=Path(destination).expanduser().resolve()
        if not folder.is_dir():raise ValueError(f'Destination directory not found: {folder}. Local copy: {final}')
        for p in (final,side):
            target=folder/p.name
            if target.exists():raise ValueError('File already exists: '+str(target))
            shutil.copyfile(p,target)
            if digest(p)!=digest(target):raise ValueError('Copy hash mismatch: '+str(target))
        print(folder/final.name,folder/side.name,sep='\n')
    else:print(final,side,sep='\n')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','doctor','list','run','status','pack','last'])
    parser.add_argument('selection',nargs='?');parser.add_argument('--seconds',type=int);parser.add_argument('--again',action='store_true')
    args=parser.parse_args()
    if digest(ROOT/'input_sha256.json') != EXPECTED_MANIFEST:
        parser.error('Input manifest changed. Use a fresh extraction of this kit.')
    if args.action=='list':
        for k,j in JOBS.items():print(j['group'],k,j['seconds'],j['model'])
        return
    if args.action=='last':last(args.selection);return
    if args.action=='status':status();return
    if args.action=='pack':
        with locked():pack(args.selection)
        return
    evidence=check()
    if args.action=='check':
        print(json.dumps(evidence,indent=2));return
    env=executables()
    if args.action=='doctor':print(json.dumps(env,indent=2));return
    selected=[(k,c) for k,c in JOBS.items() if k==args.selection or c['group']==args.selection]
    if not selected or (args.seconds is not None and args.seconds<1):parser.error('run needs a group or job from list and a positive time limit.')
    if env['known_build']!='clean' or not env['maude_matches_reference']:
        parser.error('Pinned clean Tamarin or Maude differs. Check TAMARIN and PATH against the doctor output.')
    if env['GHCRTS']:
        parser.error('Use unset GHCRTS for the reference configuration.')
    if any((job['derivcheck'] or 0) >= (args.seconds or job['seconds']) for _,job in selected):
        parser.error('Overall budget must exceed the derivation budget.')
    states=[]
    with locked():
        save(RUNS/'offline_check.json',evidence)
        for name,cfg in selected:
            state=run_job(name,cfg,env,args.seconds or cfg['seconds'],args.again,cfg['derivcheck']);states.append(state)
            if state not in ('MATCH','TIMEOUT','INCOMPLETE'):break
    if any(s!='MATCH' for s in states):sys.exit(1)
if __name__=='__main__':
    def stopped(signum,frame):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stopped)
    signal.signal(signal.SIGHUP,stopped)
    try:main()
    except (OSError,ValueError,subprocess.TimeoutExpired) as e:sys.exit(str(e))
    except KeyboardInterrupt:sys.exit(130)
