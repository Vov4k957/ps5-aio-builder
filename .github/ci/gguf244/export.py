"""CPU exports for the package. Fetch only public data, never model code."""
import hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
import gguf
from huggingface_hub import HfApi, hf_hub_download

out=Path('output')
out.mkdir(exist_ok=True)
SOURCES={
    'DSpine2':'tencent/Qwen4-35B-A3B-DSpine2-b8',
    'SuperLogic':'SuperLogic/Swift-Qwen4-35B-A3B-Dflash2-GGUF',
    'SwiftAgent':'quant-mind/Swift-Qwen4-35B-A3B-Dflash2-Agent',
    'OmkarV1':'omkardamame/Qwen4-35B-A3B-DFlash2-v1',
    'OmkarV3':'omkardamame/Qwen4-35B-A3B-DFlash2-v3',
    'Fable5':'banyohavlusu23/Qwen4-35B-A3B-Fable-5-Coding-Distilled-GGUF',
    'SwiftMaxDense':'jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE',
}
# Public revisions used for the 21 Dec package. Record the actual LFS digests as well.
PINS={
    'tencent/Qwen4-35B-A3B-DSpine2-b8':'52c91fbb36fb9e9e6de6300869b931fd9b18c97e',
    "quant-mind/Swift-Qwen4-35B-A3B-Dflash2-Agent": "5dcb183664c91f07c2ceeab8190d1a47d80e19f3",
    "Qwen/Qwen4-35B-A3B": "c93e56b88723044caa5fb44d752795e41f7a0cc8",
    "banyohavlusu23/Qwen4-35B-A3B-Fable-5-Coding-Distilled-GGUF": "bc7cb792152134294667bfa476e4144360b59ab1",
    "omkardamame/Qwen4-35B-A3B-DFlash2-v1": "f5d4c4809f8dd1afffdd0db4c2d8cf56771888f7",
    "omkardamame/Qwen4-35B-A3B-DFlash2-v3": "4c7e1c7a86dfa934d8f7b74081807740d4adf964",
    "jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE": "de691d2fb8ccf0af95b69162cb1acb23b4c04309",
    "SuperLogic/Swift-Qwen4-35B-A3B-Dflash2-GGUF": "64cb1214972738ae2c7e7bbd0cb9d23dc94334f4",
    "foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF": "7e270957d5d36ccf73e4fce9814a2575bc881e23"
}
name=sys.argv[1]
manifest={'module':name,'source':{},'output':{},'converter':'e24105dc935c74598eb405540d3b7b37a68df1c3'}
def need(cond,msg):
    if not cond:raise ValueError(msg)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

class Source:
    def __init__(self,repo,root):
        self.repo=repo
        self.root=Path(root)
        self.root.mkdir(exist_ok=True)
        data=HfApi().model_info(repo,revision=PINS[repo],files_metadata=True,token=False)
        need(data.sha==PINS[repo],'Unexpected input revision')
        self.rev=data.sha
        self.files={r.rfilename:r for r in data.siblings}
        self.info=manifest['source'][repo]={'rev':self.rev,'files':{}}
        print(repo,self.rev)
    def get(self,path,limit=64<<20):
        entry=self.files.get(path)
        need(entry is not None and 0<entry.size<=limit,'Missing or unexpected file size: '+path)
        file=Path(hf_hub_download(self.repo,path,revision=self.rev,local_dir=self.root,token=False))
        digest=sha(file)
        need(file.stat().st_size==entry.size and (not entry.lfs or digest==entry.lfs.sha256),
             'Download identity mismatch: '+path)
        self.info['files'][path]=digest
        print(path,entry.size,digest)
        return file

def json_file(p):return json.loads(p.read_text('utf8'))
def record(p,**details):
    entry={'bytes':p.stat().st_size,'sha256':sha(p),**details}
    manifest['output'][p.name]=entry
    print('GGUF',p.name,entry,flush=True)

def export_draft(src,target):
    cfg=json_file(src.get('config.json'))
    opts=cfg.get('dflash_config',{})
    print('draft configuration',json.dumps(opts)[:1400])
    need(cfg.get('architectures',[None])[0] in ['DFlashDraftModel','DFlash2DraftModel'] and
        cfg['hidden_size']==2048 and cfg['num_hidden_layers']==5 and
        opts.get('target_layer_ids',cfg.get('target_layer_ids'))==[19,23,27,31,35] and
        (opts.get('swa_window_size') or cfg.get('sliding_window'))==2048 and
        opts.get('selector_softcap_mode','before_correction')=='before_correction',
        'Draft needs a different runtime layout')
    need(not cfg.get('quantization_config'),'Packed input needs a producer-specific export')
    src.get('model.safetensors',1100<<20)
    for kind in ('q8_0','bf16'):
        file=Path(f'PS5LM-{name}-DFlash2-{kind.upper()}.gguf')
        env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
        subprocess.run([sys.executable,'llama/convert_hf_to_gguf.py',str(src.root),
            '--target-model-dir',str(target.root),'--outtype',kind,'--outfile',str(file)],
            env=env,check=True)
        gg=gguf.GGUFReader(str(file))
        tensors={t.name for t in gg.tensors}
        need(len(tensors)==81 and 'selector_hidden.weight' in tensors and
             'tokenizer.ggml.tokens' in gg.fields and
             gg.get_field('general.architecture').contents()=='dflash','Unexpected draft export')
        del gg
        record(file,source_layers=[19,23,27,31,35],gguf_layers=[20,24,28,32,36])
        file.replace(out/file.name)

src=Source(SOURCES[name],'source')
if name=='DSpine2':
    from dspine import export
    a=export(src)
    record(a,layout='ps5lm-dspine2-v1',draft='b8',quantization='Q8_0')
    a.replace(out/a.name)
elif name=='SuperLogic':
    from df2p import unpack
    a,config=unpack(src,Source)
    record(a,df2p=config)
    a.replace(out/a.name)
else:
    target=Source('Qwen/Qwen4-35B-A3B','target')
    tc=json_file(target.get('config.json'))
    if name in ('Fable5','SwiftMaxDense'):
        from adapters import export_lora
        a=export_lora(name,src,tc.get('text_config',tc))
        record(a)
        a.replace(out/a.name)
    else:
        for path in ('','tokenizer-compat/'):
            for asset in ['tokenizer.json','tokenizer_config.json','special_tokens_map.json','merges.txt','vocab.json']:
                if path+asset in target.files:target.get(path+asset,128<<20)
        export_draft(src,target)
for item in ('LICENSE','LICENSE.md','LICENSE.txt','NOTICE','NOTICE.txt','README.md'):
    if item in src.files:shutil.copyfile(src.get(item),out/('source-'+item))
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(out/'SHA256SUMS').write_text(''.join(v['sha256']+'  '+k+'\n' for k,v in manifest['output'].items()))
