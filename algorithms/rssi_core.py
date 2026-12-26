"""ECHO offline reference. Standard library only. Angles in degrees, lengths in m."""
import argparse, csv, json, random, statistics, time, sys, platform
from pathlib import Path
from math import sin, cos, radians, sqrt, log10, dist, isfinite, pi, ceil
from functools import lru_cache

BASE = Path(__file__).resolve().parents[1]
LAT, LON = 68., 21.  # synthetic origin
A, E2 = 6378137., 0.0066943799901413165
FIELDS = 'station time_s lat_deg lon_deg h_m rssi_db sigma_db'.split()

def xyz(lat, lon, h):
    p, l = radians(lat), radians(lon)
    n = A/sqrt(1-E2*sin(p)**2)
    return ((n+h)*cos(p)*cos(l),(n+h)*cos(p)*sin(l),(n*(1-E2)+h)*sin(p))

def geo(x,y):
    # Local search coordinates parameterise a latitude/longitude grid.
    return LAT+y/111500, LON+x/(111500*cos(radians(LAT)))

def ground(q):
    return xyz(*geo(*q),0)

def flight(t, straight=False, height=27000, dwell=5400, drift=240000):
    up = height/5
    u = t/(up+dwell+1800)
    if t<up:
        h,phase = 5*t,'ascent'
    elif t<up+dwell:
        h,phase = height+180*sin(6*pi*(t-up)/dwell),'float'
    else:
        v = max(0,1-(t-up-dwell)/1800)
        h,phase = 13500*v+(height-13500)*v*v,'descent'
    return (*geo(drift*u,0 if straight else 32000*sin(2*pi*u)),h,phase)

def simulate(case,seed):
    rng = random.Random(seed)
    truth = (73500, -18500)
    rows = []
    for i,t in enumerate(range(0,12601,120)):
        lat,lon,h,phase = flight(t,case=='straight')
        r = dist(xyz(lat,lon,h),ground(truth))
        # Smooth Earth obstruction approximation. No refraction.
        if r>sqrt(2*6371000*h+h*h):
            continue
        sigma = 4 if i%3==0 else 1
        yaw = (t*1.17)%360
        roll = 10*sin(t/47)
        gain = 0
        n = 2.
        if case=='mismatch':
            if rng.random()<.2:
                continue
            gain = 2*cos(radians(yaw))*cos(radians(roll))
            n = 2.25
        db = -60-10*n*log10(r/1000)+gain+rng.gauss(0,sigma)
        reported = (5-sigma if case=='inverted' else sigma)
        rows.append(('S1',t,lat,lon,h,round(db),reported))
    return rows,truth

def load_rows(path):
    groups = {}
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError('Expected '+','.join(FIELDS))
        for d in reader:
            s = d['station']
            t,a,b,h,r,w = map(float,[d[k] for k in FIELDS[1:]])
            g = groups.setdefault(s,[])
            if not s or not all(map(isfinite,(t,a,b,h,r,w))) or not (-90<=a<=90 and -180<=b<=180 and w>0 and t>=0) or (g and t<=g[-1][1]):
                raise ValueError('Invalid record at line '+str(reader.line_num))
            g.append((s,t,a,b,h,r,w))
    if not groups:
        raise ValueError('Empty file')
    return groups

@lru_cache(maxsize=3)
def coarse(poses):
    return [(q,losses(q,poses)) for x in range(-60000,300001,20000)
            for y in range(-120000,120001,20000) for q in [(x,y)]]

def losses(q,poses):
    p = ground(q)
    return [20*log10(max(dist(p,r),1)/1000) for r in poses]

def fit(rows,weighted):
    if len(rows)<8:
        return 'warmup',None,None
    if max(r[2] for r in rows)-min(r[2] for r in rows)<1e-6 or max(r[3] for r in rows)-min(r[3] for r in rows)<1e-6:
        return 'axis_track',None,None
    poses = tuple(xyz(*r[2:5]) for r in rows)
    w = [1/max(.5,r[6])**2 if weighted else 1 for r in rows]
    sw = sum(w)
    rss = [r[5] for r in rows]
    def score(q,L):
        z = [a+b for a,b in zip(rss,L)]
        level = sum(a*b for a,b in zip(w,z))/sw
        return sum(a*(b-level)**2 for a,b in zip(w,z))/sw,q,level
    grid = sorted(score(q,L) for q,L in coarse(poses))
    starts,solutions = [],[]
    for _,q,_ in grid:
        if any(dist(q,p)<50000 for p in starts):
            continue
        starts.append(q)
        for step in (10000,5000,2500,1250,625,312.5,156.25,78.125,39.0625,19.53125):
            x,y=q
            result = min(score(p,losses(p,poses)) for i in (-step,0,step)
                         for j in (-step,0,step) for p in [(x+i,y+j)])
            q=result[1]
        solutions.append(result)
        if len(starts)==3:
            break
    cost,q,p0=min(solutions)
    if not (-60000<q[0]<300000 and abs(q[1])<120000):
        return 'edge',None,None
    if any(dist(p,q)>30000 and c-cost<.05 for c,p,_ in solutions):
        return 'ambiguous',None,None
    return 'candidate',q,p0

def replay(groups,window=0):
    for station,g in groups.items():
        for end in (range(1,len(g)+1) if window else [len(g)]):
            part=g[max(0,end-window) if window else 0:end]
            for name in ('LS','WLS'):
                start=time.perf_counter_ns()
                cpu=time.process_time_ns()
                status,q,p0=fit(part,name=='WLS')
                cpu=(time.process_time_ns()-cpu)/1e6
                ms=(time.perf_counter_ns()-start)/1e6
                yield [station,part[-1][1],len(part),name,status,*(geo(*q) if q else ('','')),p0,ms,cpu]

HEADER='station end_s samples method status lat_deg lon_deg level_db wall_ms cpu_ms'.split()

def experiment(out):
    out.mkdir(parents=True,exist_ok=False)
    summary={}
    with (out/'results.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['case','seed',*HEADER,'error_m'])
        for case in ('calibrated','inverted','mismatch','straight'):
            stats={'LS':[],'WLS':[]}
            counts={}
            pairs=[]
            for seed in range(40):
                rows,q=simulate(case,seed)
                path=out/f'{case}-{seed:02}.csv'
                with path.open('w',newline='') as h:
                    c=csv.writer(h)
                    c.writerow(FIELDS)
                    c.writerows(rows)
                pair=[]
                for result in replay(load_rows(path)):
                    method,status=result[3:5]
                    err=None
                    if status=='candidate':
                        err=dist(xyz(*result[5:7],0),ground(q))
                        stats[method].append(err)
                    counts[method+'_'+status]=counts.get(method+'_'+status,0)+1
                    writer.writerow([case,seed,*result,err])
                    pair.append(err)
                if None not in pair:
                    pairs.append(pair)
            metrics={k:[round(statistics.median(v)),round(sorted(v)[ceil(.95*len(v))-1])] for k,v in stats.items() if v}
            summary[case]=dict(samples_last_seed=len(rows),median_p95_m=metrics,status=counts,paired=len(pairs),wins=sum(b<a for a,b in pairs))
            print(case,summary[case])
    (out/'summary.json').write_text(json.dumps(dict(python=sys.version,host=platform.platform(),cases=summary),indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path,help='New run folder or existing observation CSV')
    parser.add_argument('--window',type=int,default=0,help='Positive sample count for per-frame replay')
    args=parser.parse_args()
    if args.window<0:
        parser.error('Invalid window')
    if args.path.is_file():
        c=csv.writer(sys.stdout,lineterminator='\n')
        c.writerow(HEADER)
        c.writerows(replay(load_rows(args.path),args.window))
    else:
        experiment(args.path)
