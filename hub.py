"""Claude usage dashboard for a Google Nest Hub.
python hub.py "Hub name"   serve the page and cast it
python hub.py              serve only (preview at http://localhost:8765)
python hub.py status       called by Claude Code, saves your limits
"""
import base64,json,socket,subprocess,sys,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
PORT=8765
NW=getattr(subprocess,"CREATE_NO_WINDOW",0)
F=Path.home()/".claude"/"hub.json"
DOT=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg==")
seen=0

PAGE="""<!doctype html><meta charset=utf-8><title>Claude usage</title><style>
*{box-sizing:border-box}
body{margin:0;height:100vh;background:#141413;color:#f0eee6;font-family:system-ui,sans-serif;padding:4vh 5vw;display:flex;flex-direction:column;justify-content:space-between}
.r{display:flex;justify-content:space-between;align-items:baseline}
#t{font-size:15vh;font-weight:300;line-height:1}
#d{font-size:5vh;color:#b0aea5}
.l{font-size:5vh}.s{font-size:4vh;color:#b0aea5}
.b{height:4vh;background:#33322e;border-radius:2vh;overflow:hidden;margin:1.5vh 0}
.b div{height:100%;width:0;background:#d97757}
.b .hi{background:#e5484d}
</style>
<div class=r><div id=t></div><div id=d></div></div>
<div><div class=r><span class=l>5-hour limit</span><span class=l id=p5>--</span></div><div class=b><div id=b5></div></div><div class=s id=r5></div></div>
<div><div class=r><span class=l>Weekly limit</span><span class=l id=p7>--</span></div><div class=b><div id=b7></div></div><div class=s id=r7></div></div>
<div class=r><span class=s>Whole account</span><span class=s id=a></span></div>
<script>
const $=i=>document.getElementById(i)
let x={}
function lim(k,w,now){
 let p=w?w.used_percentage:null,gone=w&&w.resets_at<now
 if(gone)p=0
 $('p'+k).textContent=p==null?'--':Math.round(p)+'%'
 $('b'+k).style.width=Math.min(p||0,100)+'%'
 $('b'+k).className=p>=80?'hi':''
 if(!w){$('r'+k).textContent='Waiting for Claude Code';return}
 if(gone){$('r'+k).textContent='Has reset since last update';return}
 let m=Math.ceil((w.resets_at-now)/60),h=Math.floor(m/60),d=Math.floor(h/24)
 $('r'+k).textContent='Resets in '+(d?d+'d '+h%24+'h':h?h+'h '+m%60+'m':m+'m')
}
function draw(){
 let n=new Date(),now=n/1000,l=x.limits||{}
 $('t').textContent=n.toLocaleTimeString('en-AU',{hour:'numeric',minute:'2-digit'})
 $('d').textContent=n.toLocaleDateString('en-AU',{weekday:'long',day:'numeric',month:'long'})
 lim(5,l.five_hour,now);lim(7,l.seven_day,now)
 if(x.at){let m=Math.floor((now-x.at)/60);$('a').textContent='Updated '+(m<1?'just now':m<60?m+'m ago':Math.floor(m/60)+'h ago')}
}
async function get(){try{x=await(await fetch('/data'+location.search)).json()}catch(e){}draw()}
get();setInterval(get,15000);setInterval(draw,1000)
// The Hub closes casts that play nothing for ~10 min, so load a tiny image every 9
function keep(){
 if(!window.cast||!cast.framework)return
 let F=cast.framework,c=F.CastReceiverContext.getInstance(),m=document.createElement('cast-media-player')
 if(!c.getDeviceCapabilities())return
 m.style.display='none';document.body.append(m)
 function ping(){
  let q=new F.messages.LoadRequestData(),i=new F.messages.MediaInformation()
  i.contentId=location.origin+'/dot.png';i.contentType='image/png';i.streamType=F.messages.StreamType.NONE
  q.media=i;q.autoplay=true;q.requestId=0
  c.getPlayerManager().load(q).catch(()=>{})
 }
 c.addEventListener(F.system.EventType.READY,()=>{ping();setInterval(ping,540000)})
 let o=new F.CastReceiverOptions();o.disableIdleTimeout=true;c.start(o)
}
if(navigator.userAgent.includes('CrKey')){
 let j=document.createElement('script');j.src='https://www.gstatic.com/cast/sdk/libs/caf_receiver/v3/cast_receiver_framework.js'
 j.onload=keep;document.head.append(j)
}
</script>"""

def status():
    d=json.loads(sys.stdin.buffer.read().decode("utf-8"))
    r=d.get("rate_limits") or {}
    if r:
        F.write_text(json.dumps({"limits":r,"at":time.time()}))
    out=[d["model"]["display_name"]]
    for k,n in (("five_hour","5h"),("seven_day","7d")):
        if k in r:
            out.append(f"{n} {r[k]['used_percentage']:.0f}%")
    print(" | ".join(out))

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        global seen
        u=self.path.split("?")
        if u[0]=="/":
            b,c=PAGE.encode(),"text/html; charset=utf-8"
        elif u[0]=="/data":
            if u[-1]=="hub":
                seen=time.time()
            d={}
            try:
                d=json.loads(F.read_text())
            except (OSError,ValueError):
                pass
            b,c=json.dumps(d).encode(),"application/json"
        elif u[0]=="/dot.png":
            b,c=DOT,"image/png"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type",c)
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(b)
    def log_message(self,*a):
        pass

def ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    s.connect(("8.8.8.8",80))
    a=s.getsockname()[0]
    s.close()
    return a

def cast(name):
    while True:
        if time.time()-seen>90:
            print(time.strftime("%H:%M"),"casting to",name)
            try:
                r=subprocess.run([sys.executable,"-m","catt.cli","-d",name,"cast_site",f"http://{ip()}:{PORT}/?hub"],capture_output=True,creationflags=NW,text=True,timeout=60)
                if r.returncode:
                    print((r.stderr or r.stdout).strip())
            except Exception as e:
                print("cast failed:",e)
            time.sleep(60)
        time.sleep(10)

if __name__=="__main__":
    a=sys.argv[1:]
    if a==["status"]:
        status()
        sys.exit()
    if a:
        threading.Thread(target=cast,args=(a[0],),daemon=True).start()
    print(f"Preview: http://localhost:{PORT}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("0.0.0.0",PORT),H).serve_forever()
    except KeyboardInterrupt:
        pass
