"""Convert the dense target projections for the Swift v2 IQ2_S layout."""
from collections import defaultdict
import gguf, torch, re, json, math
from pathlib import Path
from safetensors import safe_open

def require(cond,msg):
    if not cond:raise ValueError(msg)

def export_lora(name,src,c):
    dense=name=='SwiftMaxDense'
    prefix='adapters/qwen4_lora_v3/' if dense else ''
    rank,alpha,rs=32,32,False
    if dense:
        print('adapter files', [k for k in src.files if k.startswith(prefix)][:12])
        meta=json.loads(src.get(prefix+'adapter_config.json').read_text('utf8'))
        rank,alpha,rs=meta['r'],meta['lora_alpha'],meta.get('use_rslora',False)
        require(rank==32 and alpha==64 and rs and not any(meta.get(k) for k in
            ('rank_pattern','alpha_pattern','use_dora','fan_in_fan_out','modules_to_save')),
            'Expected uniform rank-32 Swift Max v3 rsLoRA')
    file=src.get(prefix+('adapter_model.safetensors' if dense else 'adapter_bf16.safetensors'),8<<30)
    pairs=defaultdict(dict)
    omitted=0
    with safe_open(str(file),framework='pt',device='cpu') as f:
        print('source tensors',len(f.keys()),f.keys()[:9])
        for key in f.keys():
            if dense and re.search(r'\.(?:experts|routed_experts)\.',key):
                omitted+=1
                continue
            m=re.fullmatch(r'(?:[\w.]*\.)?(?:layers|blocks)\.(\d+)\.(.+?)\.(?:lora[._]?)?([ABab])(?:\.default)?(?:\.weight)?',key)
            require(m is not None,'Unmapped tensor '+key)
            layer=int(m[1]);proj=m[2].removesuffix('.weight');side=m[3].upper()
            require(0<=layer<40 and side not in pairs[layer,proj],'Duplicate or unknown layer: '+key)
            pairs[layer,proj][side]=f.get_tensor(key).float()
    print('projection groups',sorted({k for _,k in pairs}),'omitted routed tensors',omitted)
    require(c['hidden_size']==2048 and c['num_hidden_layers']==40,'Unsupported target')
    nk,nv=c['linear_num_key_heads'],c['linear_num_value_heads']
    dk,dv=c['linear_key_head_dim'],c['linear_value_head_dim']
    require(nk*dk==2048 and nv*dv==4096 and nv%nk==0,'GDN layout')
    def perm(width):
        return torch.arange(nv*width).reshape(nk,nv//nk,width).transpose(0,1).reshape(-1)
    names={'q_proj':('attn_q',2048,8192),'k_proj':('attn_k',2048,512),
        'v_proj':('attn_v',2048,512),'o_proj':('attn_output',4096,2048),
        'gate_proj':('ffn_gate_shexp',2048,512),'up_proj':('ffn_up_shexp',2048,512),
        'down_proj':('ffn_down_shexp',512,2048),'out_proj':('ssm_out',4096,2048)}
    # Offsets in the fused output dimension. Missing projection halves stay zero.
    fusions={'in_proj_qkv':('attn_qkv_gate',12288,0,8192),'in_proj_z':('attn_qkv_gate',12288,8192,4096),
        'in_proj_b':('ssm_beta_alpha',64,0,32),'in_proj_a':('ssm_beta_alpha',64,32,32)}
    out=defaultdict(list)
    for (layer,key),ab in sorted(pairs.items()):
        n=key.split('.')[-1]
        require(set(ab)=={'A','B'},'Incomplete pair '+key)
        a,b=ab['A'],ab['B']
        if n in fusions:
            dest,total,offset,rows=fusions[n]
            cols=2048
        else:
            require(n in names,'Unsupported projection '+key)
            dest,cols,rows=names[n]
            total,offset=rows,0
        if dest.startswith('ffn_'):
            require('shared_expert' in key or 'shexp' in key,'Unrecognized expert '+key)
        else:
            require(((layer+1)%4==0)==(dest in ('attn_q','attn_k','attn_v','attn_output')),'Attention type '+key)
        if a.shape==(cols,rank) and b.shape==(rank,rows):a,b=a.T,b.T
        require(a.shape==(rank,cols) and b.shape==(rows,rank),f'{key} A={a.shape} B={b.shape}')
        if n=='in_proj_qkv':b=torch.cat((b[:4096],b[4096:][perm(dv)]),dim=0)
        elif n=='in_proj_z':b=b[perm(dv)]
        elif n in ('in_proj_b','in_proj_a'):b=b[perm(1)]
        elif n=='out_proj':a=a[:,perm(dv)]
        out[f'blk.{layer}.{dest}.weight'].append((offset,total,a,b))
    require(out and (not dense or omitted>0),'Missing requested weight groups')
    result=Path('PS5LM-'+name+'-LoRA-F16.gguf')
    writer=gguf.GGUFWriter(str(result),'qwen4exp')
    writer.add_type('adapter')
    writer.add_name(name+' F16'+(' (dense only)' if dense else ''))
    writer.add_string('adapter.type','lora')
    # Runtime multiplies by alpha / rank_out. Preserve the original coefficient
    # for normal, rank-stabilized and block-diagonal fused pairs.
    effective=float(alpha)/(math.sqrt(rank) if rs else rank)
    writer.add_float32('adapter.lora.alpha',effective*rank)
    writer.add_string('ps5lm.source',src.repo+'@'+src.rev)
    writer.add_uint32('ps5lm.omitted_routed_tensors',omitted)
    for dest,parts in sorted(out.items()):
        parts.sort(key=lambda x:x[0])
        require(len({v[0] for v in parts})==len(parts),'Duplicate destination '+dest)
        a=torch.cat([v[2] for v in parts],dim=0)
        b=torch.zeros((parts[0][1],a.shape[0]))
        for i,(offset,_,_,half) in enumerate(parts):
            b[offset:offset+half.shape[0],i*rank:(i+1)*rank]=half*len(parts)
        for suffix,matrix in (('.lora_a',a),('.lora_b',b)):
            data=matrix.half().contiguous()
            require(torch.isfinite(data).all().item(),'F16 overflow: '+dest)
            writer.add_tensor(dest+suffix,data.numpy())
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    print('adapter',name,'pairs',len(out),'effective coefficient',effective)
    src.info.update(pairs=len(out),omitted_routed_tensors=omitted,rsLoRA=rs,original_rank=rank,
                    original_alpha=alpha)
    return result
