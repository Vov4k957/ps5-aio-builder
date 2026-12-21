"""Rewrap the public SuperLogic DF2P v1 Q4_0-sel4 without requantizing.
Format: zgsndzq/qwen4-35b-flash2, terminal/tools/dflash2_pack.py,
4a744e911cf1d1b61ef88e1bb620ac44b7d5d561. No third-party script execution.
"""
from pathlib import Path
import struct, math, json
import numpy as np
import gguf

def require(cond,detail):
    if not cond:raise ValueError(detail)

def mapping():
    names={'fc.weight':'fc.weight','hidden_norm.weight':'enc.output_norm.weight','norm.weight':'output_norm.weight',
           'candidate_selector.hidden_projection.weight':'selector_hidden.weight',
           'candidate_selector.predecessor_codebook':'selector_predecessor.weight',
           'candidate_selector.successor_codebook':'selector_successor.weight'}
    layers={'input_layernorm':'attn_norm','post_attention_layernorm':'ffn_norm',
            'attention_conv.kernel_projection':'attn_conv_proj','mlp_conv.kernel_projection':'ffn_conv_proj',
            'self_attn.o_proj':'attn_output'}
    layers.update({'self_attn.'+n+'_proj':'attn_'+n for n in 'qkv'})
    layers.update({'self_attn.'+n+'_norm':'attn_'+n+'_norm' for n in 'qk'})
    layers.update({'mlp.'+n+'_proj':'ffn_'+n for n in ('up','gate','down')})
    for i in range(5):
        for k,v in layers.items():names[f'layers.{i}.{k}.weight']=f'blk.{i}.{v}.weight'
        for k,v in [('attention','attn'),('mlp','ffn')]:
            names[f'layers.{i}.{k}_conv.base_kernel']=f'blk.{i}.{v}_conv_base'
    return names

def unpack(src,Source):
    p=src.get('dflash2/dflash2-q4_0-sel4.pack',400<<20)
    buf=p.read_bytes()
    magic,v,n=struct.unpack_from('<4sII',buf)
    require(magic==b'DF2P' and v==1 and 0<n<1<<20 and (12+n)%4096==0,'DF2P header '+repr(buf[:12]))
    cfg,table={},{}
    pos=12+n
    end=False
    for line in buf[12:pos].decode('ascii').strip().splitlines():
        row=line.split()
        if row==['end']:end=True;break
        if row[0]=='cfg':
            require(row[1] not in cfg,'Repeated parameter')
            cfg[row[1]]=' '.join(row[2:])
        elif row[0]=='t':
            _,name,d,*values=row
            r,c,off,size=map(int,values)
            require(name not in table and off%256==0 and min(r,c,size)>0 and
                    pos+off+size<=len(buf) and off>=0,'Invalid entry '+name)
            table[name]=(d,r,c,off,size)
        else:raise ValueError('Unexpected DF2P index tag')
    print('DF2P configuration',json.dumps(cfg),len(table),flush=True)
    names=mapping()
    require(end and table.keys()==names.keys(),str(table.keys()^names.keys()))
    prev=0
    for _,_,_,off,size in sorted(table.values(),key=lambda t:t[3]):
        require(off>=prev,'Overlapping tensors')
        prev=off+size
    # DF2P omits tokenizer, causal flag, SWA pattern and rope sections. Only
    # use the matching Qwen4 family reference for these, never its tensors.
    ref=Source('foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF','reference')
    srcfile=ref.get('incoai-dflash2-Qwen4-35B-A3B-Q4_K_M.gguf',300<<20)
    require(ref.info['files'][srcfile.name]=='63ab0927ffc83b768888c481a9a30bef86b0f8fc4b9208e43cc41e1b11881dbd','Reference changed')
    g=gguf.GGUFReader(str(srcfile))
    meta={key:f.contents() for key,f in g.fields.items() if key.startswith(('tokenizer.ggml.','dflash.'))}
    print('DF2P reference',str({k:v for k,v in meta.items() if k.startswith('dflash.')})[:2400])
    check={'hidden':'embedding_length','layers':'block_count','heads':'attention.head_count',
           'kv_heads':'attention.head_count_kv','inter':'feed_forward_length','window':'attention.sliding_window',
           'rope_theta':'rope.freq_base','eps':'attention.layer_norm_rms_epsilon','block':'block_size',
           'conv_group':'conv_group_size','conv_kernel':'conv_kernel_size','rank':'selector_rank','top_k':'selector_top_k'}
    for k,key in check.items():
        actual=meta.get('dflash.'+key)
        require(actual is not None and math.isclose(float(cfg[k]),float(actual),rel_tol=2e-6),
                f'DF2P {k} mismatch {cfg[k]} vs {actual}')
    require(int(cfg['vocab'])==len(meta['tokenizer.ggml.tokens']) and
            int(cfg['mask_token'])==meta['tokenizer.ggml.mask_token_id'] and
            int(cfg['head_dim'])==meta.get('dflash.attention.key_length',128)==128 and
            [int(t)+1 for t in cfg['taps'].split(',')]==meta['dflash.target_layers']==[20,24,28,32,36],
            'Incompatible vocabulary or attention layout')
    dims={t.name:tuple(map(int,t.shape[::-1])) for t in g.tensors}
    require(set(dims)==set(names.values()),'Reference layout')
    path=Path('PS5LM-SuperLogic-DFlash2-Q4_0.gguf')
    w=gguf.GGUFWriter(str(path),'dflash')
    w.add_type('model')
    w.add_name('SuperLogic DFlash2 Q4_0 sel4')
    w.add_file_type(gguf.LlamaFileType.MOSTLY_Q4_0)
    w.add_quantization_version(gguf.GGML_QUANT_VERSION)
    w.add_string('ps5lm.source',src.repo+'@'+src.rev)
    w.add_string('ps5lm.df2p',json.dumps(cfg,sort_keys=True))
    w.add_string('ps5lm.reference',ref.repo+'@'+ref.rev)
    for key,value in meta.items():
        types=g.fields[key].types
        w.add_key_value(key,value,types[0],types[1] if len(types)>1 else None)
    for name,dest in names.items():
        d,r,c,off,size=table[name]
        shape=dims[dest]
        require(r*c==math.prod(shape),name+' dimensions')
        if d=='q4_0':
            require(len(shape)==2 and (r,c)==shape and c%32==0 and size==r*(c//32)*18,name+' Q4_0 layout')
            payload=np.frombuffer(buf,dtype=np.uint8,count=size,offset=pos+off).reshape(r,-1)
            w.add_tensor(dest,payload,raw_dtype=gguf.GGMLQuantizationType.Q4_0)
        else:
            require(d=='f32' and len(shape) in (1,3) and size==r*c*4 and
                    (len(shape)==1 or shape[-1]==c),name+' F32 layout')
            w.add_tensor(dest,np.frombuffer(buf,dtype='<f4',count=r*c,offset=pos+off).reshape(shape))
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    return path,cfg
