"""Reproduce the controlled flight-001 campaign from ECHO-SW-TN-001."""
import argparse, csv, json, random, statistics, sys, platform
from math import sin, cos, radians, sqrt, log10, dist, pi, ceil
from pathlib import Path

from algorithms.rssi_core import FIELDS, HEADER, geo, xyz, ground, load_rows, replay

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
