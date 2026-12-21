import hashlib

def inventory244(doc):
    rows=doc['modules244']
    require(doc.get('build244')=='A' and len(rows)<=256,'expected V24.4-A modules')
    text="A2\n"
    ids=set()
    for row in rows:
        sha=row['id']
        require(row['kind'] in ('draft','lora') and re.fullmatch('[0-9a-f]{64}',sha) and sha not in ids,
                'duplicate or invalid module')
        ids.add(sha)
        text+=('D' if row['kind']=='draft' else 'L')+sha+('-' if row['blocked'] else '+')+('s' if row['split'] else 'n')+'\n'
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
        if draft is not None:
            index=resolve('draft',draft)
            for i,r in enumerate(rows):
                if r['kind']=='draft':bits[i]=int(i==index)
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
    target={**base,**patch,'#weights':base['#weights'][0]+bits.hex()}
    if target['--spec-type']=='draft-dflash2':
        require(sum(bits[i] for i,r in enumerate(rows) if r['kind']=='draft')==1,'select one DFlash2')
    custom=any(bits[i] and (r['kind']=='lora' or
               (target['--spec-type']=='draft-dflash2' and r['id']!='0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5'))
               for i,r in enumerate(rows))
    require(not custom or (target['-np']=='1' and target['PS5LM_PAIR_FINAL']!='index244'),
            'custom modules require one slot without index244')
    encode(target)
    return target

def weight_bytes244(values,doc):
    bits=bytes.fromhex(values['#weights'][1:])
    return sum(row['bytes'] for i,row in enumerate(doc['modules244'])
               if bits[i] and (row['kind']=='lora' or values['--spec-type']=='draft-dflash2'))

