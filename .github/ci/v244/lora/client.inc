import hashlib

def inventory244(doc):
    rows=doc['modules244']
    require(doc.get('build244')=='A' and len(rows)<=256,'expected V24.4-A modules')
    text="A3\n"
    ids=set()
    for row in rows:
        sha=row['id']
        require(row['kind'] in ('draft','lora') and re.fullmatch('[0-9a-f]{64}',sha) and sha not in ids,
                'duplicate or invalid module')
        ids.add(sha)
        text+=('D' if row['kind']=='draft' else 'L')+sha+('-' if row['blocked'] else '+')+('s' if row['split'] else 'n')
        text+=':'+row['tap']+':'+row['tap_origin']+':'+row['causal']+'\n'
    require(hashlib.sha256(text.encode('ascii')).hexdigest()==doc['catalog244'],'inventory changed')
    return rows

def target244(base,changes,doc):
    """Expand human-readable plan keys against the *original* signed inventory."""
    rows=inventory244(doc)
    require(base['#catalog']==doc['catalog244'] and len(base['#weights'])==1+2*len(rows),'wrong PKG')
    require(not any(k.startswith('#') for k in changes),'reserved field')
    patch=dict(changes)
    bits=bytearray.fromhex(base['#weights'][1:])
    def resolve(kind,sha):
        require(isinstance(sha,str) and re.fullmatch('[0-9a-f]{12,64}',sha),'expected SHA-256 or unique prefix')
        hits=[i for i,r in enumerate(rows) if r['kind']==kind and r['id'].startswith(sha)]
        require(len(hits)==1 and not rows[hits[0]]['blocked'],'absent, blocked or ambiguous '+kind)
        return hits[0]
    if 'draft244' in patch:
        require('--spec-type' not in patch,'choose a single draft control')
        draft=patch.pop('draft244')
        patch['--spec-type']='none' if draft is None else 'draft-dflash2'
        index=resolve('draft',draft) if draft is not None else None
        for i,r in enumerate(rows):
            if r['kind']=='draft':bits[i]=int(i==index)
    flag=base['#weights'][0]
    if 'tap244' in patch:
        mode=patch.pop('tap244')
        require(mode in ('auto','attn_mix','hc_mean'),'invalid DFlash2 tap')
        active=[i for i,r in enumerate(rows) if r['kind']=='draft' and bits[i]]
        require(patch.get('--spec-type',base['--spec-type'])=='draft-dflash2' and len(active)==1,
                'tap244 needs one enabled DFlash2')
        i=active[0]
        require(rows[i]['tap']!='clsm' or mode=='auto','DSpine2 always uses CLSM')
        bits[i]={'auto':1,'attn_mix':2,'hc_mean':3}[mode]
        if mode!='auto' and rows[i]['tap_origin']!='default' and rows[i]['tap']!=mode:
            flag=str(int(flag)|2)  # isolated diagnostic, never promote
    if 'loras244' in patch:
        mix=patch.pop('loras244')
        require(isinstance(mix,dict),'loras244 must map module IDs to percentages')
        for i,r in enumerate(rows):
            if r['kind']=='lora':bits[i]=0
        used=set()
        for sha,pct in mix.items():
            i=resolve('lora',sha)
            require(i not in used and type(pct) is int and 0<=pct<=100,'invalid or duplicate percentage')
            bits[i]=pct
            used.add(i)
    target={**base,**patch,'#weights':flag+bits.hex()}
    if target['--spec-type']=='draft-dflash2':
        require(sum(bool(bits[i]) for i,r in enumerate(rows) if r['kind']=='draft')==1,'select one DFlash2')
        for i,r in enumerate(rows):
            if r['kind']=='draft' and bits[i] and r['tap']=='clsm':
                require(bits[i]==1 and target['-fa']!='off' and target['PS5LM_KPOOL']=='on',
                        'DSpine2 needs FA, KPool and automatic tap')
    custom=flag!='0' or any(bits[i] and (r['kind']=='lora' or
               (target['--spec-type']=='draft-dflash2' and (bits[i]!=1 or r['id']!='0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5')))
               for i,r in enumerate(rows))
    require(not custom or (target['-np']=='1' and target['PS5LM_PAIR_FINAL']!='index244'),
            'custom modules require one slot without index244')
    encode(target)
    return target

def weight_bytes244(values,doc):
    bits=bytes.fromhex(values['#weights'][1:])
    # Extra scratch and peak transfer space, beyond the file itself.
    return sum(row['bytes']+((96<<20) if row['tap']=='clsm' else 0) for i,row in enumerate(doc['modules244'])
               if bits[i] and (row['kind']=='lora' or values['--spec-type']=='draft-dflash2'))


def confirm_tap244(doc,stats):
    """Check what speculative initialization actually armed, not just the menu."""
    bits=bytes.fromhex(doc['running244'][1:])
    selected=[(row,bits[i]) for i,row in enumerate(doc['modules244'])
              if row['kind']=='draft' and bits[i] and doc['menu']['--spec-type']=='draft-dflash2']
    lines=stats.get('tap_log244',[])
    if not selected:
        require(not lines and doc.get('runningTap244') is None and doc['menu']['--spec-type']!='draft-dflash2',
                'unrequested or missing DFlash2')
        return None
    require(len(selected)==1 and selected[0][1] in (1,2,3),'ambiguous DFlash2 input')
    row,n=selected[0]
    mode=('off','auto','attn_mix','hc_mean')[n]
    source=row['tap'] if mode=='auto' else mode
    info=dict(id=row['id'],mode=mode,source=source,origin=row['tap_origin'],causal=row['causal'])
    if row['tap']=='clsm':
        require(n==1 and doc.get('runningTap244')==info and
                lines==[f"dsp244 sha={row['id']} engine=tencent-b8 mode=match"],
                'DSpine2 engine not armed')
        return info
    require(source in ('attn_mix','hc_mean'),'unresolved DFlash2 input')
    mask='mix_mask=31 mean_mask=0' if source=='attn_mix' else 'mix_mask=0 mean_mask=31'
    expected=(f"tap244 sha={row['id']} mode={mode} source={source} "
              f"origin={row['tap_origin']} causal_meta={row['causal']} {mask}")
    require(doc.get('runningTap244')==info and lines==[expected],
            'DFlash2 source or five-layer capture unconfirmed')
    return info
