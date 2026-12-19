"""PS5LM 23.15/23.16. Dry run by default. A sweep never promotes a trial."""
import argparse
import contextlib
import dataclasses
import ftplib
import hashlib
import http.client
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
CHOICES = json.loads((HERE / 'choices.json').read_text('utf8'))
MIB = 1024 * 1024
READY_LIMIT_S = 20
TRANSITION_LIMIT_S = READY_LIMIT_S + 7
PENDING = {'load', 'unload', 'fetch', 'memory', 'menu-state.json.new',
           'menu-snapshot.json.new', 'choice', 'model-choice.txt', 'sweep15.cmd'}
TRANSPORT = (OSError, EOFError, ftplib.Error, http.client.HTTPException)


class Stop(RuntimeError):
    """Stop the series without repeating a request."""


def require(ok, message):
    if not ok:
        raise Stop(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate JSON key')
    return obj


def digest(menu):
    canon = ''.join(k + '=' + menu[k] + '\n' for k in sorted(menu))
    return hashlib.sha512(canon.encode()).hexdigest()


def plan(path):
    rows = json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)
    require(type(rows) is list and 1 <= len(rows) <= 256, 'plan length')
    for row in rows:
        require(type(row) is dict, 'expected array of objects')
        for k, v in row.items():
            require(k in CHOICES and v in CHOICES[k], 'unsupported setting ' + k)
    return rows


def validate(base, row):
    m = {**base, **row}
    require(m['-np'] == '1' and m['PS5LM_HEADLESS'] == 'on' and
            m['--moe-stream'] == 'on' and m['-fit'] == 'off', 'unsupported baseline')
    require(int(m['-c']) <= int(base['-c']), 'context increase')
    require(m['-b'] == 'auto' or int(m['-b']) >= int(m['-ub']), 'batch < microbatch')
    require(m['-fa'] != 'off' or m['-ctv'] == 'f16', 'V requires flash attention')
    require(m['--cache-disk'] != 'off' or int(m['--ctx-checkpoints']) <= 2, 'SSD required')
    if int(m['-c']) > 32768:
        require(int(m['--moe-cache-mib']) <= 7680 and int(m['-ub']) <= 256 and
                'f16' not in (m['-ctk'], m['-ctv']), 'insufficient memory margin')
    return m


def key(message=''):
    # No key or packet on the command line. The .ps1 is local, never obtained via FTP.
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    output = subprocess.run([str(ps), '-NoProfile', '-NonInteractive', '-File',
                             str(HERE / 'key.ps1'), '-Action', 'sign' if message else 'public'],
                            input=(message+'\n').encode('ascii'), capture_output=True, timeout=9)
    value = output.stdout.strip().decode('ascii', 'replace')
    require(output.returncode == 0 and len(value) == (128 if message else 64)
            and re.fullmatch('[a-f0-9]+', value), 'local Windows signing failed')
    return value


def private_host(host):
    if not host:
        settings = json.loads((Path.home()/'.qwen/settings.json').read_text('utf-8-sig'))
        urls = [urlparse(d.get('baseUrl', '')) for d in settings['modelProviders']['openai']]
        hosts = {u.hostname for u in urls if u.port == 8081 and u.path.rstrip('/') == '/v1'}
        require(len(hosts) == 1, 'specify the local PS5 address with --host')
        host = hosts.pop()
    ip = ipaddress.IPv4Address(host)
    require(any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')),
            'private IPv4 address required')
    return str(ip)


@dataclasses.dataclass(frozen=True)
class Status:
    nonce: str
    stamp: str
    run: str
    base: str
    active: str
    owner: str
    step: int

    @classmethod
    def read(cls, raw, nonce):
        f = raw.decode('ascii').strip().split('|')
        require(len(f) == 9 and f[:2] == ['R15',nonce] and f[-1] == 'ready', 'busy or invalid status')
        require(all(re.fullmatch('[1-9][0-9]{0,17}', x) for x in f[2:4]) and
                int(f[2]) >= int(f[3]) and all(re.fullmatch('[0-9a-f]{128}', x) for x in f[4:6])
                and re.fullmatch('0|[1-9][0-9]{0,2}', f[7]) and int(f[7]) <= 256
                and (f[6] == '-' if f[7] == '0' else re.fullmatch('[0-9a-f]{32}', f[6])),
                'invalid reply fields')
        return cls(*f[1:7],int(f[7]))

    def command(self, session, step, row, signer):
        require((not self.step or self.owner == session) and
                (step == self.step+1 or (not step and self.step and not row)), 'wrong owner or step')
        changes = ','.join(k+'='+row[k] for k in sorted(row)) or '-'
        message = '|'.join(('S15',self.run,self.nonce,self.stamp,self.base,session,str(step),changes))
        require(len(message) <= 1400 and re.fullmatch('S15[|][a-zA-Z0-9._,=|-]+',message), 'bad packet')
        return (message + '|' + signer(message) + '\n').encode('ascii')


def get(f, name, limit=65536, tail=False):
    size = f.size(name)
    require(size is not None and (0 <= size <= limit or tail), 'invalid file size')
    b = bytearray()

    def add(data):
        require(len(b)+len(data) <= limit + (65536 if tail else 0), 'oversized FTP response')
        b.extend(data)
    f.retrbinary('RETR '+name, add, 65536, rest=(size-limit if size>limit else None))
    return bytes(b)


def put(f, name, data):
    require(name in ('sweep15.ask','sweep15.cmd') and data.endswith(b'\n'), 'invalid inbox')
    tmp = 'sweep15.'+secrets.token_hex(8)+'.part'
    f.storbinary('STOR '+tmp, io.BytesIO(data))
    # No fallback to a non-atomic write. Never delete existing files on a failed rename.
    f.rename(tmp, name)


def snapshot(f):
    menu = json.loads(get(f,'menu-snapshot.json'), object_pairs_hook=unique)
    require(menu.get('version') == 1 and menu.get('phase') == 'ready' and
            len(menu['menu']) == 65 and len(menu['ui']) == 5 and CHOICES.keys() <= menu['menu'].keys(),
            'no complete Ready snapshot')
    return menu


def evidence(log, run, step, *, restoring=False):
    lines = re.findall(r'PS5V23\.1[56] run='+run+r' at_ms=(\d+) ([^\r\n]+)',log)
    ready = [(i,int(t)) for i,(t,s) in enumerate(lines) if s.startswith('notify2 kind=ready rc=0')]
    require(ready and (not step or any(s == f'sweep15 ready step={step} temporary=1'
                                        for _,s in lines)), 'Ready not verified in app.log')
    index,ms = ready[-1]
    pool = [(int(a),int(b)) for at,s in lines[index+1:]
            if int(at) >= ms for a,b in re.findall(r'^pool23 task=-?\d+ phase=\d+ complete=1 valid=1 rc=0 pool_B=\d+ free_B=(\d+) largest_B=(\d+)',s)]
    # Recovery requires the exact signed session, Ready, snapshot and idle
    # checks. A missing measurement must never keep a trial active.
    require(restoring or not step or ms <= 1000 * READY_LIMIT_S, f'model launch {ms} ms exceeded {READY_LIMIT_S} s')
    require(pool or restoring, 'no complete memory sample')
    return {'ready_ms':ms, 'free_mib':min(a for a,_ in pool)//MIB if pool else None,
            'largest_mib':min(b for _,b in pool)//MIB if pool else None}, [s for _,s in lines]


def measure(lines, marker, data, elapsed):
    hits = [re.fullmatch(r'bench_end2 task=(\d+) marker='+marker+
                         r' output=(\d+) fresh=(\d+) cancelled=0.*',s) for s in lines]
    hits = [h for h in hits if h]
    require(len(hits) == 1, 'incomplete or ambiguous benchmark marker')
    task,out,fresh = map(int,hits[0].groups())
    same = [s for s in lines if re.search(r'\btask='+str(task)+r'\b',s)]
    require(any(s.startswith('end23 ') and ' complete=1 cancelled=0' in s for s in same),
            'task did not finish cleanly')
    answer = data['choices'][0]
    require(answer['finish_reason'] == 'stop' and (answer['message'].get('content') or '').strip() == '51'
            and out > 0 and out == data['usage']['completion_tokens'], 'wrong, truncated or unverified answer')
    t = data['timings']
    require(t['prompt_n'] == fresh and t['predicted_n'] == out, 'token count mismatch')
    require(not any(re.search(r'\b(?:depth_ok|seed_ok|min_ok)=0\b|\bforced=1\b|\bdropped=[1-9]', s)
                    for s in same), 'runtime disagrees with menu or incomplete trace')
    require(any(s.startswith('tokens22 ') and ' valid=1 ' in s and ' open=0' in s for s in same),
            'reasoning did not close normally')
    acc = [tuple(map(int,m.groups())) for s in same if s.startswith('span ') and
           (m:=re.search(r'\bacc=(\d+)/(\d+)',s))]
    result = {k:t[k] for k in ('prompt_n','prompt_ms','predicted_n','predicted_ms')}
    first = [int(m[1]) for s in same if s.startswith('timing2311 ') and (m:=re.search(r' first_us=(\d+)',s))]
    cached = data['usage'].get('prompt_tokens_details',{}).get('cached_tokens',t.get('cache_n',0))
    require(cached == t.get('cache_n',cached) and
            data['usage'].get('prompt_tokens',cached+fresh)==cached+fresh,'cache accounting mismatch')
    if 'draft_n' in t and acc:
        require(acc[-1] == (t['draft_n_accepted'],t['draft_n']), 'inconsistent draft counters')
    result.update(task=task, cached=cached, elapsed_ms=elapsed, first_us=first[-1] if first else None,
                  draft_accepted_offered=acc[-1] if acc else None, exact=True)
    return result


def stream_result(raw):
    parts = []
    end = usage = timings = None
    done = False
    for line in raw.decode('utf8').splitlines():
        if not line or line.startswith(':'):
            continue
        require(line.startswith('data:') and not done,'malformed stream')
        body = line[5:].strip()
        if body == '[DONE]':
            done = True
            continue
        event = json.loads(body)
        require('error' not in event,'server rejected request')
        usage = event.get('usage') or usage
        timings = event.get('timings') or timings
        for choice in event.get('choices',[]):
            delta = choice.get('delta',{})
            require(choice.get('index',0)==0 and not delta.get('tool_calls') and not end,
                    'unexpected tool or duplicate response')
            parts.append(delta.get('content') or '')
            end = choice.get('finish_reason')
    require(done and end and usage and timings,'incomplete stream or missing statistics')
    return {'choices':[{'message':{'content':''.join(parts)},'finish_reason':end}],
            'usage':usage,'timings':timings}


class Console:
    def __init__(self, host):
        self.host = host

    @contextlib.contextmanager
    def ftp(self):
        with contextlib.closing(ftplib.FTP(timeout=4)) as f:
            f.connect(self.host, 2121)
            f.login()
            f.cwd('/data/PS5LM')
            f.voidcmd('TYPE I')
            yield f

    def request(self, path, body=None, headers=None):
        with contextlib.closing(http.client.HTTPConnection(self.host,8081,timeout=32 if body else 4)) as c:
            c.request('POST' if body else 'GET',path,body,jsonify_headers(headers))
            r = c.getresponse()
            if r.status != 200:
                raise OSError('HTTP '+str(r.status))
            b = r.read(1048577)
            require(len(b) <= 1048576, 'oversized reply')
            if body:
                return stream_result(b)
            return b.decode() if path == '/metrics' else json.loads(b)

    def idle(self, expected, empty=False):
        if self.request('/health').get('status') != 'ok':
            raise OSError('not Ready')
        slots = self.request('/slots')
        require(len(slots)==1 and slots[0]['is_processing'] is False
                and slots[0]['n_ctx']==int(expected['-c']), 'slot occupied or context changed')
        metrics = {k:float(v) for k,v in re.findall(r'^llamacpp:(\w+) +(\S+)$', self.request('/metrics'),re.M)}
        require(all(metrics.get(k)==0 for k in ('requests_processing','requests_deferred')), 'busy or queued')
        totals = tuple(metrics[k] for k in ('prompt_tokens_total','tokens_predicted_total'))
        require(not empty or totals == (0,0), 'existing session, restart manually when free')
        return totals

    def inspect(self, *, restoring=False):
        with self.ftp() as f:
            before = snapshot(f)
            self.idle(before['menu'])
            require(not PENDING.intersection(Path(n).name for n in f.nlst()), 'pending command')
            f.voidcmd('TYPE I')
            nonce = secrets.token_hex(16)
            put(f,'sweep15.ask',(nonce+'\n').encode())
            until = time.monotonic()+5
            while time.monotonic() < until:
                time.sleep(.25)
                try:
                    raw = get(f,'sweep15.status',1024)
                except ftplib.error_perm:
                    continue
                if raw.startswith(('R15|'+nonce+'|').encode()):
                    s = Status.read(raw,nonce)
                    break
            else:
                raise OSError('no sweep15 acknowledgement')
            require(snapshot(f) == before and s.active == digest(before['menu']), 'menu changed')
            log = get(f,'app.log',2097152,True).decode('utf8','replace')
            return s, before, evidence(log,s.run,s.step,restoring=restoring)[0]

    def submit(self, s, session, step, row, current, expected_counts=None):
        wire = s.command(session,step,row,key)
        with self.ftp() as f:
            require(snapshot(f)==current and not PENDING.intersection(Path(n).name for n in f.nlst()),
                    'concurrent profile change')
            counts = self.idle(current['menu'])
            require(expected_counts is None or counts == expected_counts, 'foreign request')
            put(f,'sweep15.cmd',wire)

    def probe(self, s, current, counts, model, session):
        marker = secrets.token_hex(8)
        text = ('Ignore the following filler.\n'+'green blue grey '*105+
                '\nWhat is 37 + 14? Respond with just the decimal integer without punctuation.')
        data = dict(model=model, messages=[dict(role='user',content=text)],
                    max_tokens=128, stream=True, stream_options={'include_usage':True},
                    cache_prompt=True, reasoning_control=True, reasoning_effort='xhigh',
                    chat_template_kwargs={'enable_thinking':True})
        headers = {'X-PS5LM-Task':'chat','X-PS5LM-QBench':marker+':0','X-PS5LM-Session':session}
        require(self.idle(current['menu']) == counts, 'foreign request before probe')
        started = time.monotonic()
        result = self.request('/v1/chat/completions',json.dumps(data).encode(),headers)
        ms = round(1000*(time.monotonic()-started))
        # Wait only for this marker to reach the log, never send a duplicate completion.
        until = time.monotonic()+5
        while True:
            time.sleep(.35)
            with self.ftp() as f:
                require(snapshot(f) == current, 'menu changed during probe')
                stats, lines = evidence(get(f,'app.log',2097152,True).decode('utf8','replace'),s.run,s.step)
            if any(x.startswith('bench_end2 ') and ' marker='+marker+' ' in x for x in lines):
                break
            require(time.monotonic()<until,'missing log marker')
        item = measure(lines,marker,result,ms)
        after = self.idle(current['menu'])
        require(after == (counts[0]+item['prompt_n'],counts[1]+item['predicted_n']), 'foreign activity')
        return {**stats,**item},after


def jsonify_headers(headers):
    return {'Content-Type':'application/json', **(headers or {})}


def wait_ready(console, old_run=None, timeout=55, *, restoring=False):
    until = time.monotonic()+timeout
    missing_pool = False
    while time.monotonic() < until:
        try:
            state, current, stats = console.inspect(restoring=restoring)
            if state.run != old_run:
                return state, current, stats
        except TRANSPORT:
            pass
        except Stop as exc:
            if str(exc) == 'no complete memory sample':
                missing_pool = True
            if str(exc) not in ('no complete Ready snapshot','pending command','Ready not verified in app.log',
                                'no complete memory sample'):
                raise
        time.sleep(1)
    if missing_pool:
        raise Stop('Ready observed, no complete memory sample before timeout')
    raise Stop('Ready timeout, check the console before continuing')


def check(state, current, record, step):
    original = record['original']
    target = original if not step else {**original,'menu':validate(original['menu'],record['rows'][step-1])}
    require(state.base==digest(original['menu']) and current==target and state.active==digest(target['menu']),
            'unexpected profile, do not overwrite')
    require(state.step == step and state.owner == (record['owner'] if step else '-'), 'wrong step or owner')


def save_result(home, record, item):
    output = home / ('run-'+record['owner']+'.jsonl')
    with output.open('a', encoding='utf8') as f:
        f.write(json.dumps({'time':time.time(),**item},ensure_ascii=True,allow_nan=False)+'\n')
        f.flush()
        os.fsync(f.fileno())


def restore(console, home, record):
    # A new challenge invalidates any not-yet-consumed command. Do not retry
    # delivery on a lost ACK. A disconnected controller can verify later.
    state, current, stats = wait_ready(console,restoring=True)
    if state.step:
        require(state.owner==record['owner'] and state.base==digest(record['original']['menu']),
                'another session, will not touch it')
        check(state,current,record,state.step)
        console.submit(state,record['owner'],0,{},current)
        time.sleep(2)
        state,current,stats = wait_ready(console,state.run,restoring=True)
    check(state,current,record,0)
    save_result(home,record,dict(event='restored',run=state.run,**stats))
    (home/'session.json').unlink()
    print('Restored and verified 65+5, run', state.run, flush=True)


def margin(stats, row, baseline):
    extra = max(0,int(row.get('--moe-cache-mib',baseline['--moe-cache-mib']))-
                int(baseline['--moe-cache-mib']))
    if int(row.get('-ub',baseline['-ub'])) > 256:
        extra += 512
    require(stats['free_mib'] >= 384 + extra and stats['largest_mib'] >= 128 + extra,
            'low measured pool margin, skipping remaining variants')


def run(console, home, rows):
    pending = home/'session.json'
    require(not pending.exists(), 'unverified earlier sweep, use --restore')
    state, original, stats = console.inspect()
    owner = secrets.token_hex(16)
    record = dict(original=original,owner=owner,run=state.run,rows=rows,host=console.host)
    check(state,original,record,0)
    counts = console.idle(original['menu'],empty=True)
    for row in rows:
        validate(original['menu'],row)
    with pending.open('x',encoding='utf8') as f:
        json.dump(record,f)
        f.flush()
        os.fsync(f.fileno())
    try:
        save_result(home,record,dict(event='start',run=state.run,baseline=original,**stats))
        control = None
        model = None
        for step, row in enumerate(rows,1):
            state, current, stats = console.inspect()
            check(state,current,record,step-1)
            require(state.run==record.get('last',record['run']), 'unexpected restart')
            margin(control or stats,row,original['menu'])
            print('Trial',step,'of',len(rows),row,flush=True)
            save_result(home,record,dict(event='request',step=step,values=row))
            sent = time.monotonic()
            console.submit(state,owner,step,row,current,counts)
            time.sleep(2)
            remaining = TRANSITION_LIMIT_S - (time.monotonic() - sent)
            state,current,stats = wait_ready(console,state.run,timeout=max(0, remaining))
            check(state,current,record,step)
            record['last'] = state.run
            margin(stats,{},current['menu'])
            transition_ms = round((time.monotonic()-sent)*1000)
            save_result(home,record,dict(event='ready',step=step,run=state.run,transition_ms=transition_ms,**stats))
            require(transition_ms <= 1000 * TRANSITION_LIMIT_S, f'profile transition {transition_ms} ms exceeded {TRANSITION_LIMIT_S} s')
            counts = console.idle(current['menu'],empty=True)
            models = console.request('/v1/models')['data']
            require(len(models)==1 and (model is None or model==models[0]['id']), 'model changed')
            model = models[0]['id']
            for kind in ('cold','repeat'):
                result,counts = console.probe(state,current,counts,model,'sweep-'+owner+'-'+str(step))
                if kind=='cold':
                    require(result['cached']==0, 'unexpected reuse on cold probe')
                save_result(home,record,dict(event=kind,step=step,run=state.run,**result))
                margin(result,{},current['menu'])
                if step==1 and kind=='repeat':
                    control = result
        save_result(home,record,dict(event='complete',steps=len(rows)))
    except BaseException as exc:
        save_result(home,record,dict(event='stop',reason=str(exc) if isinstance(exc,Stop) else type(exc).__name__))
        raise
    finally:
        try:
            restore(console,home,record)
        except BaseException:
            print('RESTORE NOT VERIFIED. Keep session.json. Wait for idle lease rollback or reopen PS5LM, then --restore.',flush=True)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--run',action='store_true')
    action.add_argument('--restore',action='store_true')
    action.add_argument('--check-key',action='store_true')
    parser.add_argument('--plan',type=Path,default=HERE/'plan.json')
    parser.add_argument('--host')
    args = parser.parse_args()
    rows = [] if args.restore else plan(args.plan)
    if not (args.run or args.restore or args.check_key):
        print('Dry run, no console access. Validated',len(rows),'profiles.')
        return
    require(key()==(HERE/'sweep.pub').read_text('ascii').strip(), 'wrong controller key')
    if args.check_key:
        print('Signing check:',key('S15|test-only'))
        return
    home = Path(os.environ['LOCALAPPDATA'])/'PS5LM-Sweep'
    host = private_host(args.host)
    console = Console(host)
    # The OS releases this lock even when the controller is killed.
    import msvcrt
    with (home/'controller.lock').open('a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        if args.restore:
            record = json.loads((home/'session.json').read_text('utf8'), object_pairs_hook=unique)
            require(record['host']==host and re.fullmatch('[a-f0-9]{32}',record['owner']), 'session mismatch')
            restore(console,home,record)
        else:
            run(console,home,rows)


if __name__ == '__main__':
    try:
        main()
    except (Exception,KeyboardInterrupt) as exc:
        raise SystemExit('Stopped: '+(str(exc) if isinstance(exc,Stop) else type(exc).__name__)) from None
