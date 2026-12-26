"""Local-only ECHO Studio display. Run from Start-Studio.cmd."""
import json, mimetypes, os, queue, secrets, subprocess, sys, tempfile, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import experiment as ex

BASE=ex.echo.BASE
WEB=BASE/'studio'/'web'
SESSION='/'+secrets.token_urlsafe(24)+'/'
last=time.monotonic()
job=None
data=None
status='Idle'
lock=threading.Lock()

def worker(cfg,batch,stop):
    global data,status
    class Events:
        def put(self,item):
            global data,status
            kind,v=item
            with lock:
                if job is not stop or stop.is_set(): return
                if kind=='done':
                    v['stats']=list(ex.summary(v))
                    data=v
                    status='Ready'
                elif kind=='error':status='Error: '+v
                else:status=v
    ex.work(cfg,batch,Events(),stop)

class Display(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,b,typ='application/json',code=200):
        if not isinstance(b,bytes): b=json.dumps(b,allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        global last,job,status
        if not self.path.startswith(SESSION) or self.headers.get('Host')!=self.server.addr:
            return self.send_error(404)
        key=self.path[len(SESSION):]
        last=time.monotonic()
        try:
            if key in ('','style.css','app.js','hardware.js','visual.js','payload.js','land.geojson','pc104.json'):
                path=BASE/'studio'/'assets'/key if key in ('land.geojson','pc104.json') else WEB/(key or 'index.html')
                return self.send(path.read_bytes(),{'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript'}.get(path.suffix,'application/json'))
            if key=='schema':
                return self.send(dict(profiles=ex.mission.profiles(),plan=ex.mission.PLAN,fields=ex.FIELDS,presets=ex.PRESETS,methods=list(ex.METHODS),
                    tracks=list(ex.TRACKS),radios=list(ex.RADIOS),route=ex.DEFAULT_ROUTE))
            if key=='status': return self.send(status)
            if key=='data': return self.send(data)
            if key=='export' and data:
                snapshot=data
                with tempfile.TemporaryDirectory() as td:
                    path=Path(td)/'run.zip'
                    ex.save(path,snapshot)
                    return self.send(path.read_bytes(),'application/zip')
            if self.command!='POST' or self.headers.get('Origin')!='http://'+self.server.addr:
                return self.send_error(403)
            if key=='csv':
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<16000000:raise ValueError('CSV too large')
                return self.send(list(ex.mission.parse_csv(json.loads(self.rfile.read(size))['text'])))
            if key=='stop':
                with lock:
                    if job:job.set()
                    status='Stopped'
                return self.send(True)
            if key=='run':
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<18000000:raise ValueError('Check scenario size')
                req=json.loads(self.rfile.read(size))
                cfg=req['config']
                cfg['parameters']=ex.validate(cfg['parameters'])
                if cfg['track'] in ('Waypoints','BX profile'):ex.validate_route(cfg['route'])
                with lock:
                    if job:job.set()
                    job=threading.Event()
                    status='Computing'
                    threading.Thread(target=worker,args=(cfg,req['batch'],job),daemon=True).start()
                return self.send(True)
            self.send_error(404)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.send(str(e),code=400)
    do_POST=do_GET

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Display) as http:
        http.addr='127.0.0.1:'+str(http.server_port)
        url='http://'+http.addr+SESSION
        edge=Path(os.environ.get('ProgramFiles(x86)',''))/'Microsoft/Edge/Application/msedge.exe'
        if '--test' in sys.argv: print(url,flush=True)
        elif edge.exists():subprocess.Popen([str(edge),'--app='+url,'--window-size=1480,930'])
        else:webbrowser.open(url)
        http.timeout=2
        while time.monotonic()-last<180:http.handle_request()
