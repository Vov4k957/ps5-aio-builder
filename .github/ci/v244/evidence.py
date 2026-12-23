# Inserted into the S24 transport. No new commands or automatic retries of a prompt.
_TAG = re.compile(r'PS5V24\.(?:3|4(?:-A)?) run=([0-9]{1,20}) at_ms=([0-9]{1,20}) ([^\r\n]+)')
_READY = re.compile(r'notify2 kind=ready rc=0(?: |$)')
_POOL = re.compile(r'pool23 task=-?\d+ phase=\d+ complete=1 valid=1 rc=0 pool_B=(\d+) free_B=(\d+) largest_B=(\d+)(?: |$)')

def _records(log, run):
    require(re.fullmatch(r'[0-9]{1,20}',run), 'invalid run')
    # A reboot can leave several runs in the same file. Use only the last segment.
    segment=[]
    for r,t,msg in _TAG.findall(log):
        if r!=run:
            segment.clear()
        else:
            segment.append((int(t),msg))
    return segment

def _has_launch(lines, step):
    return any(_READY.match(m) for _,m in lines) and (not step or
        any(m==f'sweep15 ready step={step} temporary=1' for _,m in lines))

def read_run(f,run,step):
    # Fast path for a short log, bounded fallback even for pathological FTP SIZE.
    # Do not merge an older boot with an empty or foreign tail.
    name='app.log'
    f.voidcmd('TYPE I')
    for mib in (2,8,32,64):
        size=f.size(name)
        require(size is not None and size>=0,'invalid log size')
        data=get(f,name,mib*MIB,True)
        require(len(data)>=min(size,mib*MIB),'log rotated during inspection')
        if size>mib*MIB:
            data=data.partition(b'\n')[2]
        body=data.rpartition(b'\n')[0].decode('utf8','replace')
        lines=_records(body,run)
        if _has_launch(lines,step):
            return body
        if size<=mib*MIB:
            break
    if lines and size<=mib*MIB and all(r==run for r,_,_ in _TAG.findall(body)):
        try:
            try:
                prev=get(f,'app.log.previous',64*MIB).decode('utf8','replace')
            except ftplib.error_perm as err:
                if not str(err).startswith('550'):raise
                prev=get(f,'logs/app.log.previous',64*MIB).decode('utf8','replace')
        except ftplib.error_perm as e:
            if not str(e).startswith('550'):raise
        else:
            old=_records(prev,run)
            if old and old[-1][0]<=lines[0][0] and _has_launch(old+lines,step):
                require(f.size(name)==size,'log changed during rotation check')
                return prev+'\n'+body
    raise Stop('Ready not verified in app.log')

def evidence(log,run,step,*,restoring=False):
    lines=_records(log,run)
    require(_has_launch(lines,step),'Ready not verified in app.log')
    i,ms=max((i,t) for i,(t,s) in enumerate(lines) if _READY.match(s))
    pool=[]
    for t,s in lines[i+1:]:
        if t<ms:continue
        sample=_POOL.match(s)
        if sample:
            total,free,largest=map(int,sample.groups())
            require(largest<=free<=total,'invalid pool sample')
            pool.append((free,largest))
    require(restoring or not step or ms<=1000*READY_LIMIT_S,
            f'model launch {ms} ms exceeded {READY_LIMIT_S} s')
    require(pool or restoring,'no complete memory sample')
    return dict(ready_ms=ms,free_mib=min((p[0]//MIB for p in pool),default=None),
                largest_mib=min((p[1]//MIB for p in pool),default=None)),[m for _,m in lines]

def _counts244(line,keys):
    data=unique([item.split('=',1) for item in line.split()[1:] if '=' in item])
    require(all(re.fullmatch(r'[0-9]{1,20}',data.get(k,'')) for k in keys),'incomplete counters')
    return tuple(int(data[k]) for k in keys)

def validate_task24(rows):
    widths=set()
    bins=set()
    totals=[0,0,0]
    draft=[0,0,0]
    features=0
    for s in rows:
        kind=s.split(' ',1)[0]
        require(not re.search(r'\b(?:depth_ok|seed_ok|min_ok)=0\b|\bforced=1\b',s),'runtime disagrees with menu')
        if kind!='commit24':
            require(all(re.fullmatch('0+',x) for x in re.findall(r'\bdropped=(\S*)',s)),'incomplete trace')
        if kind=='features24':
            features+=1
            require(_counts244(s,('error','invalid'))==(0,0) and features==1,'invalid feature trace')
        if kind=='commit24':
            d,r,c,x,h,bad=_counts244(s,('depth','rounds','committed','dropped','full','invalid'))
            require(1<=d<=8 and d not in widths and not bad and h<=r and
                    c+x==(d+1)*r and r-h<=x<=(r-h)*d,'invalid verification bucket')
            widths.add(d)
            for j,v in enumerate((r,r*d,c-r)):totals[j]+=v
        if kind=='draft22':
            b,r,p,a=_counts244(s,('repeated_prefix','rounds','proposed','accepted'))
            require(b in (0,1) and b not in bins and a<=p and r<=p<=8*r,'invalid draft bucket')
            bins.add(b)
            for j,v in enumerate((r,p,a)):draft[j]+=v
    require(bins=={0,1} and features==1 and draft==totals,'incomplete or inconsistent DFlash accounting')
    return totals

