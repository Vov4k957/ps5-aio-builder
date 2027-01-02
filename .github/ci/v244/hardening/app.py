"""Title-side changes after the final menu/profile overlays."""
from hashlib import sha256
from pathlib import Path
from edit import once
from cache import package
import sampling244
import stability


def settings(s):
    # The pinned title retains just the UI keys. Use the existing defaults
    # independently for malformed fields, including a corrupt download_dir.
    a = '    s.sounds        = j.value("sounds", s.sounds);'
    i = s.index(a)
    j = s.index('    return s;', i)
    fields = ['sounds', 'tools', 'introspect', 'report_kernel_log', 'report_explained']
    keys = fields + ['scratch_limit_gib', 'download_dir']
    if any(s[i:j].count('j.value("'+k+'"') != 1 for k in keys) or s[i:j].count('j.value(') != len(keys):
        raise ValueError('review saved title UI keys')
    body = ''.join(f'    if (j.contains("{k}") && j.at("{k}").is_boolean()) s.{k}=j.at("{k}").get<bool>();\n'
                   for k in fields)
    s = s[:i]+body+'''    if (j.contains("scratch_limit_gib") && j.at("scratch_limit_gib").is_number_unsigned() &&
        j.at("scratch_limit_gib").get<uint64_t>() <= UINT32_MAX)
        s.scratch_limit_gib=j.at("scratch_limit_gib").get<uint32_t>();
    if (j.contains("download_dir") && j.at("download_dir").is_string())
        s.download_dir=j.at("download_dir").get<std::string>();
'''+s[j:]
    return '#include "save244.hpp"\n'+once(s, r'''    std::ofstream out(path);
    out << j.dump(2) << "\n";
    return (bool) out;''', '    return save244::publish(path,j,2);')


def market(s):
    s = once(s, r'''    std::ofstream(data_path("downloads.json")) << j.dump(1) << "\n";''',
             r'''    if (!save244::publish(data_path("downloads.json"),j,1))
        ps5lm::log_line("downloads: could not publish queue\n");''')
    return '#include "save244.hpp"\n'+once(s, '''    for (const auto & e : j) {
        Download d;''', '''    for (const auto & e : j) {
        if (!e.is_object()) continue;
        bool valid = true;
        for (const auto *key : {"repo","file","sha256","dir","state","note","save_as","revision"})
            if (e.contains(key) && !e.at(key).is_string()) valid = false;
        for (const auto *key : {"bytes","resume"})
            if (e.contains(key) && !e.at(key).is_number_unsigned()) valid = false;
        if (!valid) continue;
        Download d;''')


def profile(s):
    # The frequent public telemetry snapshot is disposable. Only the durable
    # menu state must reach the drive before the old file is replaced.
    return once(s, 'offset==body.size() && (!snapshot || ::fchmod(fd,0644)==0)',
                'offset==body.size() && (snapshot ? ::fchmod(fd,0644)==0 : ::fsync(fd)==0)')


def title(s):
    s = stability.requests(s)
    # The menu-only boot also moves initial18 but has no Vulkan budget.
    a = '        models.rows=models.plan_rows(models.settings,models.budget_gib,models.running);'
    s = once(s, a, Path(__file__).with_name('budget244.inc').read_text()+'\n'+a)
    # Keep the 70-entry signed menu and the user-selected Windows environment.
    a = 'if (settings.tools && std::find(args.begin(), args.end(), "--tools") == args.end()) {'
    s = once(s,a,'''// Require same-origin browser requests even with scratch tools disabled.
        args.insert(args.end(), {"--cors-origins", "localhost"});
        '''+a)
    a = 'int64_t  trim_due = 0, last_trim = last, last_figures = last;'
    s = once(s,a,a+r'''
    // Opt in once at launch. No disk polling and no change in input cadence.
    const bool slow244 = ::access(data_path("busy-fps-10").c_str(), F_OK)==0;
    int64_t touch244=last, drawn244=last;
    ps5lm::log_line("dashboard244 busy_fps=%d\n",slow244?10:60);''')
    a = '''        if (ui_ok) {
            render();
            if (n % 60 == 45 && !take_request_file(data_path("screenshot")).empty()) {'''
    return once(s,a,'''        const bool capture244=ui_ok && n%60==45 && !take_request_file(data_path("screenshot")).empty();
        if (pad_active || usb.keyboard_activity || usb.mouse_activity)
            touch244=now;
        const bool skip244 = slow244 && live.state==ServerState::generating &&
            !restart_at && !capture244 && now-touch244>2000000 && now-drawn244<100000;
        if (ui_ok && !skip244) {
            drawn244=now;
            render();
            if (capture244) {''')


def install(app):
    sources = {"main.cpp":title, "activity.cpp":stability.activity,
               "model_plan.cpp":stability.model_costs, "model_plan.hpp":stability.model_info,
               "market.cpp":market, "settings.cpp":settings,
               "profile11.inc":profile, "package.hpp":package,
               "profile11.hpp":sampling244.menu, "dashboard.cpp":sampling244.dashboard,
               "groups.inc":sampling244.groups}
    changed = {f:op((app/f).read_text()) for f,op in sources.items()}
    # Keep the 70 serialized settings and their signature. The obsolete
    # verification selector must not suggest that Full is running in Direct.
    rows=once(changed['groups.inc'],
        '    option2(0,"PS5LM_FILE_CHECK","Быстрый — по метке PKG. Полный — читать все веса при запуске."),\n','')
    rows=once(rows,'Экран, проверка файлов и загрузка модели','Экран и загрузка модели')
    changed['groups.inc']=once(rows,'nCatalog2==(profile11::count-1)+5+nGroups2',
                                   'nCatalog2==(profile11::count-2)+5+nGroups2')
    changed['dashboard.cpp']=once(changed['dashboard.cpp'],
        'case 0:summary=v("PS5LM_FILE_CHECK");break;', 'case 0:summary="Direct";break;')
    # The bulk backend shares the vendor ABI, constants and scalar transform.
    vendor = app.parents[1]/'third_party/llama.cpp/vendor/hash'
    for name,pin in (
        ('sha256/sha256.h','6086b0330eafe9ddef74072738290bc268b2dcccae16bc6d6cde84dc7585ca07'),
        ('sha256/sha256.c','ba7a8ea69ad125385db28ef17e77be4a09dfdc30bb9532c30b259baaf670129c'),
        ('rotate-bits/rotate-bits.h','4a100f5e9b6bdc3e780bec38caeaec7f0edc87cf06b69b5bc1f87c2c867bdf23'),
    ):
        if sha256((vendor/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('review SHA-256 vendor input: '+name)
    changed['main.cpp']+='\n#include "startup-sha.inc"\n'
    with (app/'startup-sha.inc').open('x') as out:
        out.write(Path(__file__).with_name('startup-sha.inc').read_text())
    with (app/'save244.hpp').open('x') as out:
        out.write(Path(__file__).with_name('save.hpp').read_text())
    for f,body in changed.items():
        (app/f).write_text(body)
