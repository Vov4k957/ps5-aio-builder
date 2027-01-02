"""Opt-in, weight-free K1 layout ZIP. Never builds, signs or installs a PKG."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import stat
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __name__=='__main__':sys.path.insert(0,str(Path(__file__).resolve().parent))
import stage
from stage import BINS, CONTENT, INVENTORY, PARAM, PROFILE, TITLE, digest, document, plain, require

# Reuse release naming and README without changing the standalone archive policy.
source=Path(__file__).resolve().parents[1]/'v2313/archive.py'
spec=importlib.util.spec_from_file_location('lm_archive',source)
lm_archive=importlib.util.module_from_spec(spec)
spec.loader.exec_module(lm_archive)
lm_archive.README=Path(__file__).with_name("README-RU.txt")


def validate(root,variant,binding):
    root=Path(root)
    plain(root)
    require(root.name==TITLE==lm_archive.TITLE and CONTENT==lm_archive.CONTENT,'title')
    stage.layout_tree(root,exact=True)
    stage.no_stale_modules(root)
    expected_version=stage.release_version(lm_archive.release_title(variant))
    entries={}
    for f in sorted(root.rglob('*')):
        plain(f)
        name=f.relative_to(root).as_posix()
        require(f.name.casefold() not in ('app-args.txt','env.txt') and
                f.suffix.casefold() not in stage.FORBIDDEN and
                not (f.name.casefold()=='param.json' and name!=PARAM.as_posix()),'forbidden file')
        require(name not in ('config','experts') or f.is_dir(),'unexpected resource')
        if name in ('config','experts'):continue
        if f.is_dir() and not any(f.iterdir()):require(name in stage.EMPTY,'unexpected empty directory')
        entries[TITLE+'/'+name+('/' if f.is_dir() else '')]=f
    require(len({n.casefold() for n in entries})==len(entries),'duplicate path')
    for name in (*BINS,PARAM.as_posix(),'klein.json','ps5lm-pack.id',INVENTORY):
        require(TITLE+'/'+name in entries and (root/name).stat().st_size>0,'missing '+name)
    p=document((root/PARAM).read_bytes())
    require(p['titleId']==TITLE and p['contentId']==CONTENT and
            p['localizedParameters']['en-US']['titleName']==lm_archive.release_title(variant) and
            p['masterVersion']=='01.00' and p['contentVersion']==expected_version and re.fullmatch(r'01\.\d{3}\.\d{3}',p['contentVersion']),'release identity')
    if 'PS5LM_BUILD_NUMBER' in os.environ:
        version=f"01.{11+int(os.environ['PS5LM_BUILD_NUMBER'])-60:03d}.{int(os.environ['PS5LM_BUILD_ATTEMPT'])-1:03d}"
        require(version==p['contentVersion'],'release version')
    require((root/'klein.json').stat().st_size<=2048 and (root/INVENTORY).stat().st_size<=2<<20,'descriptor size')
    stamp=document((root/'klein.json').read_bytes())
    require(binding==dict(klein=stamp,version=p['contentVersion'],title=lm_archive.release_title(variant)),
            'desktop binding')
    require(len(stamp)==15 and stamp['handoff']==stage.HANDOFF and stamp['protocol']=='SD2-K1' and stamp['profile']==PROFILE and stamp['preset']==stage.PRESET and
            stamp.get('web_ui')=='sd-web-v1' and stamp['headless'] is True and stamp['mode']=='direct' and stamp['approval_sha256'] is None and
            stamp['cache_abi']=='SD2-K1-direct-v1' and re.fullmatch('[a-f0-9]{64}',stamp['radv_sha256']) and
            re.fullmatch('[a-f0-9]{64}',stamp['settings_sha256']),'editor policy')
    require(stamp['sha256']=={f:digest(root/f) for f in BINS} and
            stamp['sha256']['eboot.bin']!=stamp['sha256']['klein.bin'],'executable digest')
    require(re.fullmatch('[a-f0-9]{32}',stamp['pack_id']) and stamp['pack_id']!='0'*32 and
            (root/'ps5lm-pack.id').read_bytes()==('PS5LM13\n'+stamp['pack_id']+'\n').encode(),'package marker')
    require(stamp['inventory_sha256']==digest(root/INVENTORY) and
            document((root/INVENTORY).read_bytes())==stage.inventory(root,stamp),'inventory')
    entries[lm_archive.README.name]=lm_archive.README
    exact=set(stage.editor_files()) | set(stage.WEB_FILES) | {
        'licenses/klein/'+n for n in stage.LICENSES+stage.VIDEO_LICENSES}
    for key,path in entries.items():
        if path.is_dir():continue
        rel=key.removeprefix(TITLE+'/')
        require(rel in exact or re.fullmatch(
            r'README-RU\.txt|(?:eboot|klein)\.bin|klein\.json|ps5lm-pack\.id|ps5sd-inventory\.json|'
            r'sce_module/libc\.prx|sce_sys/(?:param\.json|icon0\.png|pic[01]\.dds)|'
            r'assets/fonts/(?:(?:manrope-(?:200|500|600)|dejavu-sans-mono)\.huifont|(?:manrope|DejaVu)-LICENSE\.txt)|'
            r'assets/audio/sfx/glass/(?:NOTICE\.txt|(?:back|complete|error|focus|launch|modal_close|modal_open|notify|select|tab|toggle|type)_01\.wav)|'
            r'payloads/(?:ps5lm-ftpsrv|ps5-exporter)(?:\.elf|-(?:LICENSE|NOTICE)\.txt)',rel),
            'unexpected file in layout')
        data=path.read_bytes()
        require(data and not data.startswith((b'GGUF', b'PK\x03\x04')) and not re.search(
            rb'(?:gh[pousr]_|hf_)[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{40,}|'
            rb'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----\s+[a-zA-Z0-9+/]{32}|[A-Za-z]:[\\/]Users[\\/]',data),
            'unsafe title file')
    return entries


def archive(root,output,variant,binding):
    entries=validate(root,variant,binding)
    require(not Path(output).resolve().is_relative_to(Path(root).resolve()),'separate output')
    expected={name:digest(f) for name,f in entries.items() if f.is_file()}
    with ZipFile(output,'x',compression=ZIP_DEFLATED) as z:
        for name,f in entries.items():
            info=ZipInfo(name)
            info.create_system=3
            executable=name in {TITLE+'/'+rel for rel in BINS}
            info.external_attr=((stat.S_IFDIR|0o755) if f.is_dir() else
                                (stat.S_IFREG|(0o755 if executable else 0o644)))<<16
            if f.is_dir():info.external_attr|=0x10
            z.writestr(info,b'' if f.is_dir() else f.read_bytes(),compress_type=ZIP_DEFLATED)
    with ZipFile(output) as z:
        require(z.testzip() is None and z.namelist()==list(entries),'archive members')
        for name,f in entries.items():
            item=z.getinfo(name)
            require(item.is_dir()==f.is_dir(),'archive path')
            if item.is_dir():continue
            require(hashlib.sha256(z.read(name)).hexdigest()==expected[name],'archive digest')
            mode=0o755 if name in {TITLE+'/'+rel for rel in BINS} else 0o644
            require(item.create_system==3 and (item.external_attr>>16)&0o777==mode,'file mode')
    # Also catch a source or receipt modified while writing the archive.
    require(validate(root,variant,binding)==entries,'layout changed')


def layout(lm,sd,destination,variant):
    root,binding=stage.stage(lm,sd,destination)
    output=root.parent/'United-layout.zip'
    archive(root,output,variant,binding)
    return output


if __name__=='__main__':
    if len(sys.argv)!=5:raise SystemExit('archive_k1.py LM_TITLE SD_TITLE NEW_DIRECTORY VARIANT')
    print(layout(*sys.argv[1:]))
