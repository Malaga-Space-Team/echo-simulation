"""ECHO offline reference. Standard library only. Angles in degrees, lengths in m."""
import csv, time
from pathlib import Path
from math import sin, cos, radians, sqrt, log10, dist, isfinite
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

def fit(rows, weighted):
    """Fit the position and reference level using a profiled grid search."""
    from . import ls_solver, wls_solver
    method = wls_solver if weighted else ls_solver
    return fit_weights(rows, method.weights([r[6] for r in rows]))


def fit_weights(rows, w):
    if len(rows)<8:
        return 'warmup',None,None
    if max(r[2] for r in rows)-min(r[2] for r in rows)<1e-6 or max(r[3] for r in rows)-min(r[3] for r in rows)<1e-6:
        return 'axis_track',None,None
    poses = tuple(xyz(*r[2:5]) for r in rows)
    if len(w) != len(rows) or not all(isfinite(x) and x > 0 for x in w):
        raise ValueError("Expected one positive finite weight per observation")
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
