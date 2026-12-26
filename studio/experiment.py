"""Scenario schema, deterministic generators and experiment runner, independent of Tk."""
import csv, io, json, math, random, statistics, time, html
from bisect import bisect_right
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from algorithms import rssi_core as echo
from . import mission
from math import sin, cos, radians, dist, log10, sqrt, pi

# Key, label, default and inclusive limits. Units are part of the schema.
FIELDS = {
'Flight': [
('height','Float altitude · km',27.,1,50),('up','Ascent · m/s',5.,1,20),
('dwell','Float · min',90.,1,300),('down','Descent · min',30.,1,120),
('wave','Float variation · m',180.,0,900),('drift','East travel · km',240.,-400,400),
('cross','Cross-track · km',32.,-150,150),('cycles','Turns · cycles',1.,0,6),
('yaw','Yaw rate · °/s',1.17,-40,40),('roll','Roll amplitude · °',10.,0,90),
('pitch','Pitch amplitude · °',4.,0,90)],
'Radio': [
('east','Station X · km',73.5,-59,299),('north','Station Y · km',-18.5,-119,119),
('level','Reference at 1 km · dB',-60.,-180,20),('n','Loss exponent',2.,1,6),
('gain','Gain ripple · dB',0.,0,30),('interval','Frame period · s',120.,1,900),
('drop','Loss probability',0.,0,1),('step','Quantisation · dB',1.,0,10),
('floor','Detection floor · dB',-180.,-300,0),('horizon','Horizon mask · 0/1',1,0,1)],
'Trials': [
('seed','First seed',0,0,999999),('runs','Campaign runs',10,1,500),
('window','Window · 0 = full',0,0,9999),('low','Class A σ · dB',1.,.01,30),
('high','Class B σ · dB',4.,.01,30),('every','Class B every N',3,1,100),
('invert','Swap labels · 0/1',0,0,1),('bias','RSSI bias · dB',0.,-50,50),
('gap','Outage start · s',0.,0,100000),('duration','Outage length · s',0.,0,100000)]}
FIELDS['Bus']=mission.SETTINGS
DEFAULT = {k:v for group in FIELDS.values() for k,_,v,*_ in group}
PRESETS={'Nominal':{},'Bad calibration':{'invert':1},'Model mismatch':{'drop':.2,'gain':2.,'n':2.25},
         'Straight track':{'cross':0.},'Link interruption':{'gap':4500.,'duration':3600.},
         'Rapid spin':{'yaw':7.8,'roll':38.,'gain':6.}}
def validate(values):
    values={**{k:v for k,_,v,*_ in mission.SETTINGS},**values}
    if set(values)!=set(DEFAULT):
        raise ValueError('Scenario fields differ from schema 1')
    result={}
    for group in FIELDS.values():
        for k,label,v,a,b in group:
            try: value=type(v)(str(values[k]))
            except ValueError: raise ValueError(f'{label} requires a {type(v).__name__}')
            if not a<=value<=b: raise ValueError(f'{label} must be within {a} to {b}')
            result[k]=value
    if 0<result['window']<8: raise ValueError('Choose 0 or at least 8 samples')
    return result

def position(p,t,total):
    u=t/total
    height=p['height']*1000
    up=height/p['up']
    dwell=p['dwell']*60
    if t<up: h=t*p['up']
    elif t<up+dwell: h=height+p['wave']*sin(6*pi*(t-up)/dwell)
    else:
        v=max(0,(total-t)/(60*p['down']))
        h=height*(v+v*v)/2
    return (p['drift']*u,p['cross']*sin(2*pi*u*p['cycles']),h/1000,
            t*p['yaw']%360,p['roll']*sin(t/47),p['pitch']*sin(t/31))

def signal(p,pose,d):
    return p['level']+p['bias']-10*p['n']*log10(max(d,1)/1000)+p['gain']*cos(radians(pose[3]))*cos(radians(pose[4]))

def ls(rows): return echo.fit(rows,False)
def wls(rows): return echo.fit(rows,True)
METHODS={'LS':ls,'WLS':wls}
TRACKS={'Analytic':position}
RADIOS={'Log distance':signal}
from . import extensions, plugins
extensions.register(METHODS,TRACKS,RADIOS)
plugins.register(METHODS)

ROUTE_HEADER='time_s,x_km,y_km,h_km,yaw_deg,roll_deg,pitch_deg'
DEFAULT_ROUTE=[[0,0,0,0,0,0,0],[5400,90,25,27,135,4,0],[10800,200,-10,27,210,-3,3],[12600,240,0,0,10,0,0]]

def validate_route(points):
    if len(points)<2: raise ValueError('Define at least two waypoints')
    prev=-1
    for i,row in enumerate(points):
        if len(row)!=7 or not all(math.isfinite(x) for x in row):
            raise ValueError('Expected seven finite numbers per waypoint')
        t,x,y,h,*angles=row
        if (i==0 and t!=0) or not prev<t<=100000 or not 0<=h<=60 or max(abs(x),abs(y))>800:
            raise ValueError('Use increasing seconds from zero, 0–60 km altitude and ±800 km X/Y')
        prev=t
    return points

def waypoint(p,t,total):
    points=p['route']
    idx=min(len(points)-1,bisect_right(points,t,key=lambda row:row[0]))
    a,b=points[idx-1],points[idx]
    f=(t-a[0])/(b[0]-a[0])
    q=[x+(y-x)*f for x,y in zip(a[1:],b[1:])]
    q[3]=(a[4]+((b[4]-a[4]+180)%360-180)*f)%360
    return q

def historical(p,t,total):
    x,y,h,*_=waypoint(p,t,total)
    return (x,y,h,t*p['yaw']%360,p['roll']*sin(t/47),p['pitch']*sin(t/31))

TRACKS['Waypoints']=waypoint
TRACKS['BX profile']=historical
if hasattr(extensions,'register_subsystems'):
    extensions.register_subsystems(mission.MODULES)

def scenario(p,track,radio):
    rng=random.Random(p['seed'])
    total=p['height']*1000/p['up']+60*(p['dwell']+p['down'])
    if track in ('Waypoints','BX profile'):
        total=validate_route(p['route'])[-1][0]
    truth=(p['east']*1000,p['north']*1000)
    frames=[]; rows=[]
    for i in range(int(total/p['interval'])+1):
        t=i*p['interval']
        pose=TRACKS[track](p,t,total)
        if len(pose)!=6 or not all(map(math.isfinite,pose)) or pose[2]<0:
            raise ValueError('Invalid trajectory model output')
        a,b=echo.geo(pose[0]*1000,pose[1]*1000)
        h=pose[2]*1000
        d=dist(echo.xyz(a,b,h),echo.ground(truth))
        reason='received'
        if p['horizon'] and d>sqrt(2*6371000*h+h*h): reason='horizon'
        elif p['gap']<=t<p['gap']+p['duration']: reason='outage'
        elif p['drop'] and rng.random()<p['drop']: reason='lost'
        if reason=='received':
            sa,sb=p['low'],p['high']
            if i%p['every']==0: sa,sb=sb,sa
            db=RADIOS[radio](p,pose,d)+rng.gauss(0,sa)
            if not math.isfinite(db): raise ValueError('Invalid radio output')
            if p['step']: db=round(db/p['step'])*p['step']
            if db<p['floor']: reason='below floor'
            else: rows.append(('S1',t,a,b,h,db,sb if p['invert'] else sa))
        frames.append((t,*pose,reason,len(rows)))
    return frames,rows,truth

def estimate(method,rows,truth):
    start=time.perf_counter()
    if rows:
        status,q,a=METHODS[method](tuple(rows))
    else: status,q,a='no_data',None,None
    ms=(time.perf_counter()-start)*1000
    if status=='candidate':
        if len(q)!=2 or not all(map(math.isfinite,q)): raise ValueError('Invalid estimate')
        return (method,status,q[0]/1000,q[1]/1000,a,dist(echo.ground(q),echo.ground(truth)) if truth is not None else None,ms)
    return (method,status,None,None,None,None,ms)

def work(config,batch,events,cancel):
    try:
        p=validate(config['parameters'])
        if config['track'] in ('Waypoints','BX profile'):
            p['route']=config['route']
        count=p['runs'] if batch else 1
        records=[]
        methods=config['methods']
        if config.get('csv'): count=1;batch=False
        for trial in range(count):
            if cancel.is_set(): return
            seed=p['seed']+trial
            frames,rows,truth=mission.recorded(config) if config.get('csv') else scenario(dict(p,seed=seed),config['track'],config['radio'])
            bytime={}
            for n in ([len(rows)] if batch else range(1,len(rows)+1)):
                if cancel.is_set(): return
                sample=rows[max(0,n-p['window']) if p['window'] else 0:n]
                results=[estimate(m,sample,truth) for m in methods]
                bytime[n]=results
                records.extend((seed,rows[n-1][1] if n else None,n,*r) for r in results)
                if not batch and n%5==0: events.put(('progress',f'Frame {n} / {len(rows)}'))
            if batch: events.put(('progress',f'Trial {trial+1} / {count}'))
        events.put(('done',dict(systems=mission.evaluate(frames,p),config=config,batch=batch,records=records,frames=frames,
                                rows=rows,bytime=bytime,seed=seed)))
    except Exception as exc:
        events.put(('error',str(exc)))

def summary(data):
    for method in data['config']['methods']:
        r=[x for x in data['records'] if x[3]==method]
        e=sorted(x[-2] for x in r if x[-2] is not None)
        yield [method,sum(x[4]=='candidate' for x in r),len(r),round(statistics.median(e),1) if e else '—',
               round(e[math.ceil(.95*len(e))-1],1) if e else '—',
               round(statistics.median(x[-1] for x in r),3) if r else '—']

def save(path,data):
    kind='Recorded input. No reference coordinates.' if data['config'].get('csv') else 'Synthetic observations only.'
    config=json.dumps(data['config'],indent=2)
    header=['Solver','Candidates','Attempts','Median m','P95 m','Median host ms']
    table=''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>'
                  for row in [header,*summary(data)])
    mode='Last received epoch per seed' if data['batch'] else 'All received epochs of one track'
    report=f"""<!doctype html><meta charset="utf-8"><title>ECHO run</title>
    <style>body{{font:16px system-ui;color:#123048;max-width:850px;margin:6% auto}}
    td{{padding:12px;border-bottom:1px solid #ccc}}tr:first-child{{background:#c9f3eb}}</style>
    <h1>ECHO / Experiment record</h1><p>{mode}. {kind}</p>
    <table>{table}</table><p>Ground chord error conditional on candidates. Nearest-rank P95.
    Wall time includes cache effects. No flight qualification. Track and observations files describe
    seed {data['seed']} only. Regenerate other seeds using the scenario and supplied source.</p>
    <h2>Configuration</h2><pre>{html.escape(json.dumps({k:v for k,v in data['config'].items() if k!='csv'},indent=2))}</pre>"""
    with ZipFile(path,'x',ZIP_DEFLATED) as z:
        z.writestr('scenario.json',config)
        z.writestr('report.html',report)
        for name,fields,rows in [
            ('estimates','seed time_s received method status x_km y_km level_db error_m wall_ms'.split(),data['records']),
            ('observations',echo.FIELDS,data['rows']),
            ('track','time_s x_km y_km h_km yaw_deg roll_deg pitch_deg status received'.split(),data['frames'])]:
            s=io.StringIO(newline='')
            c=csv.writer(s); c.writerow(fields); c.writerows(rows)
            z.writestr(name+'.csv',s.getvalue())
        z.writestr('subsystems.json',json.dumps(data['systems'],indent=2))
        for folder in ('studio', 'algorithms'):
            for path in sorted((echo.BASE / folder).glob('*.py')):
                z.write(path, path.relative_to(echo.BASE))
        for path in sorted((echo.BASE / 'studio' / 'web').glob('*')):
            if path.suffix in ('.html', '.css', '.js'):
                z.write(path, path.relative_to(echo.BASE))
        for file in ('studio/assets/land.geojson','docs/mission.md','Start-Studio.cmd','requirements.txt'):
            z.write(echo.BASE / file, file)
