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
DOT=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg==")
seen=0
user=""

PAGE="""<!doctype html><meta charset=utf-8><title>Hub</title><style>
*{box-sizing:border-box}
body{margin:0;height:100vh;background:#141413;color:#f0eee6;font-family:system-ui,sans-serif;overflow:hidden;touch-action:none;user-select:none}
#v{display:flex;height:100vh;transition:transform .35s}
section{flex:0 0 100vw;min-width:0;height:100vh;padding:4vh 5vw;display:flex;flex-direction:column;justify-content:space-between}
#o{position:fixed;bottom:1.2vh;left:0;right:0;display:flex;justify-content:center;gap:1.2vw}
#o i{width:1.4vh;height:1.4vh;border-radius:50%;background:#4a4943}
#o .on{background:#f0eee6}
.r{display:flex;justify-content:space-between;align-items:baseline}
#t{font-size:15vh;font-weight:300;line-height:1}
#d{font-size:5vh;color:#b0aea5}
.l{font-size:5vh}.s{font-size:4vh;color:#b0aea5}
.b{height:4vh;background:#33322e;border-radius:2vh;overflow:hidden;margin:1.5vh 0}
.b div{height:100%;width:0;background:#d97757}
.b .hi{background:#e5484d}
#pc{display:grid;grid-template-columns:repeat(6,1fr);grid-template-rows:repeat(2,minmax(0,1fr));gap:2.4vh 2.6vw;padding:3vh 3vw 4.6vh}
.k{grid-column:span 2;display:flex;flex-direction:column;min-width:0;white-space:nowrap}
.w{grid-column:span 3}
.k .r{height:9.5vh}
.v{font-size:9vh;font-weight:300;line-height:1}
.w .v{font-size:7vh}
.k .s{height:6.4vh;font-size:4.6vh;line-height:1.2;color:#d0cec4}
.k .s small{font-size:3.4vh;color:#b0aea5}
svg{flex:1;height:0;min-height:0;width:100%;border:1px solid var(--c);background:linear-gradient(#ffffff12 1px,#0000 1px) 0 0/100% 25%,linear-gradient(90deg,#ffffff12 1px,#0000 1px) 0 0/16.67% 100%}
polyline{fill:none;stroke:var(--c);stroke-width:2.5;vector-effect:non-scaling-stroke}
polygon{fill:var(--c);opacity:.3}
.up{stroke-dasharray:5 4}
.n{font-size:11vh;font-weight:300;line-height:1.05}
#h{display:grid;grid-template:3.6vh repeat(7,1fr)/repeat(53,minmax(0,1fr));grid-auto-flow:column;gap:3px;height:25vh}
#h i{background:#151b23;border-radius:2px;outline:1px solid #ffffff0d;outline-offset:-1px}
#h .g1{background:#033a16}#h .g2{background:#196c2e}#h .g3{background:#2ea043}#h .g4{background:#56d364}
#h span{grid-row:1;font-size:3vh;line-height:1;color:#b0aea5;white-space:nowrap;width:0}
.c{display:flex;gap:1.4vw;font-size:4vh;line-height:1.45;white-space:nowrap}
.c span{color:#b0aea5}
.c .p{color:#f0eee6}
.c .m{flex:1;overflow:hidden;text-overflow:ellipsis}
</style>
<div id=v><section>
<div class=r><div id=t></div><div id=d></div></div>
<div><div class=r><span class=l>5-hour limit</span><span class=l id=p5>--</span></div><div class=b><div id=b5></div></div><div class=s id=r5></div></div>
<div><div class=r><span class=l>Weekly limit</span><span class=l id=p7>--</span></div><div class=b><div id=b7></div></div><div class=s id=r7></div></div>
<div class=r><span class=s>Whole account</span><span class=s id=a></span></div>
</section><section id=pc>
<div class=k style="--c:#117dbb"><div class=r><span class=l>CPU</span><span class=v id=vc>--</span></div><div class=s id=sc></div><svg viewBox="0 0 59 100" preserveAspectRatio=none id=gc></svg></div>
<div class=k style="--c:#8b12ae"><div class=r><span class=l>Memory</span><span class=v id=vm>--</span></div><div class=s id=sm></div><svg viewBox="0 0 59 100" preserveAspectRatio=none id=gm></svg></div>
<div class=k style="--c:#4da60c"><div class=r><span class=l>Disk C:</span><span class=v id=vd>--</span></div><div class=s>Active time</div><svg viewBox="0 0 59 100" preserveAspectRatio=none id=gd></svg></div>
<div class="k w" style="--c:#a74f01"><div class=r><span class=l id=nn>Wi-Fi</span><span class=v id=vr>--</span></div><div class="s r"><small id=sn></small><span id=vs></span></div><svg viewBox="0 0 59 100" preserveAspectRatio=none id=gn></svg></div>
<div class="k w" style="--c:#117dbb"><div class=r><span class=l>GPU</span><span class=v id=vg>--</span></div><div class="s r"><span></span><span id=sg></span></div><svg viewBox="0 0 59 100" preserveAspectRatio=none id=gg></svg></div>
</section><section id=git>
<div class=r><span class=l id=u>@USER@</span><span class=s id=ga>Waiting for GitHub</span></div>
<div class=r><div><div class=n id=g1>--</div><div class=s>contributions, past year</div></div><div><div class=n id=g2>--</div><div class=s>current streak</div></div><div><div class=n id=g3>--</div><div class=s>longest streak</div></div></div>
<div id=h></div><div id=cs></div>
</section></div><div id=o></div>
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
const ago=t=>{let m=Math.floor((Date.now()/1000-t)/60),h=Math.floor(m/60);return m<1?'just now':m<60?m+'m ago':h<24?h+'h ago':Math.floor(h/24)+'d ago'}
async function get(){try{x=await(await fetch('/data'+location.search)).json()}catch(e){}draw()}
get();setInterval(get,15000);setInterval(draw,1000)

// PC stats
const pct=v=>v==null?'--':Math.round(v)+'%'
const bps=v=>v==null?'--':v<999500?Math.round(v/1e3)+' Kbps':v<99.95e6?(v/1e6).toFixed(1)+' Mbps':Math.round(v/1e6)+' Mbps'
function line(a,max,c,fill){
 let p='',x0=60-a.length,first=null,last=0
 for(let i=0;i<a.length;i++){
  if(a[i]==null)continue
  if(first==null)first=x0+i
  last=x0+i
  p+=last+','+(100-Math.min(a[i]/max,1)*100).toFixed(1)+' '
 }
 if(!p)return ''
 return (fill?`<polygon points="${first},100 ${p}${last},100"/>`:'')+`<polyline class="${c}" points="${p}"/>`
}
async function pc(){
 let d
 try{d=await(await fetch('/pc')).json()}catch(e){return}
 if(!d.cpu)return
 let end=k=>d[k][d[k].length-1],top=1e5
 for(let k of ['cpu','mem','disk','gpu'])$('g'+k[0]).innerHTML=line(d[k],100,'',1)
 for(let k of ['rx','tx'])for(let v of d[k])while(v>top)top*=String(top)[0]=='2'?2.5:2
 $('gn').innerHTML=line(d.rx,top,'',1)+line(d.tx,top,'up',0)
 $('vc').textContent=pct(end('cpu'));$('sc').textContent=d.ghz?d.ghz.toFixed(2)+' GHz':''
 $('vm').textContent=pct(end('mem'));$('sm').textContent=d.used.toFixed(1)+' / '+d.total.toFixed(1)+' GB'
 $('vd').textContent=pct(end('disk'))
 $('nn').textContent=d.net;$('vr').textContent='↓ '+bps(end('rx'));$('vs').textContent='↑ '+bps(end('tx'))
 $('sn').textContent='Scale '+bps(top).replace('.0','')
 $('vg').textContent=pct(end('gpu'));$('sg').textContent=d.temp?d.temp+' °C':''
}

// GitHub
const U=$('u').textContent
if(!U)$('git').remove()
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
   for(let [k,s] of [['p',c.repo],['m',c.msg],['',ago(new Date(c.at)/1000)]]){
    let e=document.createElement('span')
    e.className=k;e.textContent=s;r.append(e)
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
 for(let j=0;j<N;j++)$('o').children[j].className=j==n?'on':''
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
