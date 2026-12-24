"""Claude usage, PC stats and GitHub dashboard for a Google Nest Hub.
python hub.py "Hub name"   serve the page and cast it
python hub.py              serve only (preview at http://localhost:8765)
python hub.py status       called by Claude Code, saves your limits
Options: --github USER     add the GitHub screen
         --port N          use another port
"""
import argparse,base64,json,re,socket,subprocess,sys,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import gh,pc
PORT=8765
NW=getattr(subprocess,"CREATE_NO_WINDOW",0)
F=Path.home()/".claude"/"hub.json"
FONT=Path(__file__).with_name("font.woff2")
DOT=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg==")
seen=0
user=""

PAGE="""<!doctype html><meta charset=utf-8><title>Hub</title><style>
@font-face{font-family:T;src:url(/font.woff2);font-weight:200 700}
*{box-sizing:border-box}
body{margin:0;height:100vh;background:#141413;color:#fff;font:4vh/1.3 T,monospace;overflow:hidden;touch-action:none;user-select:none;--dim:#999}
b{font-weight:700}
#v{display:flex;height:100vh;transition:transform .35s}
section{flex:0 0 100vw;min-width:0;height:100vh;padding:14.5vh 4vw 6vh;display:flex;flex-direction:column;justify-content:space-between}
.r{display:flex;justify-content:space-between;align-items:baseline}
.s{color:var(--dim)}
#n{position:fixed;z-index:1;top:3vh;left:4vw;right:4vw;display:flex;align-items:center;gap:1vw;font-size:4.2vh}
#n b{color:#d77757;margin-right:1vw}
#n span{position:relative;padding:.6vh 1.2vw;color:var(--dim)}
#n span:before{content:'';position:absolute;top:-4vh;bottom:-2.5vh;left:-.5vw;right:-.5vw}
#n .on{background:#b1b9f9;color:#141413;font-weight:700}
#n i{font-style:normal;margin-left:auto}
#o{position:fixed;bottom:1.8vh;left:0;right:0;display:flex;justify-content:center;gap:1.2vw}
#o i{width:1.4vh;height:1.4vh;background:#4a4943}
#o .on{background:#d77757}
.x{position:relative;border:2px solid #55534d;border-radius:1.6vh;padding:2.4vh 1.4vw 1.6vh;min-width:0}
.x>b{position:absolute;top:-2.7vh;left:1.2vw;background:#141413;padding:0 .8vw;white-space:nowrap;color:var(--c)}
#w{border-color:#d77757;--c:#d77757;display:flex;align-items:center;gap:3vw;padding:2.6vh 2.6vw 2vh}
#w svg{width:15vw;height:13vh;fill:#d77757}
#d{white-space:pre}
#t{font-size:12vh;line-height:1;margin-left:auto}
.u{display:flex;align-items:center;gap:2vw;margin:.8vh 0}
.b{flex:1;height:4.4vh;background:#505370}
.b div{height:100%;width:0;background:#b1b9f9}
.b .hi{background:#ff6b80}
.u span{width:18vw;white-space:nowrap}
#pc{display:grid;grid-template-columns:repeat(6,1fr);grid-template-rows:repeat(2,minmax(0,1fr));gap:4.4vh 1.6vw}
.k{grid-column:span 2;display:flex;flex-direction:column;white-space:nowrap;border-color:var(--c)}
.w{grid-column:span 3}
.v{font-size:8vh;line-height:1.05}
.w .v{font-size:6.6vh;line-height:1.27}
.k .s{color:#c9c7be}
canvas{flex:1;height:0;min-height:0;width:100%;margin-top:.8vh}
.n{font-size:7.5vh;line-height:1.1}
#h{display:grid;grid-template:3.8vh repeat(7,1fr)/repeat(53,minmax(0,1fr));grid-auto-flow:column;gap:3px;height:25vh}
#h i{background:#151b23;outline:1px solid #ffffff0d;outline-offset:-1px}
#h .g1{background:#033a16}#h .g2{background:#196c2e}#h .g3{background:#2ea043}#h .g4{background:#56d364}
#h span{grid-row:1;font-size:2.9vh;line-height:1;color:var(--dim);white-space:nowrap;width:0}
.c{position:relative;padding-left:3vw;white-space:nowrap;font-size:3.7vh;line-height:1.28}
.c:before{content:'';position:absolute;left:.3vw;top:1.5vh;width:1.7vh;height:1.7vh;border-radius:50%;background:#4eba65}
.c .m{color:var(--dim);overflow:hidden;text-overflow:ellipsis;padding-left:2.4vw;position:relative}
.c .m:before{content:'';position:absolute;left:.2vw;top:.4vh;width:1.2vw;height:2vh;border:solid #777;border-width:0 0 2px 2px}
</style>
<div id=n><b>Claude Hub</b><span>Usage</span><span>PC</span><span>GitHub</span><i id=tt></i></div>
<div id=v><section>
<div class=x id=w><b>Welcome back!</b><svg viewBox="0 0 18 6" preserveAspectRatio=none><path d="M3 0h12v1h-12zM3 1h2v1h-2zM6 1h6v1h-6zM13 1h2v1h-2zM1 2h16v1h-16zM3 3h12v1h-12zM4 4h1v1h-1zM6 4h1v1h-1zM11 4h1v1h-1zM13 4h1v1h-1z"/></svg><div class=s id=d></div><div id=t></div></div>
<div><b>Current session</b><div class=u><div class=b><div id=b5></div></div><span id=p5>--</span></div><div class=s id=r5></div></div>
<div><b>Current week</b><div class=u><div class=b><div id=b7></div></div><span id=p7>--</span></div><div class=s id=r7></div></div>
<div class=s id=a>Waiting for Claude Code</div>
</section><section id=pc>
<div class="x k" style="--c:#3d9fdf"><b>CPU</b><div class=v id=vc>--</div><div class=s id=sc>&nbsp;</div><canvas id=gc></canvas></div>
<div class="x k" style="--c:#b45fd3"><b>Memory</b><div class=v id=vm>--</div><div class=s id=sm>&nbsp;</div><canvas id=gm></canvas></div>
<div class="x k" style="--c:#6cc02a"><b>Disk C:</b><div class=v id=vd>--</div><div class=s>active time</div><canvas id=gd></canvas></div>
<div class="x k w" style="--c:#dc8432"><b id=nn>Wi-Fi</b><div class=v id=vr>--</div><div class="s r"><span id=vs style="color:#ffe0bd"></span><span id=sn></span></div><canvas id=gn></canvas></div>
<div class="x k w" style="--c:#3d9fdf"><b>GPU</b><div class=v id=vg>--</div><div class=s id=sg>&nbsp;</div><canvas id=gg></canvas></div>
</section><section id=git>
<div class=r><div><div class=n id=g1>--</div><div class=s>contributions (1y)</div></div><div><div class=n id=g2>--</div><div class=s>current streak</div></div><div><div class=n id=g3>--</div><div class=s>longest streak</div></div></div>
<div id=h></div><div id=cs></div>
<div class="r s"><span id=u>@USER@</span><span id=ga>Waiting for GitHub</span></div>
</section></div><div id=o></div>
<script>
const $=i=>document.getElementById(i)
let x={}
const tm=n=>n.toLocaleTimeString('en-AU',{hour:'numeric',minute:'2-digit'}).replace(' ','')
function at(t,day){
 let n=new Date(t*1000)
 return (day?n.toLocaleDateString('en-AU',{weekday:'short',day:'numeric',month:'short'}).replace(',','')+', ':'')+tm(n)
}
function lim(k,w,now){
 let p=w?w.used_percentage:null,gone=w&&w.resets_at<now
 if(gone)p=0
 $('p'+k).textContent=p==null?'--':Math.round(p)+'% used'
 $('b'+k).style.width=Math.min(p||0,100)+'%'
 $('b'+k).className=p>=80?'hi':''
 if(!w){$('r'+k).textContent='Waiting for Claude Code';return}
 if(gone){$('r'+k).textContent='Has reset since last update';return}
 let m=Math.ceil((w.resets_at-now)/60),h=Math.floor(m/60),d=Math.floor(h/24)
 $('r'+k).textContent='Resets '+at(w.resets_at,d||h>12)+' (in '+(d?d+'d '+h%24+'h':h?h+'h '+m%60+'m':m+'m')+')'
}
function draw(){
 let n=new Date(),now=n/1000,l=x.limits||{}
 $('t').textContent=$('tt').textContent=tm(n)
 $('d').textContent=n.toLocaleDateString('en-AU',{weekday:'long',day:'numeric',month:'long'}).replace(' ','\\n')
 lim(5,l.five_hour,now);lim(7,l.seven_day,now)
 if(x.at){let m=Math.floor((now-x.at)/60);$('a').textContent='Updated '+(m<1?'just now':m<60?m+'m ago':Math.floor(m/60)+'h ago')}
}
const ago=t=>{let m=Math.floor((Date.now()/1000-t)/60),h=Math.floor(m/60);return m<1?'just now':m<60?m+'m ago':h<24?h+'h ago':Math.floor(h/24)+'d ago'}
async function get(){try{x=await(await fetch('/data'+location.search)).json()}catch(e){}draw()}
get();setInterval(get,15000);setInterval(draw,1000)

// PC stats
const pct=v=>v==null?'--':Math.round(v)+'%'
const bps=v=>v==null?'--':v<999500?Math.round(v/1e3)+' Kbps':v<99.95e6?(v/1e6).toFixed(1)+' Mbps':Math.round(v/1e6)+' Mbps'
// One column of blocks per second, b draws a second line on top
function plot(id,a,max,b){
 let e=$(id),w=e.clientWidth,h=e.clientHeight,g=e.getContext('2d'),rows=Math.floor(h/6),X=i=>Math.round(i*w/60)
 if(!w||!rows)return
 if(e.width!=w||e.height!=h){e.width=w;e.height=h}
 let fit=v=>Math.max(1,Math.round(Math.min(v/max,1)*rows)),cell=(i,j)=>g.fillRect(X(i),h-j*6+1,X(i+1)-X(i)-1,5)
 g.clearRect(0,0,w,h)
 for(let i=0;i<60;i++){
  let v=a[i-60+a.length],n=v==null?0:fit(v)
  g.fillStyle='#24231f'
  for(let j=n+1;j<=rows;j++)cell(i,j)
  g.fillStyle=getComputedStyle(e).getPropertyValue('--c')
  for(let j=1;j<=n;j++)cell(i,j)
  v=b&&b[i-60+b.length]
  if(v!=null&&fit(v)>1){g.fillStyle='#ffe0bd';cell(i,fit(v))}
 }
}
async function pc(){
 let d
 try{d=await(await fetch('/pc')).json()}catch(e){return}
 if(!d.cpu)return
 let end=k=>d[k][d[k].length-1],top=1e5
 for(let k of ['cpu','mem','disk','gpu'])plot('g'+k[0],d[k],100)
 for(let k of ['rx','tx'])for(let v of d[k])while(v>top)top*=String(top)[0]=='2'?2.5:2
 plot('gn',d.rx,top,d.tx)
 $('vc').textContent=pct(end('cpu'));$('sc').textContent=d.ghz?d.ghz.toFixed(2)+' GHz':''
 $('vm').textContent=pct(end('mem'));$('sm').textContent=d.used.toFixed(1)+' / '+d.total.toFixed(1)+' GB'
 $('vd').textContent=pct(end('disk'))
 $('nn').textContent=d.net;$('vr').textContent='↓ '+bps(end('rx'));$('vs').textContent='↑ '+bps(end('tx'))
 $('sn').textContent='max '+bps(top).replace('.0','')
 $('vg').textContent=pct(end('gpu'));$('sg').textContent=d.temp?d.temp+' °C':''
}

// GitHub
const U=$('u').textContent
if(!U){$('git').remove();$('n').children[3].remove()}
let old=''
async function git(){
 if(!U)return
 let t
 try{t=await(await fetch('/gh')).text()}catch(e){return}
 let d=JSON.parse(t)
 if(d.at)$('ga').textContent='Updated '+ago(d.at)
 if(d.commits){
  $('cs').textContent=''
  for(let c of d.commits){
   let r=document.createElement('div');r.className='c'
   let l=document.createElement('div');l.className='r';r.append(l)
   for(let [o,g,k,s] of [[l,'b','',c.repo],[l,'span','s',ago(new Date(c.at)/1000)],[r,'div','m',c.msg]]){
    let e=document.createElement(g)
    e.className=k;e.textContent=s;o.append(e)
   }
   $('cs').append(r)
  }
 }
 if(!d.days||d.days==old)return
 old=d.days
 let day=n=>n+(n==1?' day':' days'),h=$('h'),t0=new Date(d.from),o=t0.getUTCDay()
 $('g1').textContent=d.total.toLocaleString('en-AU');$('g2').textContent=day(d.cur);$('g3').textContent=day(d.best)
 h.textContent=''
 for(let i=0;i<d.days.length;i++){
  let e=document.createElement('i'),c=Math.floor((i+o)/7)+1,w=(i+o)%7,x=new Date(t0.getTime()+i*864e5)
  e.className='g'+d.days[i];e.style.gridArea=(w+2)+'/'+c;h.append(e)
  if(x.getUTCDate()==1&&c<52){
   let s=document.createElement('span');s.style.gridColumn=c
   s.textContent=x.toLocaleDateString('en-AU',{month:'short',timeZone:'UTC'}).slice(0,3);h.append(s)
  }
 }
}
git();setInterval(git,60000)

// Swipe and dots
const V=$('v'),N=V.children.length
let n=0,x0=null,dx=0
for(let i=0;i<N;i++)$('o').append(document.createElement('i'))
function go(i){
 n=i;x0=null
 V.style.transition='';V.style.transform=`translateX(${-100*n}vw)`
 for(let j=0;j<N;j++)$('o').children[j].className=$('n').children[j+1].className=j==n?'on':''
 $('tt').hidden=n==0
 if(n==1)pc()
}
addEventListener('pointerdown',e=>{
 if(!e.isPrimary)return
 x0=e.clientX;dx=0;V.style.transition='none';pc()
})
addEventListener('pointermove',e=>{
 if(x0==null||!e.isPrimary)return
 dx=e.clientX-x0;V.style.transform=`translateX(calc(${-100*n}vw + ${dx}px))`
})
function end(e){
 if(x0==null||!e.isPrimary)return
 let k=[...$('n').children].indexOf(e.target)-1
 if(Math.abs(dx)<10&&k>=0&&k<N)return go(k)
 go(dx<-60?Math.min(n+1,N-1):dx>60?Math.max(n-1,0):n)
}
addEventListener('pointerup',end);addEventListener('pointercancel',end)
go(0)
setInterval(()=>{if(n==1)pc()},1000)

// The Cast SDK adds elements that block touch, so remove them
// (from github.com/swiergot/ha-catt-fix)
function untouch(){
 new MutationObserver(l=>{
  let own=true
  for(let m of l)if(!V.contains(m.target))own=false
  if(own)return
  for(let e of document.querySelectorAll('touch-controls'))e.remove()
  for(let e of document.querySelectorAll('div'))if(!V.contains(e)&&!e.contains(V)&&e.innerHTML.includes('--cast-controls'))e.remove()
 }).observe(document.documentElement,{childList:true,subtree:true})
}
// The Hub closes casts that play nothing for ~10 min, so load a tiny image every 9
function keep(){
 if(!window.cast||!cast.framework)return
 let F=cast.framework,c=F.CastReceiverContext.getInstance(),m=document.createElement('cast-media-player')
 if(!c.getDeviceCapabilities())return
 untouch()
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
            b,c=PAGE.replace("@USER@",user).encode(),"text/html; charset=utf-8"
        elif u[0]=="/data":
            if u[-1]=="hub":
                seen=time.time()
            pc.poll()
            d={}
            try:
                d=json.loads(F.read_text())
            except (OSError,ValueError):
                pass
            b,c=json.dumps(d).encode(),"application/json"
        elif u[0]=="/pc":
            pc.poll()
            b,c=pc.data,"application/json"
        elif u[0]=="/gh":
            b,c=gh.data,"application/json"
        elif u[0]=="/font.woff2":
            b,c=FONT.read_bytes(),"font/woff2"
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
    if sys.argv[1:]==["status"]:
        status()
        sys.exit()
    p=argparse.ArgumentParser()
    p.add_argument("hub",nargs="?")
    p.add_argument("--github",default="",metavar="USER")
    p.add_argument("--port",type=int,default=PORT)
    a=p.parse_args()
    PORT=a.port
    user=a.github
    if user and not re.fullmatch(r"[A-Za-z0-9-]+",user):
        p.error("that isn't a GitHub username")
    if a.hub:
        threading.Thread(target=cast,args=(a.hub,),daemon=True).start()
    threading.Thread(target=pc.run,daemon=True).start()
    if user:
        threading.Thread(target=gh.run,args=(user,),daemon=True).start()
    print(f"Preview: http://localhost:{PORT}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("0.0.0.0",PORT),H).serve_forever()
    except KeyboardInterrupt:
        pass
