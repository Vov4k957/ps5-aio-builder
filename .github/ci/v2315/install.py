"""Install on the validated 23.14 tree. No changes to inference kernels."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu
menu.defaults=ci/'menu-defaults.json'

def edit(p,old,new,count=1):
    text=p.read_text()
    if text.count(old)!=count:raise ValueError((p,old,text.count(old)))
    p.write_text(text.replace(old,new))

def install(root):
    app=root/'ps5/app'
    main=app/'main.cpp'
    for f in (ci/'crypto').glob('monocypher*'):
        shutil.copyfile(f,app/f.name)
    subprocess.run([sys.executable,ci/'makekey.py',ci.parent/'v244/owner.pub',app/'link-owner.hpp'],check=True)
    ph=app/'profile11.hpp'
    impl=app/'profile11.inc'
    edit(ph,'struct Profile {','struct Profile {\n    bool temporary15=false;')
    edit(impl,'    root=directory;','    temporary15=false;\n    root=directory;')
    edit(impl,'bool Profile::stage(const Page &p) {','bool Profile::stage(const Page &p) {\n    if(temporary15)return false;')
    edit(impl,'bool Profile::commit() {','''bool Profile::commit() {
    // A verified temporary boot may publish Ready, but never becomes a default.
    if(temporary15)return active==selected && valid_menu(active) && has_confirmed;''')
    for s in ['boot version=23.14 grid=', 'V23.14 package:', 'V23.14 draft candidates=']:
        edit(main,s,s.replace('23.14','23.15'))
    edit(main,'#include "screen_final.hpp"','#include "screen_final.hpp"\n#include "link-settings.hpp"')
    edit(main,'int main(int, char **) {','int main(int argc15, char **argv15) {')
    arm='if(!menu2313 && local_screen)profile.open(data_root());'
    edit(main,arm,arm+'''
    link_settings::Interface linkSettings;
    linkSettings.boot(profile,ps5lm13::stats().run,ps5lm13::us(),local_screen && !menu2313 && full,
               choice=="package",argc15,argv15);
    if(linkSettings.active())ps5lm13::log("link_settings boot step=%s temporary=1",linkSettings.step.c_str());''')
    anchor='ps5lm::log_line("Menu settings confirmed at Ready\\n");'
    edit(main,anchor,'''linkSettings.confirmed(profile,ps5lm13::us());
                if(linkSettings.active())ps5lm13::log("link_settings ready step=%s temporary=1",linkSettings.step.c_str());
                else '''+anchor)
    edit(main,'const bool slow2313=n%60==30;','''const bool slow2313=n%60==30;
        if(!restart_at && slow2313 && req.kind==Dashboard::Request::none && linkSettings.enabled){
            const bool free15=ps5lm13::stats().task.load()<0 && ps5lm::heap_requests_in_flight()==0 &&
                live.state!=ServerState::loading && live.state!=ServerState::generating;
            const bool idle15=serving && live.state==ServerState::ready && free15;
            const bool failed15=live.state==ServerState::failed || g_server_rc.load()>=0;
            if(linkSettings.poll(profile,ps5lm13::us(),idle15,failed15,free15)){
                req={Dashboard::Request::load,"package"};
                ps5lm13::log("link_settings request trial=%d",int(!linkSettings.next.empty()));
            }
        }''')
    # A rejected reservation and all late failures discard the signed request.
    busy='!restart2313::reserve()){'
    edit(main,busy,busy+'\n                linkSettings.cancel();')
    edit(main,'restart2313::cancel();','linkSettings.cancel();\n                restart2313::cancel();',3)
    anchor='''log_sink_flush(1000);
                sceSystemServiceLoadExec("/app0/eboot.bin", nullptr);
                // A successful LoadExec never returns.'''
    edit(main,anchor,'''log_sink_flush(1000);
                const char *args15[]={linkSettings.next.c_str(),nullptr};
                const bool apply15=guarded2312 && load_package2313 && !linkSettings.next.empty();
                sceSystemServiceLoadExec("/app0/eboot.bin",apply15 ? args15 : nullptr);
                // A successful LoadExec never returns.''')
    # Keep both the slow and fast build paths on the same implementation.
    build=root/'scripts/build-app.sh'
    link='"$obj/sha256.o" "$obj/dashboard.o"'
    edit(build,link,'"$obj/sha256.o" "$obj/mc15.o" "$obj/ed15.o" "$obj/dashboard.o"')
    marker='"$root/ps5/app/ps5cc" -O3 -I "$llama/vendor/hash"'
    edit(build,marker,'''# Detached signatures, pinned Monocypher 4.0.2. No key material in the package.
"$root/ps5/app/ps5cc" -O2 -ffunction-sections -c "$root/ps5/app/monocypher.c" -o "$obj/mc15.o"
"$root/ps5/app/ps5cc" -O2 -ffunction-sections -c "$root/ps5/app/monocypher-ed25519.c" -o "$obj/ed15.o"
'''+marker)
    menu.import_menu('--header',app)
    param=app/'sce_sys/param.json'
    data=json.loads(param.read_text())
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    title=data['localizedParameters']['en-US']
    assert data['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.14'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.15'+suffix
    title['titleName']='PS5LM V23.15'+suffix
    param.write_text(json.dumps(data,indent=2)+'\n')

if __name__=='__main__':
    if sys.argv[1]=='--snapshot':
        # Same schema, independent v23.15 menu-defaults.json.
        sys.path.insert(0,str(ci.parent/'v2314'))
        import profile as importer
        importer.menu.defaults=menu.defaults=ci/'menu-defaults.json'
        importer.capture(Path(sys.argv[2]),Path(sys.argv[3]))
    else:install(Path(sys.argv[1]))
