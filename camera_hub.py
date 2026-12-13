"""CATROOM Camera Engine: bounded, video-only FFmpeg receivers, HTTP JPEG output.
One receiver per physical feed; no Spout, GPU interop, or OBS control.
"""
import argparse,json,subprocess,threading,time,re,html,math
from pathlib import Path
from collections import deque
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
CREATE_FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)

class LimitedServer(ThreadingHTTPServer):
    daemon_threads=True
    slots=threading.BoundedSemaphore(12)
    def process_request(self,request,addr):
        if not self.slots.acquire(False):
            self.shutdown_request(request);return
        try:super().process_request(request,addr)
        except BaseException:self.slots.release();raise
    def process_request_thread(self,request,addr):
        try:super().process_request_thread(request,addr)
        finally:self.slots.release()

ROOT=Path(__file__).resolve().parent
STOP=threading.Event()
LIMIT=8*1024*1024

class Receiver:
    def __init__(self,c,ff):
        self.c=c; self.ff=ff; self.cv=threading.Condition()
        self.frame=None; self.seq=0; self.last=0; self.restarts=0
        self.proc=None; self.state='STARTING'; self.fps=0
        self.idle_seconds=max(0,float(c.get('idle_seconds',0)))
        self.last_demand=time.monotonic();self.clients=0
        self.idle_stop=False
        self.published=None; self.out_seq=0; self.out_last=0; self.repeated=0; self.dropped=0
        self.clock=threading.Thread(target=self.pace,daemon=True)
        self.pending=deque();self.capacity=8;self.prefill=4;self.buffer_drops=0
        self.thread=threading.Thread(target=self.run,daemon=True)
    def touch(self):
        with self.cv:
            self.last_demand=time.monotonic()
            self.cv.notify_all()
    def needed(self):
        return not self.idle_seconds or self.clients>0 or time.monotonic()-self.last_demand<self.idle_seconds
    def begin_client(self):
        with self.cv:
            self.clients+=1;self.last_demand=time.monotonic();self.cv.notify_all()
    def end_client(self):
        with self.cv:
            self.clients=max(0,self.clients-1);self.last_demand=time.monotonic();self.cv.notify_all()
    def health(self):
        with self.cv:
            return dict(id=self.c['id'],name=self.c.get('name',self.c['id']),
              state=self.state,frames=self.seq,restarts=self.restarts,fps=round(self.fps,1),
              age=round(time.monotonic()-self.last,2) if self.last else None,
              width=self.c['width'],height=self.c['height'],bytes=len(self.frame or b''),
              output_frames=self.out_seq,output_age=round(time.monotonic()-self.out_last,3) if self.out_last else None,
              repeated=self.repeated,dropped=self.dropped,target_fps=self.c['fps'],
              buffered=len(self.pending),buffer_drops=self.buffer_drops,
              clients=self.clients,idle_seconds=self.idle_seconds,decoder_pid=self.proc.pid if self.proc else None)
    def pace(self):
        interval=1/self.c['fps'];deadline=time.monotonic();previous=-1;primed=False
        while not STOP.is_set():
            now=time.monotonic()
            if STOP.wait(max(0,deadline-now)):break
            now=time.monotonic()
            with self.cv:
                if self.frame is None or now-self.last>2:
                    self.published=None;self.pending.clear();previous=-1;primed=False
                else:
                    if not primed and len(self.pending)>=self.prefill:primed=True
                    if primed:
                        if self.pending:
                            seq,frame,stamp=self.pending.popleft()
                            if previous>=0:self.dropped+=max(0,seq-previous-1)
                            self.published=frame;previous=seq
                        elif self.published is not None:self.repeated+=1
                        if self.published is not None:
                            self.out_seq+=1;self.out_last=now
                self.cv.notify_all()
            deadline+=interval
            if deadline<now:deadline=now+interval
    def kill(self,p):
        if p and p.poll() is None:
            try:p.kill()
            except OSError:pass
    def watch(self,p,start):
        while not STOP.wait(.5) and p.poll() is None:
            with self.cv:
                last=max(start,self.last)
                if not self.needed():self.idle_stop=True
                idle=self.idle_stop
            if idle or time.monotonic()-last>12:self.kill(p);break
        if STOP.is_set():self.kill(p)
    def run(self):
        delay=1
        while not STOP.is_set():
            with self.cv:
                while not STOP.is_set() and not self.needed():
                    self.state='IDLE';self.cv.wait(timeout=.5)
                if STOP.is_set():break
                self.idle_stop=False
            p=None;watch=None;start=time.monotonic()
            try:
                c=self.c;w,h,f=c['width'],c['height'],c['fps']
                cmd=[self.ff,'-hide_banner','-nostdin','-loglevel','error','-threads','2']
                if c.get('mode')=='synthetic':
                    cmd+=['-re','-f','lavfi','-i',f'testsrc2=size={w}x{h}:rate={f}']
                else:
                    cmd+=['-rtsp_transport','tcp','-allowed_media_types','video','-timeout','5000000','-i',c['url']]
                cmd+=['-map','0:v:0','-an','-sn','-dn','-filter_threads','1',
                      '-vf',f'fps={f},scale={w}:{h}:flags=bicubic','-c:v','mjpeg','-q:v','3',
                      '-threads','2','-f','image2pipe','pipe:1']
                with self.cv:self.state='CONNECTING';self.last=0;self.frame=None;self.fps=0;self.pending.clear();self.published=None
                p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                   stdin=subprocess.DEVNULL,creationflags=CREATE_FLAGS)
                self.proc=p
                watch=threading.Thread(target=self.watch,args=(p,start),daemon=True);watch.start()
                buf=bytearray();count=0;sample=time.monotonic()
                while not STOP.is_set():
                    block=p.stdout.read1(65536)
                    if not block:break
                    buf.extend(block)
                    while True:
                        i=buf.find(b'\xff\xd8')
                        if i<0:
                            if len(buf)>1:del buf[:-1]
                            break
                        if i:del buf[:i]
                        j=buf.find(b'\xff\xd9',2)
                        if j<0:
                            if len(buf)>LIMIT:raise ValueError('oversize frame')
                            break
                        if j+2>LIMIT:raise ValueError('oversize frame')
                        frame=bytes(buf[:j+2]);del buf[:j+2]
                        now=time.monotonic();count+=1
                        with self.cv:
                            self.frame=frame;self.seq+=1;self.last=now;self.state='LIVE'
                            if len(self.pending)>=self.capacity:
                                self.pending.popleft();self.buffer_drops+=1
                            self.pending.append((self.seq,frame,now))
                            if now-sample>=1:self.fps=count/(now-sample);count=0;sample=now
                            self.cv.notify_all()
                if time.monotonic()-start>15:delay=1
            except Exception as e:print(self.c['id'],type(e).__name__,flush=True)
            finally:
                self.kill(p)
                if p:
                    p.wait()
                    if p.stdout:p.stdout.close()
                if watch:watch.join(1)
                self.proc=None
                with self.cv:
                    self.state='IDLE' if self.idle_stop else 'RECONNECTING'
                    self.frame=None;self.pending.clear();self.published=None
                    if not self.idle_stop:self.restarts+=1
                    self.cv.notify_all()
            if self.idle_stop:delay=1;continue
            if STOP.wait(delay):break
            delay=min(30,delay*2)

def validate_config(cfg):
    """Reject invalid settings before starting any subprocess; never echo URLs."""
    if not isinstance(cfg,dict) or not isinstance(cfg.get('ffmpeg'),str) or not cfg['ffmpeg'].strip():
        raise ValueError('ffmpeg must be a nonempty executable path')
    cameras=cfg.get('cameras')
    if not isinstance(cameras,list) or not 1<=len(cameras)<=64:
        raise ValueError('cameras must contain 1 to 64 entries')
    ids=set();physical={}
    for c in cameras:
        if not isinstance(c,dict):raise ValueError('each camera must be an object')
        key=c.get('id')
        if not isinstance(key,str) or not re.fullmatch('[a-z0-9_-]{1,64}',key) or key in ids:
            raise ValueError('camera IDs must be unique lowercase identifiers')
        ids.add(key)
        for field,lo,hi in (('width',64,3840),('height',64,2160),('fps',1,30)):
            value=c.get(field)
            if type(value) is not int or not lo<=value<=hi:raise ValueError('invalid '+field)
        idle=c.get('idle_seconds',0)
        if type(idle) not in (int,float) or not math.isfinite(idle) or not 0<=idle<=86400:
            raise ValueError('invalid idle_seconds')
        mode=c.get('mode','rtsp')
        if mode not in ('rtsp','synthetic'):raise ValueError('invalid camera mode')
        if mode=='rtsp':
            url=c.get('url')
            if not isinstance(url,str):raise ValueError('RTSP URL required')
            try:
                parsed=urlsplit(url)
                if parsed.scheme not in ('rtsp','rtsps') or not parsed.hostname:raise ValueError
                parsed.port
            except ValueError:raise ValueError('invalid RTSP URL') from None
            physical_key=('rtsp',url)
        else:physical_key=('synthetic',key)
        settings=(c['width'],c['height'],c['fps'],idle)
        if physical_key in physical and physical[physical_key]!=settings:
            raise ValueError('shared camera aliases must use identical receiver settings')
        physical[physical_key]=settings
    if len(physical)>8:raise ValueError('at most eight physical receivers are supported')
    return cfg

def server(receivers,aliases,port):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(3)
        def log_message(self,*args):pass
        def send(self,data,kind,status=200):
            self.send_response(status);self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store')
            self.end_headers();self.wfile.write(data)
        def do_GET(self):
            path=urlsplit(self.path).path
            try:
                if path=='/health':
                    return self.send(json.dumps({'receivers':[r.health() for r in receivers.values()],
                                                 'aliases':aliases}).encode(),'application/json')
                if path=='/':
                    cards=''.join('<section><h2>'+html.escape(k)+'</h2><img src="/live/'+html.escape(k)+'"></section>' for k in aliases)
                    return self.send(('<html><meta charset=utf-8><title>CATROOM Camera Engine</title><style>body{background:#071115;color:#9dd9dd;font:16px system-ui}main{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}img{width:100%}</style><h1>CATROOM // CAMERA ENGINE</h1><main>'+cards+'</main></html>').encode(),'text/html')
                match=re.fullmatch(r'/(live|frame|view)/([a-z0-9_-]+)',path)
                if not match:return self.send(b'not found','text/plain',404)
                kind,key=match.groups();r=receivers.get(aliases.get(key,key))
                if not r:return self.send(b'unknown camera','text/plain',404)
                if kind=='view':
                    return self.send(('<html><style>html,body{margin:0;background:transparent;overflow:hidden}img{width:100vw;height:100vh;object-fit:fill}</style><img src="/live/'+key+'"></html>').encode(),'text/html')
                if kind=='frame':
                    r.touch()
                    with r.cv:
                        def fresh():
                            return r.frame is not None and r.published is not None and time.monotonic()-r.last<=2
                        if r.idle_seconds:r.cv.wait_for(fresh,timeout=5.0)
                        f=r.frame if fresh() else None
                    return self.send(f or b'unavailable','image/jpeg' if f else 'text/plain',200 if f else 503)
                r.begin_client()
                try:
                    self.send_response(200);self.send_header('Content-Type','multipart/x-mixed-replace; boundary=frame')
                    self.send_header('Cache-Control','no-store');self.end_headers()
                    seq=-1;last_sent=time.monotonic()
                    while not STOP.is_set():
                        with r.cv:
                            r.cv.wait_for(lambda:r.out_seq!=seq and r.published is not None,timeout=1)
                            f=r.published;new=r.out_seq
                        if f is None or new==seq:
                            if time.monotonic()-last_sent>(8 if seq<0 else 5):break
                            continue
                        self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '+str(len(f)).encode()+b'\r\n\r\n'+f+b'\r\n')
                        seq=new;last_sent=time.monotonic()
                finally:r.end_client()
            except (OSError,TimeoutError):pass
    return LimitedServer(('127.0.0.1',port),Handler)

def main():
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--port',type=int,default=8871)
    a=p.parse_args()
    try:
        cfg=validate_config(json.loads(Path(a.config).read_text(encoding='utf-8-sig')))
        if not 1<=a.port<=65535:raise ValueError('invalid port')
    except (OSError,ValueError) as e:
        p.error(str(e) if type(e) is ValueError else 'cannot read configuration')
    rec={};aliases={};urls={}
    for c in cfg['cameras']:
        key=c['id']
        url=('synthetic',key) if c.get('mode')=='synthetic' else ('rtsp',c['url'])
        if url in urls:aliases[key]=urls[url];continue
        urls[url]=key;aliases[key]=key;rec[key]=Receiver(c,cfg['ffmpeg'])
    s=server(rec,aliases,a.port)
    try:
        for r in rec.values():r.thread.start();r.clock.start()
        print('CAMERA ENGINE',a.port,len(rec),'receivers',flush=True)
        s.serve_forever()
    finally:
        STOP.set();s.server_close()
        for r in rec.values():r.kill(r.proc)
        for r in rec.values():r.thread.join(timeout=3);r.clock.join(timeout=1)
if __name__=='__main__':main()
