"""Mission profiles and independent subsystem models. SI except where labelled."""
import math
from pathlib import Path
import tempfile
from algorithms import rssi_core as echo

# Approximate readings from BX User Manual v8.3 figures 3-8 and 3-9.
# Time seconds, height km, ground range km. Endpoints extended to touchdown.
PROFILES={
 'BX24 · Reference':[(0,0,0),(2000,8,10),(4400,17,28),(6600,26.5,50),
     (9600,26.55,123),(13000,26.25,190),(13900,25.6,205),
     (14300,15,209),(14900,7,213),(15700,0,218)],
 'BX26 · Long range':[(0,0,0),(2000,11.5,48),(4600,27.2,95),
     (8000,27.4,195),(10500,27,285),(10800,17,293),(11300,9,306),(12400,0,325)],
 'BX23 · Long float':[(0,0,0),(3000,15,30),(6600,32,41),
     (10400,32.1,70),(16500,31.9,120),(16800,18,121),(17600,8,128),(18500,0,135)]}

def profiles():
    out={}
    for i,(name,points) in enumerate(PROFILES.items()):
        route=[]
        for t,h,r in points:
            heading=math.radians((-16,-21,6)[i]+10*math.sin(4*t/points[-1][0]))
            route.append([t,round(r*math.cos(heading),4),round(r*math.sin(heading),4),h,0,0,0])
        out[name]=dict(route=route,descent=points[-4][0],
                       parameters=dict(east=3.,north=-2.,gain=1.5,n=2.1,drop=.04,
                                       yaw=.34,roll=5.,pitch=3.,floor=-116.,interval=120.))
    return out

SETTINGS=[
 ('watts','Power budget · W',19.2,0,200),
 ('kbps','Link limit · kbit/s',25.,0,2000),
 ('linkStart','Link outage · s',6000.,0,100000),
 ('linkTime','Offline duration · s',600.,0,100000),
 ('other','Other stations',19,0,100),
 ('base','Services · kbit/s',4.9,0,1000),
 ('ssd','SSD capacity · GB',64.,0.01,4096)]
# Each module returns labelled series sampled at the scheduled epochs.
def energy(frames,p):
    return {'Energy budget · Wh':[round((f[0]-frames[0][0])*p['watts']/3600,4) for f in frames]}

def datalink(frames,p):
    # Fluid service approximation. Arriving target records are discrete events.
    queue=volume=0.
    prev=frames[0][0]
    start=p['linkStart'];end=start+p['linkTime']
    rate=p['base']+p['other']*64.72/120
    result={k:[] for k in ('Recorded · MB','E-link queue · kB','E-link online','SSD use · %','Peak queue · kB')}
    peak=0
    for frame in frames:
        t=frame[0]
        for b in sorted({s for s in (start,end,t) if prev<s<=t}):
            service=0 if start<=prev<end else p['kbps']
            queue=max(0,queue+(b-prev)*(rate-service))
            peak=max(peak,queue)
            volume+=(b-prev)*rate
            prev=b
        if frame[7]=='received':
            queue+=64.72
            volume+=64.72
        peak=max(peak,queue)
        for series,v in zip(result.values(),(volume/8000,queue/8,int(not start<=t<end),
                                              volume/8000/(p['ssd']*1000)*100,peak/8)):
            series.append(round(v,5))
    return result

MODULES={'Power':energy,'Storage & E-link':datalink}
PLAN=[
 ('RF acquisition','RF1–2','Sample model','GSIF events and RSSI. Dual-channel IQ decoding and phase pending.'),
 ('Navigation','RF3, RF9','Input model','Timed pose or recorded navigation. Sensor drift and clock alignment pending.'),
 ('Positioning','RF4–5','Registered solvers','Kalman, AoA and hybrid methods pending. Phase input required for AoA.'),
 ('Health & command','RF7–10, RD18','Planned','Housekeeping, ground commands, watchdog and recovery.'),
 ('Ground segment','RF11–15','Partial','Replay and data budget. Live station logging and E-link transport pending.'),
 ('Operations','RO1–6','Planned','Self-test, radio silence and autonomous recovery.')]
def evaluate(frames,parameters):
    report={}
    for key,fn in MODULES.items():
        channels=fn(tuple(frames),dict(parameters))
        if any(len(v)!=len(frames) or not all(map(math.isfinite,v)) for v in channels.values()):
            raise ValueError('Invalid telemetry from '+key)
        report[key]=channels
    return report

def parse_csv(text):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'observations.csv'
        path.write_text(text,encoding='utf8')
        return echo.load_rows(path)

def recorded(cfg):
    rows=parse_csv(cfg['csv'])[cfg['station']]
    frames=[]
    for i,(_,t,lat,lon,h,*_) in enumerate(rows):
        frames.append((t,(lon-echo.LON)*111.5*math.cos(math.radians(echo.LAT)),
                       (lat-echo.LAT)*111.5,h/1000,0,0,0,'received',i+1))
    return frames,rows,None
