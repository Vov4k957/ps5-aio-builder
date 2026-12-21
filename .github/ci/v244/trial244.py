"""One signed A2 experiment per empty, backed-up slot. Imports never touch a device."""
from contextlib import contextmanager
from pathlib import Path
import secrets, json, time
import sweep as s
import transport as io

# Shortcuts only. The S24 inventory accepts other compatible packaged GGUF files.
DRAFTS={
    0:('atomic-q4','0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5'),
    1:('agent-merge-iq4nl','96ba1d58a15300b1afc61ae077dbf3c1cf9b922a06f9a9fd6e5e356d20b81aa9'),
    2:('dymoo-a-q8','89282031f49476e02d004559fad160a18e222f79d3306cf66e3f1818ba25ac7e'),
    3:('agentionai-q4km','a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d'),
    4:('dymoo-b-q8','61d0cf4f264877d999c2963fc27a428859efa9906ffe0530d4a76c7d27219155'),
    5:('swift-agent-q8','b361a8ea4df5234a3b541c0a8bfb1d06d3eaa841a3626636dd01457a91859971'),
    6:('omkar-v1-q8','70c26f37db6e2a805cb5bb157fd9be3991ca9b552079c6b06c427f247031d1ba'),
    7:('omkar-v3-q8','bb4f3dca9eb4046969259c534c09188c0ac728c0ba0f286d1de0e7671e865f48'),
    8:('incoai-q8','3e70d2780128a34add6a43692abc4e9dd2bf40bccfdd60b9d603cdd7b23eb21a'),
    9:('gufo-q4km','a03cca1d7211e663fd032689fe8c128c7d7e8cb47f19632747875fa75cee0cac'),
    10:('superlogic-q4','09f24bef58f8f4d2ff0cd05c576ff717e1cbede775f1bd6b04a7784f16ec2f72'),
    11:('tencent-dspine2-b8-q8','d7f67b592062cc00a8c719f8c5874698687c652ccf0bbc426c92f80147de9862')}
LORA={1:(),2:(),3:(0,),4:(0,),5:(0,),6:(1,),7:(1,),8:(1,),
      9:(2,),10:(2,),11:(2,),12:(0,1),13:(0,2),14:(1,2),15:(0,1,2)}
PAIRS=(1,250,2)
SPLIT={2,6,7,8,12,14,15}
IDS=('ae9cbf090cf87d4f43ff785626710b5197baea2167ae5554963cc84ec8d54f7d',
     'ef65ec7e1c07e13704793b5284ae9a2ba6ac1ab7cf436dcf58757be3d206b439',
     '135fa675f82ff8399207c94bcb3a746ab24ae8f6b3cc8e1de078b9d8031179f7')

def preset(doc,base,case,number):
    s.require(type(case) is int and case in LORA and number in DRAFTS,'case or draft')
    pct=(25,50,100)[(case-3)%3] if 3<=case<=11 else 25
    changes=dict(draft244=DRAFTS[number][1],loras244={IDS[i]:pct for i in LORA[case]})
    target=s.target244(base,changes,doc)
    # Controls are isolated even with zero active adapters and cannot be promoted.
    target['#weights']=str(2+int(case in SPLIT))+target['#weights'][1:]
    return target

def confirm(console,row,case,draft):
    state,doc,stats,counts=row
    s.require(doc.get('build244')=='A' and state.step==1,'not an A trial')
    s.require(stats['free_mib']>=384 and stats['largest_mib']>=128,'low memory after launch')
    with console.ftp() as f:
        log=io.read_run(f,state.run,state.step)
        _,rows=io.evidence(log,state.run,state.step)
        s.require(s.snapshot(f)==doc,'menu changed')
    s.confirm_tap244(doc,stats)
    label=f"mix244 active={doc['weights244']} target={len(LORA[case])} draft_lora=0 split={int(case in SPLIT)} pairs={sum(PAIRS[i] for i in LORA[case])}"
    s.require([m for m in rows if m.startswith('mix244 ')]==[label],'wrong trial')
    s.require(counts==(0,0) and console.idle(doc['menu'])==counts,'activity before trial')

@contextmanager
def experiment(console,journal,case,*,empty_run,backup_id,number=0,lease=120):
    """Use only after separate conservation of the original session. No Q-series prompts."""
    s.require(isinstance(backup_id,str) and backup_id.strip() and type(number) is int,'missing backup')
    journal=Path(journal)
    s.require(not journal.exists(),'use a fresh recovery path')
    s.require(s.key()==(s.HERE/'sweep.pub').read_text('ascii').strip(),'owner key mismatch')
    row=console.inspect()
    old,doc,mem,counts=row
    base=s.values(doc)
    eff=doc['effective24']
    s.require(doc.get('build244')=='A' and old.run==empty_run and counts==(0,0),'foreign or occupied run')
    s.require(eff['--spec-type']=='draft-dflash2' and eff['--spec-draft-n-max']=='3' and
              eff['-np']=='1' and eff['-c']=='98304' and eff['--cache-disk']!='off' and
              eff['PS5LM_PAIR_FINAL']=='base' and eff['--host']!='127.0.0.1','wrong control profile')
    s.require(mem['free_mib']>489 and mem['largest_mib']>128,'low memory before trial')
    target=preset(doc,base,case,number)
    delta=s.weight_bytes244(target,doc)-s.weight_bytes244(base,doc)
    s.require(mem['free_mib']>384+max(0,(delta+1048575)//1048576),'module reserve')
    rec=dict(owner=secrets.token_hex(16),base=base,backup_id=backup_id,original=old.run,case=case,
             draft=number,target=target,restored=False,pending=True)
    wire=old.command(rec['owner'],'t',target,lease)
    with journal.open('x',encoding='utf8') as f:json.dump(rec,f)
    with console.ftp() as f:
        s.require(s.snapshot(f)==doc and not io.PENDING.intersection(Path(n).name for n in f.nlst())
                  and console.idle(doc['menu'])==counts,'concurrent change')
        sent=time.monotonic()
        s.put(f,'sweep15.cmd',wire)
    # A timeout after STOR is ambiguous. Do not repeat a transition or mark
    # the old run as restored. Recovery must observe the new generation.
    active=console.wait(old,rec,'t',target)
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
        s.require(doc['running244'][0] in '01','trial remains')
    rec.update(restored=True,pending=False,restored_run=state.run,slot_restore_required=True)
    s.checkpoint(journal,rec)
