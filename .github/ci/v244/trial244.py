"""One signed A2 experiment per empty, backed-up slot. Imports never touch a device."""
from contextlib import contextmanager
from pathlib import Path
import hashlib, secrets, json, time
import sweep as s
import transport as io

# SHA-256 pins from the release cards. The signed request additionally binds
# byte count and SHA-512 to the file checked again by the console.
DRAFTS={
    1:('agent-merge-iq4nl','96ba1d58a15300b1afc61ae077dbf3c1cf9b922a06f9a9fd6e5e356d20b81aa9'),
    2:('dymoo-a-q8','89282031f49476e02d004559fad160a18e222f79d3306cf66e3f1818ba25ac7e'),
    3:('agentionai-q4km','a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d')}
LORA={1:(),2:(),3:(0,),4:(0,),5:(0,),6:(1,),7:(1,),8:(1,),
      9:(2,),10:(2,),11:(2,),12:(0,1),13:(0,2),14:(1,2),15:(0,1,2)}
PAIRS=(1,250,2)
SPLIT={2,6,7,8,12,14,15}
def draft_identity(number,file):
    s.require(type(number) is int and number in DRAFTS,'unsupported draft')
    a,b=hashlib.sha256(),hashlib.sha512()
    length=0
    with Path(file).open('rb') as f:
        while chunk:=f.read(1048576):
            if not length:s.require(chunk.startswith(b'GGUF'),'expected GGUF')
            length+=len(chunk)
            s.require(length<=1<<30,'draft size')
            a.update(chunk);b.update(chunk)
    s.require(a.hexdigest()==DRAFTS[number][1],'not the pinned draft')
    sha=b.hexdigest()
    return dict(number=number,bytes=length,sha512=sha,name=f'd{number}-{sha[:32]}.gguf')

def stage_draft(console,file,number,check_idle):
    """Immutable, content-addressed staging. No overwrites, activation or restart."""
    ident=draft_identity(number,file)
    check_idle()
    with console.ftp() as f:
        s.require(f.pwd().rstrip('/')=='/data/PS5LM','wrong root')
        folder='drafts244'
        if folder not in [Path(n).name for n in f.nlst()]:f.mkd(folder)
        f.cwd(folder)
        s.require(f.pwd().rstrip('/')=='/data/PS5LM/'+folder,'wrong directory')
        name=ident['name']
        exists=lambda: name in [Path(n).name for n in f.nlst()]
        new=not exists()
        source=secrets.token_hex(16)+'.part' if new else name
        if new:
            check_idle()
            with Path(file).open('rb') as local:f.storbinary('STOR '+source,local,262144)
        f.voidcmd('TYPE I')
        s.require(f.size(source)==ident['bytes'],'draft size changed')
        remote=hashlib.sha512()
        f.retrbinary('RETR '+source,remote.update,262144)
        s.require(remote.hexdigest()==ident['sha512'],'draft transfer mismatch')
        if new:
            check_idle()
            s.require(not exists(),'concurrent staging')
            f.rename(source,name)
    return ident

def ticket(state,rec,case,draft,lease):
    s.require(not state.step and state.owner=='-' and state.base==state.active==s.full(rec['base']),'profile changed')
    s.require(type(case) is int and case in LORA and type(lease) is int and lease>0,'case or lease')
    parts=[]
    state.command(rec['owner'],'t',rec['base'],lease,lambda body:parts.append(body) or '0'*128)
    s.require(len(parts)==1 and parts[0].startswith('S24|'),'unexpected signing protocol')
    raw=parts[0]+'.L'+str(case)
    if draft:raw+=f".0.{draft['number']}.{draft['bytes']}.{draft['sha512']}"
    s.require(len(raw)<=1400,'S24 packet size')
    return (raw+'|'+s.key(raw)+'\n').encode('ascii')

def confirm(console,row,case,draft):
    state,doc,stats,counts=row
    s.require(doc.get('build244')=='A' and state.step==1,'not an A trial')
    s.require(stats['free_mib']>=384 and stats['largest_mib']>=128,'low memory after launch')
    with console.ftp() as f:
        log=io.read_run(f,state.run,state.step)
        _,rows=io.evidence(log,state.run,state.step)
        s.require(s.snapshot(f)==doc,'menu changed')
    label=f'experiment244 case={case} mode=0 draft={draft} isolated=1'
    active=f'lora1 case={case} target={len(LORA[case])} draft=0 split={int(case in SPLIT)}'
    s.require([m for m in rows if m.startswith('experiment244 ')]==[label] and
              [m for m in rows if m.startswith('lora1 case=')]==[active],'wrong trial')
    s.require(counts==(0,0) and console.idle(doc['menu'])==counts,'activity before trial')

@contextmanager
def experiment(console,journal,case,*,empty_run,backup_id,number=0,file=None,lease=120):
    """Use only after separate conservation of the original session. No Q-series prompts."""
    s.require(isinstance(backup_id,str) and backup_id.strip() and type(number) is int,'missing backup')
    journal=Path(journal)
    s.require(not journal.exists(),'use a fresh recovery path')
    s.require(s.key()==(s.HERE/'sweep.pub').read_text('ascii').strip(),'owner key mismatch')
    ident=draft_identity(number,file) if number else None
    row=console.inspect()
    old,doc,mem,counts=row
    base=s.values(doc)
    eff=doc['effective24']
    s.require(doc.get('build244')=='A' and old.run==empty_run and counts==(0,0),'foreign or occupied run')
    s.require(eff['--spec-type']=='draft-dflash2' and eff['--spec-draft-n-max']=='3' and
              eff['-np']=='1' and eff['-c']=='98304' and eff['--cache-disk']!='off' and
              eff['PS5LM_PAIR_FINAL']=='base' and eff['--host']!='127.0.0.1','wrong control profile')
    s.require(mem['free_mib']>489 and mem['largest_mib']>128,'low memory before trial')
    rec=dict(owner=secrets.token_hex(16),base=base,backup_id=backup_id,original=old.run,case=case,
             draft=ident,restored=False,pending=True)
    wire=ticket(old,rec,case,ident,lease)
    with journal.open('x',encoding='utf8') as f:json.dump(rec,f)
    with console.ftp() as f:
        s.require(s.snapshot(f)==doc and not io.PENDING.intersection(Path(n).name for n in f.nlst())
                  and console.idle(doc['menu'])==counts,'concurrent change')
        sent=time.monotonic()
        s.put(f,'sweep15.cmd',wire)
    # A timeout after STOR is ambiguous. Do not repeat a transition or mark
    # the old run as restored. Recovery must observe the new generation.
    active=console.wait(old,rec,'t',base)
    try:
        s.require(time.monotonic()-sent<=20,'external Ready limit')
        confirm(console,active,case,number)
        rec.update(run=active[0].run,pending=False)
        s.checkpoint(journal,rec)
        yield active
    finally:
        recover(console,journal)

def recover(console,journal):
    journal=Path(journal)
    rec=json.loads(journal.read_text('utf8'),object_pairs_hook=s.unique)
    row=console.inspect(True)
    state=row[0]
    s.require(state.run!=rec['original'] and state.base==s.full(rec['base']),'transition still ambiguous')
    if state.step:
        s.require(state.owner==rec['owner'] and state.step==1 and state.run==rec.get('run',state.run),
                  'different trial')
        console.submit(row,rec,'b',rec['base'],120)
        row=console.wait(state,rec,'b',rec['base'])
    state,doc,_,_=row
    s.require(not state.step and state.base==state.active==s.full(rec['base']) and
              s.values(doc)==rec['base'] and doc.get('build244')=='A','profile recovery unconfirmed')
    with console.ftp() as f:
        log=io.read_run(f,state.run,0)
        _,lines=io.evidence(log,state.run,0,restoring=True)
        s.require(not any(x.startswith(('experiment244 ','lora1 case=')) for x in lines),'trial remains')
    rec.update(restored=True,pending=False,restored_run=state.run,slot_restore_required=True)
    s.checkpoint(journal,rec)
