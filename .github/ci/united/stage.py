"""Stage an isolated PS5LM title. The CLI only creates a weight-free layout.

No signing, deployment or PKG production. Use a fresh destination. Supply only
the headless Klein build. The descriptor declares expected names, types and sizes only.
"""
import hashlib
import os
import stat
import json
from pathlib import Path
import secrets
import re
import shutil
import sys

PRESET = 'aisha-v9-6-distilled-bf16-ssd-512'
RUNTIME = Path('sce_module/libc.prx')
PARAM = Path('sce_sys/param.json')
TITLE = 'PPSA99575'
CONTENT = 'UP9000-PPSA99575_00-PS5LMVULKAN00001'
PROFILE = 'aisha-9.6-prototype-lora'
SD_LORA_FAMILY = 'FLUX.2 Klein 9B'
SD_LORA_ROOT = 'loras/sd/'
SD_LORA_DEFAULT = 'sd/FLUX2_KLEIN_UNLOCKED_V2.safetensors'
SD_LORA_DEFAULT_BYTES = 331378000
BINS = ('eboot.bin','klein.bin',RUNTIME.as_posix())
INVENTORY = 'ps5sd-inventory.json'
EMPTY = ('models/diffusion_models','models/text_encoders','models/vae',
         'models/embeddings','models/upscalers','loras','loras/sd')
# Snapshot 2026-12-31, fit and verified receipts. Names and byte counts
# are NOT fingerprints. Direct never accepts digests for weights.
KLEIN = {
    'diffusion-model':('models/diffusion_models/aisha_nsfw_beta_v9_6_distilled_bf16.safetensors',18157185168,'BF16'),
    'llm':('models/text_encoders/Qwen_Qwen3-8B-Q8_0.gguf',8709518880,'Q8_0'),
    'vae':('models/vae/flux2-vae.safetensors',336211292,'F32'),
}
FORBIDDEN = {'.cmd','.bat','.ps1','.py','.gguf','.safetensors','.ckpt','.sft','.pt','.pth','.onnx','.ggml'}



EDITOR = 'klein'
HANDOFF = 'sd-klein-v3'
LICENSES = ('PS5SD-LICENSE.txt','stable-diffusion.cpp-LICENSE.txt','ggml-LICENSE.txt','Monocypher-CC0.txt')
VIDEO_LICENSES = ('libwebp-COPYING.txt','libwebp-PATENTS.txt','libwebm-LICENSE.txt')


def editor_files():
    # Generated exclusively from LM policy. Do not copy model.txt, presets,
    # settings, API keys or tuning files from the standalone installation.
    settings=dict(tv_images=True,tv_api_key=True,fan='quiet',fan_target=85,
                  image_metadata=True,usb_copy='',default_presets={})
    encoded=json.dumps(settings,sort_keys=True,separators=(',',':')).encode()
    lines=['# name: Aisha 9.6 BF16 (K1, default adapter)',
           '# defaults: steps=4 cfg=1 width=512 height=512 sampler=euler loras='+SD_LORA_DEFAULT+':1']
    for role,(path,_,_) in KLEIN.items():
        lines.extend(['--'+role,'/app0/'+path])
    lines.extend(['--params-backend','diffusion=disk'])
    return {'klein/model.txt':(PRESET+'\n').encode(),
            'klein/presets/'+PRESET+'.txt':('\n'.join(lines)+'\n').encode(),
            'klein/settings.json':encoded}


def notices(folder,webm):
    require(type(webm) is bool and folder.is_dir(),'SD licenses')
    plain(folder)
    names=set()
    for f in folder.rglob('*'):
        plain(f)
        if f.is_dir():continue
        require(f.suffix.lower() in ('.txt','.md') and 0<f.stat().st_size<=4<<20,
                'invalid SD notice')
        names.add(f.relative_to(folder).as_posix())
    require(set(LICENSES)<=names and (not webm or set(VIDEO_LICENSES)<=names),'missing SD licenses')
    return sorted(names)


WEB_DOCS=('MODELS.md','API.md','KLEIN-PERF.md','PKG-LIBRARY.md','openapi.json')
WEB_FILES={'klein/icon0.png':'sce_sys/icon0.png', **{'klein/docs/'+n:'docs/'+n for n in WEB_DOCS}}


def web_schema(raw):
    # Keep the SD operation schemas, but advertise only this title's WEB surface.
    spec=document(raw)
    paths=spec['paths']
    a='/ps5sd/v1/app/'
    require('/sdcpp/v1/img_gen' in paths and '/ps5sd/v1/gallery' in paths,'SD OpenAPI')
    spec['info'].update(title='PS5LM · PS5SD WEB',description='Signed WEB visit on port 7860. '
        'Use the operator key once in the editor. K1 shares the FIFO. Its credentials and results are private.')
    spec['security']=[{'cookie':[]}]
    spec['components']['securitySchemes']={'cookie':dict(type='apiKey',name='ps5lm_sd_web',**{'in':'cookie'})}
    app=set(('openapi.json info docs/{name} console settings tags models models/active fit loras upscalers '
             'presets/{id} downloads storage storage/move storage/copy storage/restore icon.png '
             'manifest.webmanifest').split())
    for path,ops in list(paths.items()):
        name=path[len(a):]
        if path in ('/v1/models','/sdapi/v1/samplers','/sdapi/v1/schedulers','/sdapi/v1/options',
                    '/sdapi/v1/sd-models','/sdapi/v1/loras','/sdapi/v1/progress'):
            for verb in ('post','put','delete'):ops.pop(verb,None)
        elif path.startswith(('/v1/','/sdapi/')) or path in ('/sdcpp/v1/vid_gen','/sdcpp/v1/upscale'):
            del paths[path]
        elif path.startswith(a) and not name.startswith(('gallery','prompts','promptbooks')):
            if name not in app:del paths[path]
            elif name not in ('tags','fit'):
                for verb in ('post','put','delete'):ops.pop(verb,None)
        elif path==a+'gallery/copy':ops.pop('post',None)
    counts=dict(type='integer',minimum=0)
    progress=dict(type='object',additionalProperties=False,required=['completed','total'],properties={
        'completed':counts,'total':dict(type='integer',minimum=1),'unit':dict(type='string')})
    queue_row=dict(type='object',additionalProperties=False,required=['position','source','state','progress'],
        properties={'source':dict(type='string',enum=['WEB','Qwen Code']),'position':dict(type='integer',minimum=1),
          'state':dict(type='string',enum=['queued','generating','cancelling']),'stage':dict(type='string'),
          'progress':{'oneOf':[progress,{'type':'null'}]}})
    paths['/ps5sd/v1/queue']={'get':dict(summary='Read active WEB and Qwen Code jobs in processing order',
        operationId='sharedQueue',description='Owner tab only. First position includes the running job. '
        'Stage counters are null when unavailable. No job handles or input or output data.',
        responses={'200':{'description':'Read-only queue','content':{'application/json':{'schema':
            dict(type='object',required=['jobs'],additionalProperties=False,properties={
                'jobs':dict(type='array',items=queue_row)})}}},
            '401':{'description':'Login required'},'403':{'description':'Owner tab required'}})}
    paths[a+'web-return']={'post':dict(summary='Release WEB. Return to PS5LM waits for all owners and saves.',
        operationId='webReturn',requestBody={'required':True,'content':{'application/json':{'schema':{
            'type':'object','required':['finished'],'properties':{'finished':{'const':True}},
            'additionalProperties':False}}}},responses={'202':{'description':'Return requested'},
            '409':{'description':'Visit busy or closed'}})}
    public={'/','/ps5sd/v1/health','/ps5sd/v1/auth','/ps5sd/v1/auth/login',
            a+'openapi.json',a+'icon.png',a+'manifest.webmanifest'}
    for path,ops in paths.items():
        for verb,op in ops.items():
            if verb not in ('get','post','delete'):continue
            op['security']=[] if path in public else spec['security']
            if 'parameters' in op:
                op['parameters']=[p for p in op['parameters'] if p.get('name')!='X-PS5SD-Visit']
                if not op['parameters']:del op['parameters']
            headers=[]
            if verb!='get' and path!='/ps5sd/v1/gallery/archive':
                headers=['X-PS5SD-Request','X-PS5LM-Tab']
                if path in ('/sdcpp/v1/img_gen','/sdcpp/v1/txt_gen','/sdcpp/v1/upscale',a+'gallery',a+'gallery/keep'):
                    headers.append('X-PS5LM-Operation')
            elif path=='/ps5sd/v1/queue':headers=['X-PS5SD-Request','X-PS5LM-Tab']
            elif path=='/ps5sd/v1/auth':headers=['X-PS5LM-Tab']
            for header in headers:
                op.setdefault('parameters',[]).append({'name':header,'in':'header','required':True,
                    'schema':{'type':'string','pattern':'^1$' if header=='X-PS5SD-Request' else '^[0-9a-f]{32}$'}})
            if path.startswith('/ps5sd/v1/auth'):
                op['description']='Same-origin WEB visit. Session cookie is HttpOnly and SameSite=Strict. Only the owner tab may write.'
    # The separate standalone chat admission cannot be mixed with WEB.
    request=spec['components'].get('schemas',{}).get('ImgGenRequest',{})
    if request.get('if',{}).get('required')==['ps5sd_chat']:
        del request['if']
        request.pop('then',None)
    def strip_chat(node):
        if isinstance(node,dict):
            node.pop('ps5sd_chat',None)
            for value in node.values():strip_chat(value)
        elif isinstance(node,list):
            for value in node:strip_chat(value)
    strip_chat(spec)
    login=paths.get('/ps5sd/v1/auth/login')
    if login:
        post=login['post']
        post['requestBody']['content']['application/json']['schema']['properties']['key']={
            'type':'string','pattern':'^[a-f0-9]{64}$','writeOnly':True}
        post['responses']['409']={'description':'Visit owned by another tab'}
    return json.dumps(spec,ensure_ascii=False,separators=(',',':')).replace('ps5sd_key','ps5lm_sd_web').encode()


def web_files(sd):
    resources={}
    for dest,source in WEB_FILES.items():
        f=sd/source
        require(f.is_file() and 0<f.stat().st_size<=4<<20,'SD web resource '+source)
        raw=f.read_bytes()
        if source.endswith('openapi.json'):raw=web_schema(raw)
        if source.endswith('icon0.png'):require(raw.startswith(b'\x89PNG\r\n\x1a\n'),'SD icon')
        if source.endswith('PKG-LIBRARY.md'):
            # The standalone directions require a PC and are inapplicable to this title.
            raw=Path(__file__).with_name('README-RU.txt').read_bytes()
        if source.endswith(('MODELS.md','KLEIN-PERF.md')):
            raw=(b'# PS5 LM Direct\n\nSee PKG-LIBRARY.md for Dump Forge. No standalone downloads, '
                 b'model hashes or PC inventory are used here.\n\n## Standalone reference\n\n'+raw)
        if source.endswith('API.md'):
            raw=(b'# PS5LM WEB\n\nOnly signed WEB sessions serve this editor. Use the operator key, '
                 b'not the standalone credentials. The local OpenAPI lists enabled routes. Model hash lookup is disabled. '
                 b'Use Return to LM after jobs, saves and downloads finish.\n\n## Standalone reference\n\n'+raw)
        resources[dest]=raw
    return resources


def check_profile(title,webm):
    expected=editor_files()
    actual={f.relative_to(title).as_posix() for f in (title/EDITOR).rglob('*') if f.is_file()}
    require(actual==set(expected)|set(WEB_FILES) and all(0<(title/n).stat().st_size<=4<<20 for n in WEB_FILES) and
            all((title/n).read_bytes()==data for n,data in expected.items()),
            'editor profile')
    return list(expected)+list(WEB_FILES)+['licenses/klein/'+n for n in notices(title/'licenses/klein',webm)]


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(file):
    h = hashlib.sha256()
    with file.open('rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def put_json(path, value):
    with path.open('x', encoding='utf8') as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write('\n')


def document(raw):
    def unique(pairs):
        result=dict(pairs)
        require(len(result)==len(pairs),'duplicate field')
        return result
    return json.loads(raw,object_pairs_hook=unique)


def plain(path):
    s=path.lstat()
    require(not path.is_symlink() and not getattr(s,'st_file_attributes',0)&1024 and
            (path.is_dir() or (path.is_file() and s.st_nlink==1)),'linked or special input')


def layout_tree(root, *, exact):
    # Only the explicitly named empty leaves may exist in the layout.
    allowed={'models',*EMPTY}
    found=set()
    for name in ('models','loras','config','experts'):
        f=root/name
        if f.exists() or f.is_symlink():
            plain(f)
            require(f.is_dir(),'resource directory')
            if name in ('config','experts'):
                require(not any(f.iterdir()),'nonempty '+name)
                continue
            found.add(name)
            for x in f.rglob('*'):
                plain(x)
                rel=x.relative_to(root).as_posix()
                require(x.is_dir() and rel in allowed,'unexpected model entry')
                found.add(rel)
    if exact:require(found==allowed,'missing model directory')


MODULES='ps5lm-modules.v1'
def release_version(name):
    m=re.fullmatch(r'PS5 LM v([1-9][0-9]{1,3})(?:[.]r([1-9][0-9]{0,3}))?',name)
    require(m and 61<=int(m[1])<=1048 and (not m[2] or 2<=int(m[2])<=1000),'unexpected release')
    return f'01.{int(m[1])-49:03d}.{int(m[2] or 1)-1:03d}'


# The release template is offline. Pin only the public editor defaults.
def editor_policy():
    return dict(sdPreset='aisha-v9-6-distilled-bf16-ssd-512',
                sdSettings='aca9f37f5f5464181f92ca13a69bb327a19d8a77de5dd6e22412425b44df5b6c')


def no_stale_modules(title):
    require(not any(p.name.casefold()==MODULES for p in title.iterdir()),'stale module declaration')


def inventory(title,stamp):
    files={rel:dict(bytes=(title/rel).stat().st_size,sha256=digest(title/rel))
           for rel in (*BINS,PARAM.as_posix(),*check_profile(title,stamp['webm']))}
    for role,(path,size,kind) in KLEIN.items():
        files[path]=dict(role=role,bytes=size,stored_type=kind,sha256=None)
    files['loras/'+SD_LORA_DEFAULT]=dict(role='sd-lora',bytes=SD_LORA_DEFAULT_BYTES,
        stored_type='SAFETENSORS',family=SD_LORA_FAMILY,sha256=None)
    return dict(schema=2,pack_id=stamp['pack_id'],profile=PROFILE,mode='direct',files=files)


def inspect_source(folder):
    require(folder.is_dir() and not folder.is_symlink(), 'expected a title directory')
    for f in folder.rglob('*'):
        plain(f)
        require(not f.is_file() or f.suffix.lower() not in FORBIDDEN,'unexpected file in source')
        require(f.is_dir() or f.is_file(), 'unexpected file type')
        if f.is_file() and f.relative_to(folder).parts[0].lower() in ('models','loras'):
            require(f.name=='README.txt', 'input must be weight-free')
    for part in (PARAM, RUNTIME, 'eboot.bin'):
        f = folder / part
        require(f.is_file() and f.stat().st_size > 0, 'missing '+str(part))
    return document((folder / PARAM).read_bytes())


def stage(lm, sd, destination):
    for root in (lm,sd):plain(Path(root))
    lm, sd, destination = map(lambda p: Path(p).resolve(), (lm,sd,destination))
    require(not destination.exists() and all(not destination.is_relative_to(root)
            for root in (lm,sd)), 'use a new destination outside the input trees')
    p, s = inspect_source(lm), inspect_source(sd)
    layout_tree(lm,exact=False)
    no_stale_modules(lm)
    require(p['contentVersion']==release_version(p['localizedParameters']['en-US']['titleName']),'review integrated version')
    require(p['titleId']==TITLE and p.get('contentId')==CONTENT and s['titleId']=='PPSA99576', 'unexpected source titles')
    require(not (lm/'klein.bin').exists() and not (lm/'klein.json').exists(), 'duplicate editor')
    require(digest(lm/RUNTIME)==digest(sd/RUNTIME), 'different libc.prx, check SDK compatibility')
    require({f.relative_to(sd) for f in (sd/'sce_module').rglob('*') if f.is_file()}=={RUNTIME},
            'unreviewed SD runtime dependencies')
    require(digest(lm/'eboot.bin')!=digest(sd/'eboot.bin'), 'same executable twice')
    require((lm/'payloads/ps5lm-ftpsrv.elf').stat().st_size>0, 'missing FTP payload')
    for binary in (lm/'eboot.bin',sd/'eboot.bin'):
        with binary.open('rb') as stream:
            require(stream.read(4)==bytes.fromhex('4f153d1d'),'SELF signature')
    engine=document((sd/'klein-engine.json').read_bytes())
    pins=editor_policy()
    require(pins['sdPreset']==PRESET and re.fullmatch('[0-9a-f]{64}',pins['sdSettings']),
            'LM editor policy')
    profile={**editor_files(),**web_files(sd)}
    require(hashlib.sha256(profile['klein/settings.json']).hexdigest()==pins['sdSettings'],'settings policy')
    require(not (lm/EDITOR).exists() and not (lm/'licenses/klein').exists(),'reserved K1 path')
    webm=engine.get('webm')
    require(webm is True and set(notices(sd/'licenses',webm))==set(LICENSES+VIDEO_LICENSES),'unexpected SD notices')
    driver=engine.get('radv_sha256')
    require(isinstance(driver,str) and re.fullmatch('[0-9a-f]{64}',driver) and
            engine.get('headless') is True and engine==
            {'protocol':'SD2-K1','headless':True,'web_ui':'sd-web-v1','handoff':HANDOFF,'webm':webm,'radv_sha256':driver,'sha256':digest(sd/'eboot.bin')},
            'editor provenance')
    for option in ('sdkVersion','requiredSystemSoftwareVersion'):
        require(p[option]==s[option],option+' mismatch')
    # One param.json. Preserve LM's flexible memory and SD's page table
    # requirements. Actual resulting direct memory must be measured on PS5.
    for group in ('kernel','amm'):
        for k,value in s[group].items():
            target=p.setdefault(group,{})
            require(target.setdefault(k,value)==value,'conflicting memory option '+k)
    destination.mkdir()
    title=destination/p['titleId']
    # Never import a standalone package receipt or a conditioning inventory.
    def excluded(directory,names):
        if Path(directory)==lm:return ['ps5lm-pack.id','ps5sd-inventory.json']
        return ['param.json'] if Path(directory)==lm/'sce_sys' else []
    shutil.copytree(lm,title,ignore=excluded)
    put_json(title/PARAM,p)
    shutil.copyfile(sd/'eboot.bin', title/'klein.bin')
    for rel in BINS:
        f=title/rel
        f.chmod(0o755)
        if os.name!='nt':require(stat.S_IMODE(f.stat().st_mode)==0o755,'executable mode')
    require(digest(title/'klein.bin')==engine['sha256'],'editor copy')
    for name,data in profile.items():
        f=title/name
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('xb') as stream:stream.write(data)
    shutil.copytree(sd/'licenses',title/'licenses/klein')
    for name in notices(sd/'licenses',webm):
        require(digest(title/'licenses/klein'/name)==digest(sd/'licenses'/name),'SD notice copy')
    for sub in EMPTY:
        (title/sub).mkdir(parents=True,exist_ok=True)
    layout_tree(title,exact=True)
    stamp={'protocol':'SD2-K1','headless':True,'web_ui':'sd-web-v1','preset':PRESET,'profile':PROFILE,'webm':webm,'handoff':HANDOFF,
           'mode':'direct','approval_sha256':None,
           'sha256':{f:digest(title/f) for f in BINS}}
    # Both RADV/GGML implementations are linked into the respective SELF.
    # Each new assembly gets a fresh cache identity even with identical executables.
    stamp.update(cache_abi='SD2-K1-direct-v1',radv_sha256=driver,settings_sha256=pins['sdSettings'])
    identity=hashlib.sha256(secrets.token_bytes(32)+json.dumps(stamp,sort_keys=True).encode()).hexdigest()[:32]
    stamp['pack_id']=identity
    with (title/'ps5lm-pack.id').open('xb') as out:
        out.write(b'PS5LM13\n'+identity.encode('ascii')+b'\n')
    put_json(title/INVENTORY,inventory(title,stamp))
    stamp['inventory_sha256']=digest(title/INVENTORY)
    put_json(title/'klein.json',stamp)
    return title,dict(klein=stamp,version=p['contentVersion'],title=p['localizedParameters']['en-US']['titleName'])
