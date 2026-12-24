"""Ask Claude by voice, with answers shown and spoken on a Google Nest Hub.
Say "Hey Claude, ..." or "Hey Jarvis, ..." near this PC's microphone (see ears.py).
Also answers Google Tasks: "Hey Google, set a task to ask Claude ...".

python voice.py run HUB_IP          listen and answer
python voice.py ask HUB_IP "..."    answer one question (test)
python voice.py teach               learn how you say "Hey Claude" and "Hey Jarvis"
python voice.py key                 save an ElevenLabs key for a better voice
python voice.py login client.json   one-time Google sign-in, only for Google Tasks
"""
import base64,hashlib,json,os,queue,re,secrets,shutil,socket,subprocess,sys,threading,time,webbrowser,zlib
import urllib.error,urllib.parse,urllib.request
import actions
from characters import CHARACTERS,DEFAULT,effect
from http.server import BaseHTTPRequestHandler,HTTPServer,ThreadingHTTPServer
from pathlib import Path
PORT=8766          # hub.py's dashboard with answers added on top
DASH=8765          # hub.py itself, which stays unchanged
POLL=5             # seconds between checks (Google allows 50,000 a day, this uses about 17,000)
MODEL="sonnet"
NW=getattr(subprocess,"CREATE_NO_WINDOW",0)
D=Path(os.environ.get("LOCALAPPDATA") or Path.home())/"claude-hub-voice"
TOKEN,LOG=D/"token.json",D/"voice.log"
SCOPE="https://www.googleapis.com/auth/tasks"   # write access is only used to tick off answered tasks
API="https://tasks.googleapis.com/tasks/v1/lists/@default/tasks"
# Google sometimes keeps "set a task to" in the title, or hears "Claude" as a similar word
ASK=re.compile(r"^\s*(?:please\s+)?(?:(?:set|add|create|make)\s+(?:a\s+|an\s+)?(?:new\s+)?(?:task|reminder)[\s,:.-]+(?:to\s+|for\s+me\s+to\s+)?|remind\s+me\s+to\s+)?(?:ask|tell)\s+(?:claude|claud|clawed|clod|cloud)\b[\s,:.-]*(.+)$",re.I|re.S)
SYSTEM=("You play a character, given in brackets before each question. Stay in it in how you phrase things, "
 "with one light touch of wit at most, but keep facts right and answers short. Don't assume the user's gender. The characters: "
 +"; ".join(f"{k}: {v[5]}" for k,v in CHARACTERS.items())+". "
 "You answer questions spoken to a smart display. Your answer is shown on it and read aloud. "
 "Give the answer first, in plain text with no markdown, in at most 80 words. "
 "The question came through speech recognition, so allow for misheard words. "
 "Earlier turns may be included so you can follow on from them. "
 "You have no live data such as news or weather. If a question needs it, say so briefly."+actions.PROMPT)

state={"id":0,"q":"","a":"","done":False,"listen":False,"say":0,"n":0,"all":True,"tok":0,"took":0,"boot":int(time.time())}
clips=[]    # the current answer as speech, in pieces
ears=None
lock=threading.Lock()
past=[]     # recent questions and answers, forgotten after 30 quiet minutes
asked=0
seen=0      # last time the Hub's page checked in
hub=""
talking=0   # when the Hub should finish the piece it is speaking

# Added to the end of hub.py's page
OVERLAY="""<style>
#ask{position:fixed;inset:0;z-index:9;background:#141413;padding:5vh 5vw;display:none;flex-direction:column}
#askq{font-size:4.5vh;color:#d77757;margin-bottom:3vh;max-height:18vh;overflow:hidden}
#askw{flex:1;min-height:0;overflow:hidden}
#askt{font-size:4vh;color:#999}
#askb{display:flex;align-items:center;gap:2vw;color:#d77757;font-size:4.5vh;white-space:nowrap;padding-top:2vh}
#askb.big{font-size:8vh;position:absolute;left:5vw;top:42vh}
#askb svg{width:1.15em;height:1.15em;flex:none;stroke:#d77757;stroke-linecap:round;fill:#d77757}
#askv{background:linear-gradient(90deg,#d77757 40%,#ffd9c7 50%,#d77757 60%) 0/250% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:askm 1.6s linear infinite}
#askb.still #askv{animation:none;background:none;color:#999}
#askd{color:#999;font-size:.62em}
@keyframes askm{from{background-position:120% 0}to{background-position:-20% 0}}
#asks{position:fixed;z-index:9;left:0;right:0;bottom:0;padding:2vh;text-align:center;font-size:5vh;font-weight:700;background:#d77757;color:#141413;pointer-events:none}
#asks:empty{display:none}
#aska{line-height:1.3;white-space:pre-wrap}
</style>
<div id=ask><div id=askq></div><div id=askw><div id=aska></div></div><div id=askt></div><div id=askb><svg viewBox='-10 -10 20 20'></svg><span id=askv></span><span id=askd></span></div></div><div id=asks></div>
<script>(()=>{
const E=i=>document.getElementById(i),au=new Audio()
let shown='',spoke=null,leave=0,busy=false,boot=0,lis=false,next=0,s={n:0,all:true},on=false,tapped=false,fails=0
function fit(){let s=9;do{E('aska').style.fontSize=s+'vh';s-=.25}while(s>=3&&E('aska').scrollHeight>E('askw').clientHeight)}
const report=m=>fetch('/report?'+encodeURIComponent(m)).catch(()=>{})
const hide=()=>{E('ask').style.display='none';leave=0;on=false;next=1e9;au.pause()}
// Plays the pieces of the answer in turn. The Hub blocks sound until the page has been tapped once.
function play(){
 if(on||next>=s.n)return
 let k=next++
 on=true;au.src='/say.wav?'+spoke+'.'+k
 au.play().then(()=>{E('askt').textContent='';if(!k)report('speaking')}).catch(e=>{
  if(e.name=='AbortError')return
  on=false;next=1e9;E('askt').textContent='Tap for sound';report('no sound: '+e.name)
 })
}
au.onended=()=>{on=false;play()}
au.onerror=()=>{on=false}
// The working animation from Claude Code
const VERBS='Accomplishing Baking Booping Brewing Calculating Cerebrating Channelling Churning Clauding Coalescing Cogitating Combobulating Computing Concocting Conjuring Considering Contemplating Cooking Crafting Crunching Deciphering Deliberating Determining Discombobulating Divining Elucidating Enchanting Envisioning Finagling Flibbertigibbeting Forging Frolicking Germinating Hatching Herding Honking Hustling Ideating Imagining Incubating Inferring Jiving Manifesting Marinating Meandering Moseying Mulling Musing Mustering Noodling Percolating Perusing Philosophising Pondering Pontificating Puttering Puzzling Reticulating Ruminating Scheming Schlepping Shimmying Simmering Smooshing Spelunking Stewing Sussing Synthesizing Tinkering Transmuting Unfurling Unravelling Vibing Wandering Whirring Wibbling Wizarding Wrangling'.split(' ')
const PAST=['Baked','Brewed','Churned','Cogitated','Cooked','Crunched','Pondered','Worked']
// Each frame: spokes, length, thickness
const STAR=[[0,0,3],[4,5,1.6],[8,6,1.4],[6,7.5,2],[8,8.5,2],[8,9,3]].map(([n,r,w])=>{
 let p='';for(let i=0;i<n;i++){let a=2*Math.PI*i/n-Math.PI/2;p+='M0 0L'+(r*Math.cos(a)).toFixed(2)+' '+(r*Math.sin(a)).toFixed(2)}
 return n?'<path fill=none stroke-width='+w+' d="'+p+'"/>':'<circle r='+w*.7+' stroke=none />'
}),ORDER=[0,1,2,3,4,5,5,4,3,2,1]
let mode='',began=0,verb='',frame=0,took=0,tick=0
const pick=l=>l[Math.floor(Math.random()*l.length)]
function work(m){
 if(m==mode)return
 if(m=='done')took=Math.max(1,Math.round(s.took))
 if(m=='listen')began=Date.now()
 if(m=='think')began=Date.now()-s.age*1000
 mode=m;tick=0;verb=m=='listen'?'Listening':m=='think'?pick(VERBS):verb
 if(m=='done')verb=pick(PAST)
 spin()
}
function spin(){
 if(!mode||E('ask').style.display=='none')return
 let done=mode=='done',t=Math.floor((Date.now()-began)/1000)
 if(mode=='think'&&++tick%25==0)verb=pick(VERBS)
 E('askb').querySelector('svg').innerHTML=STAR[done?4:ORDER[frame=(frame+1)%ORDER.length]]
 E('askb').className=(done?'still ':'')+(E('aska').textContent?'':'big')
 E('askv').textContent=done?verb+' for '+took+'s':verb+'\u2026'
 E('askd').textContent=mode=='listen'?'':(done?'':'('+t+'s')+(s.tok?(done?'':' ')+'\u00b7 \u2193 '+s.tok+' tokens':'')+(done?'':')')
}
setInterval(spin,120)
function open(q,a){E('ask').style.display='flex';if(q!=E('askq').textContent)E('askt').textContent='';E('askq').textContent=q;E('aska').textContent=a;fit()}
async function poll(){
 if(busy)return
 busy=true
 try{
  s=await(await fetch('/state?VERSION.'+(s.sig||''))).json()
  if(fails>2)E('asks').textContent=''
  fails=0
  let k=s.id+'/'+s.done+'/'+s.a.length
  if(boot&&s.boot!=boot)return location.reload()
  boot=s.boot
  E('asks').textContent=tapped?'':'Tap once to turn on sound'
  if(spoke==null){let old=s.done&&s.age>90;spoke=old?s.say:0;if(old)shown=k}   // don't repeat an old answer after a reload
  if(s.listen){if(!lis){hide();lis=true;open('','');work('listen')}}
  else{
   if(lis){lis=false;if(k==shown||!s.id)hide()}
   if(s.id&&k!=shown){
    if(!shown.startsWith(s.id+'/'))mode='';
    shown=k;open(s.q,s.a);work(s.done?'done':'think')
    leave=s.done?Date.now()+Math.max(30,s.a.split(/\\s+/).length*.6)*1000:0
   }
   if(s.say&&s.say!=spoke){spoke=s.say;next=0;on=false}
   play()
  }
 }catch(e){if(++fails>2)E('asks').textContent="Can't reach the PC. Check its Wi-Fi"}
 busy=false
 if(leave&&Date.now()>leave&&!on&&(next>=s.n&&s.all))hide()
}
E('ask').onclick=()=>{if(E('askt').textContent){next=0;on=false;play()}else hide()}
report('page loaded, version VERSION')
for(let n of ['pointerup','touchend','click'])addEventListener(n,()=>{if(!tapped){tapped=true;E('asks').textContent='';report('tapped')}},true)
;(async()=>{for(;;){await poll();await new Promise(r=>setTimeout(r,fails?1000:40))}})()
})()</script>"""

def log(*a):
    s=time.strftime("%Y-%m-%d %H:%M:%S ")+" ".join(map(str,a))
    if sys.stdout:
        print(s,flush=True)
    D.mkdir(parents=True,exist_ok=True)
    if LOG.exists() and LOG.stat().st_size>1_000_000:
        LOG.replace(LOG.with_suffix(".old"))
    with LOG.open("a",encoding="utf-8") as f:
        f.write(s+"\n")

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        global seen,talking
        # Only the Hub and this PC may read questions and answers
        if self.client_address[0] not in (hub,"127.0.0.1"):
            self.send_error(403)
            return
        p,_,arg=self.path.partition("?")
        if p in ("/","/data","/pc","/gh","/font.woff2","/dot.png"):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{DASH}{self.path}",timeout=10) as r:
                    b,c=r.read(),r.headers["Content-Type"]
            except OSError:
                self.send_error(502)
                return
            if p=="/":
                b+=OVERLAY.replace("VERSION",str(state["boot"])).encode()
        elif p=="/state":
            boot,_,had=arg.partition(".")
            if self.client_address[0]==hub and boot==str(state["boot"]):   # an outdated page doesn't count
                seen=time.time()
            # Answer as soon as something changes, or after a second
            end=time.time()+1
            while (now:=str(zlib.crc32(json.dumps(dict(state)).encode())))==had and time.time()<end:
                time.sleep(.02)
            b,c=json.dumps(dict(state,sig=now,age=time.time()-asked)).encode(),"application/json"
        elif p=="/say.wav":
            i,_,k=arg.partition(".")
            if i!=str(state["say"]) or not k.isdigit() or int(k)>=len(clips):
                self.send_error(404)
                return
            b,c=clips[int(k)],"audio/wav"
            talking=time.time()+(len(b)-44)/2/int.from_bytes(b[24:28],"little")+1
        elif p=="/report":
            log("Hub:",ascii(urllib.parse.unquote(arg))[:200])
            b,c=b"","text/plain"
        else:
            self.send_error(404)
            return
        # Media players ask for files in pieces
        m=re.fullmatch(r"bytes=(\d+)-(\d*)",self.headers.get("Range","")) if p=="/say.wav" else None
        n=len(b)
        if m and int(m[1])<n:
            i,j=int(m[1]),min(int(m[2] or n-1),n-1)
            b=b[i:j+1]
            self.send_response(206)
            self.send_header("Content-Range",f"bytes {i}-{j}/{n}")
        else:
            self.send_response(200)
        self.send_header("Accept-Ranges","bytes" if p=="/say.wav" else "none")
        self.send_header("Content-Length",str(len(b)))
        self.send_header("Content-Type",c)
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(b)
    def log_message(self,*a):
        pass

def ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    s.connect((hub,80))
    a=s.getsockname()[0]
    s.close()
    return a

def find(name):
    """The Hub's IP address from its name or address, or "" if it can't be found."""
    try:
        return socket.gethostbyname(name)
    except (OSError,UnicodeError):
        pass
    try:
        for l in catt("scan",out=True).splitlines():      # "IP - name - maker and model"
            i,_,rest=l.partition(" - ")
            if rest.rpartition(" - ")[0].strip().lower()==name.strip().lower():
                return i.strip()
    except (OSError,subprocess.SubprocessError):
        pass
    return ""

def catt(*a,out=False):
    exe=str(Path(sys.base_prefix)/"python.exe") if os.name=="nt" else sys.executable   # where catt is installed
    r=subprocess.run([exe,"-m","catt.cli",*(["-d",hub] if hub else []),*a],capture_output=True,text=True,
        encoding="utf-8",errors="replace",env=dict(os.environ,PYTHONIOENCODING="utf-8"),creationflags=NW,stdin=subprocess.DEVNULL,timeout=45)
    if out:
        return r.stdout
    return "" if r.returncode==0 else (r.stderr or r.stdout).strip() or f"exit {r.returncode}"

def show():
    """Put the dashboard with answers on the Hub, unless it is already there."""
    if time.time()-seen<4:
        return True
    for n in range(4):   # the Hub sometimes ignores a cast
        try:
            t=time.time()
            # A new cast fails while the dashboard's session is open, so close that first
            catt("stop")
            time.sleep(1.5)
            e=catt("cast_site",f"http://{ip()}:{PORT}/?hub")
            sent=time.time()
            while not e and time.time()-sent<8:
                if seen>t:
                    return True
                time.sleep(.3)
            log("cast failed:",e or "the Hub didn't load the page")
        except (OSError,subprocess.SubprocessError) as e:
            log("cast failed:",e)
    return False

def stay():
    """Bring the page back if something replaced it, as hub.py does for its own."""
    while True:
        time.sleep(10)
        if time.time()-seen>75 and (state["done"] or not state["id"]):
            show()

KEY=D/"elevenlabs.key"
eleven={"off":0}
def eleven_call(path,key,body=None):
    q=urllib.request.Request("https://api.elevenlabs.io/v1/"+path,json.dumps(body).encode() if body else None,
        headers={"xi-api-key":key,"Content-Type":"application/json"})
    with urllib.request.urlopen(q,timeout=8) as r:
        return r.read()

CHAR=D/"character.txt"
def character():
    try:
        n=CHAR.read_text().strip()
    except OSError:
        n=""
    return n if n in CHARACTERS else DEFAULT

def speech(text,before=""):
    """Speak as the current character: ElevenLabs if there is a key and it works, otherwise the voice on this PC."""
    voice,model,how,own,fx,_=CHARACTERS[character()]
    if KEY.exists() and time.time()>eleven["off"]:
        try:
            b={"text":how+text,"model_id":model}
            if model!="eleven_v3":
                b["previous_text"]=before[-300:]
            return effect(fx,eleven_call(f"text-to-speech/{voice}/stream?output_format=pcm_24000",KEY.read_text().strip(),b),24000)
        except urllib.error.HTTPError as e:
            log("ElevenLabs error, using the PC's voice for 10 minutes:",e.code,ascii(e.read().decode(errors="replace"))[:250])
        except OSError as e:
            log("ElevenLabs unreachable, using the PC's voice for 10 minutes:",type(e).__name__)
        eleven["off"]=time.time()+600
    return effect(fx,*ears.speak(text,own))

def save_key():
    import getpass
    k=getpass.getpass("Paste your ElevenLabs API key and press Enter (it stays hidden): ").strip()
    if not k:
        sys.exit("No key entered.")
    try:
        n=len(eleven_call(f"text-to-speech/{CHARACTERS[DEFAULT][0]}/stream?output_format=pcm_24000",k,{"text":"At your service.","model_id":"eleven_flash_v2_5"}))
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs refused it ({e.code}): {e.read().decode(errors='replace')[:300]}\nNothing was saved.")
    D.mkdir(parents=True,exist_ok=True)
    KEY.write_text(k)
    print(f"It works ({n} bytes of speech). Key saved. The next answer will use the new voice.")

class Brain:
    """Keeps one Claude running, so a question doesn't wait for it to start."""
    def __init__(self):
        self.p,self.turns,self.lock=None,0,threading.Lock()
    def start(self):
        exe=shutil.which("claude") or str(Path.home()/".local/bin/claude.exe")
        D.mkdir(parents=True,exist_ok=True)
        env={k:v for k,v in os.environ.items() if not k.startswith("CLAUDE")}
        # No tools: a misheard sentence can't touch files or run anything
        self.p=subprocess.Popen([exe,"-p","--model",MODEL,"--effort","low","--tools","","--strict-mcp-config",
            "--safe-mode","--no-session-persistence","--system-prompt",SYSTEM,"--input-format","stream-json",
            "--output-format","stream-json","--verbose","--include-partial-messages"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            text=True,encoding="utf-8",errors="replace",cwd=D,env=env,creationflags=NW)
        self.turns=0
    def stop(self):
        if self.p:
            self.p.kill()
            self.p=None
    def ask(self,q,on_text,wanted):
        """Send one question, passing on the answer as it is written. Stops early if not wanted any more."""
        with self.lock:
            if not self.p or self.p.poll() is not None or self.turns>=20:
                self.stop()
                self.start()
            if not self.turns:   # a new Claude needs telling what was said before
                q="".join(f"Earlier question: {x}\nYour answer: {y}\n\n" for x,y in past)+"Question now: "+q
            q=f"[{character()}] "+q
            self.turns+=1
            p=self.p
            late=threading.Timer(60,p.kill)
            late.start()
            text=""
            try:
                p.stdin.write(json.dumps({"type":"user","message":{"role":"user","content":q}})+"\n")
                p.stdin.flush()
                for l in p.stdout:
                    d=json.loads(l) if l.startswith("{") else {}
                    e=d.get("event") or {}
                    if e.get("type")=="content_block_delta" and e["delta"].get("type")=="text_delta":
                        text+=e["delta"]["text"]
                        on_text(text)
                    if e.get("type")=="message_delta" and wanted():
                        state["tok"]=(e.get("usage") or {}).get("output_tokens") or state["tok"]
                    if not wanted():
                        self.stop()
                        return text
                    if d.get("type")=="result":
                        if d.get("is_error") or not text.strip():
                            raise RuntimeError(str(d.get("result"))[:300])
                        return text.strip()
                raise RuntimeError("Claude stopped before answering")
            except Exception:
                self.stop()
                raise
            finally:
                late.cancel()
    def ready(self,fresh=False):
        """Have a Claude waiting for the next question."""
        with self.lock:
            if fresh:
                self.stop()
            if not self.p or self.p.poll() is not None:
                self.start()
brain=Brain()

def pieces(text,done,final):
    """Finished sentences in text after position done, as (sentence, new position)."""
    out=[]
    if not done and (m:=re.match(r"[^.!?]{25,}?[,;:](?=\s)",text)):   # start speaking a long first sentence early
        out,done=[m[0]],m.end()
    for m in re.finditer(r"[.!?][\"')]*(?=\s)|\Z" if final else r"[.!?][\"')]*(?=\s)",text):
        x=text[done:m.end()].strip()
        if len(x)>=12 or (final and x and m.end()==len(text)):
            out.append(x)
            done=m.end()
    return out,done

def answer(q,act=False):
    """Show, speak and remember one answer. True if Claude answered and the Hub showed it.
    Only questions from this PC's microphone may act on the PC."""
    global clips,asked
    t=time.time()
    with lock:
        if t-asked>1800 and past:
            past.clear()
            brain.turns=99   # start a new conversation
        asked=t
        me=state["id"]+1
        clips=[]
        state.update(id=me,q=q,a="",done=False,listen=False,n=0,all=False,tok=0)
    mine=lambda:state["id"]==me
    ok,first=[False],[0,0]
    c=threading.Thread(target=lambda:ok.__setitem__(0,show()))
    c.start()
    say=queue.Queue()
    def speak():
        before=""
        while (x:=say.get()) is not None and mine():
            try:
                w=speech(x,before)
                before+=" "+x
            except Exception as e:
                log("speech failed:",type(e).__name__,e)
                continue
            with lock:
                if mine():
                    clips.append(w)
                    state.update(say=me,n=len(clips))
            first[1]=first[1] or time.time()-t
        with lock:
            if mine():
                state["all"]=True
    v=threading.Thread(target=speak)
    v.start()
    pos=0
    def send(text,final=False):
        nonlocal pos
        out,pos=pieces(text,pos,final)
        for x in out if ears else []:
            say.put(x)
    acted,status=[],[]
    def do(raw):
        """Carry out each tag once, as soon as it is written."""
        for m in list(actions.TAG.finditer(raw))[len(acted):]:
            acted.append(m[0])
            if not act or not mine() or len(acted)>6:
                log("action not allowed here")
            elif m[1].lower()=="pc":
                status.append(1)
            elif m[1].lower()=="character":
                if (m[2] or "").lower() in CHARACTERS:
                    CHAR.write_text(m[2].lower())
                    log("character:",m[2].lower())
            else:
                f=actions.plan(m[1],m[2])
                log("action:",m[1].lower(),m[2] if m[1].lower() in ("open","media","volume") else "", "" if f else "(not on the list)")
                if f:
                    try:
                        f()
                    except Exception as e:
                        log("action failed:",type(e).__name__,e)
                        say.put("Sorry, that didn't work.")
    def on_text(raw):
        do(raw)
        text=actions.clean(raw)
        if status or not text:
            return
        first[0]=first[0] or time.time()-t
        with lock:
            if mine():
                state["a"]=text
                state["tok"]=max(state["tok"],len(raw)//4)   # an estimate until Claude reports the real number
        send(text)
    good=True
    try:
        a=brain.ask(q,on_text,mine)
        do(a)
        if status and mine():
            status.clear()
            acted[:]=[None]*6     # nothing more to carry out while reading the status
            a=brain.ask("PC status: "+actions.pc_status(DASH)+". Now answer the question from this, without tags.",on_text,mine)
        a=actions.clean(a) or "Done."
        if acted and not act:
            a="I can only control the PC when you ask through its own microphone."
        past.append((q,a))
        del past[:-8]
    except Exception as e:
        log("claude failed:",type(e).__name__,e)
        a,good,pos="Claude couldn't answer that. Details are in voice.log on the PC.",False,0
    send(a,True)
    say.put(None)
    with lock:
        if mine():
            state.update(a=a,done=True,took=time.time()-t)
    text=time.time()-t
    v.join()
    c.join()
    log(f"first words {first[0]:.1f}s, voice from {first[1]:.1f}s, text done {text:.1f}s, all {time.time()-t:.1f}s, on the Hub: {ok[0]}")
    threading.Thread(target=brain.ready,daemon=True).start()
    return good and ok[0]

def mic_name():
    f=D/"mic.txt"      # part of a microphone's name. Without it, Windows' default is used
    return f.read_text(encoding="utf-8-sig").strip() if f.exists() else ""

def load_ears():
    global ears,ears_module
    try:
        import ears as ears_module
        ears=ears_module.Ears(D/"models")
        return True
    except Exception as e:
        log("speech models failed to load:",type(e).__name__,e)
        return False

def hear():
    if not load_ears():
        return
    if os.name=="nt":   # above normal priority, so busy apps don't make it miss words
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x8000)
    def wake():
        global talking
        talking=0        # the page stops speaking
        state["listen"]=True
    def cancel(why):
        state["listen"]=False
        log("ignored:",why)
    while True:
        try:
            ears.listen(ears_module.mic(log,mic_name()),wake,
                lambda q:threading.Thread(target=answer,args=(q,True),daemon=True).start(),cancel,log,
                lambda:state["a"] if time.time()<talking else None)
        except Exception as e:
            state["listen"]=False
            log("listening failed:",type(e).__name__,e)
            time.sleep(10)

# ---- Google Tasks

def post(url,d):
    with urllib.request.urlopen(url,urllib.parse.urlencode(d).encode(),timeout=20) as r:
        return json.load(r)

def login(path):
    c=json.loads(Path(path).read_text())
    if "installed" not in c:
        sys.exit("That isn't a Desktop app client. Create the OAuth client again as type Desktop app.")
    c=c["installed"]
    got={}
    class R(BaseHTTPRequestHandler):
        def do_GET(self):
            q=dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            ok=secrets.compare_digest(q.get("state",""),st)
            if ok:
                got.update(q)
            self.send_response(200 if ok else 400)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab." if ok else b"Ignored.")
        def log_message(self,*a):
            pass
    st,ver=secrets.token_urlsafe(24),secrets.token_urlsafe(64)
    s=HTTPServer(("127.0.0.1",0),R)
    s.timeout=5
    red=f"http://127.0.0.1:{s.server_port}"
    ch=base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()
    url="https://accounts.google.com/o/oauth2/v2/auth?"+urllib.parse.urlencode(dict(
        client_id=c["client_id"],redirect_uri=red,response_type="code",scope=SCOPE,state=st,
        code_challenge=ch,code_challenge_method="S256",access_type="offline",prompt="consent"))
    print("Opening Google sign-in. If nothing opens, go to:\n"+url,flush=True)
    webbrowser.open(url)
    end=time.time()+300
    while not got and time.time()<end:
        s.handle_request()
    s.server_close()
    if "code" not in got:
        sys.exit("Sign-in failed: "+got.get("error","timed out after 5 minutes"))
    t=post("https://oauth2.googleapis.com/token",dict(code=got["code"],client_id=c["client_id"],
        client_secret=c["client_secret"],redirect_uri=red,grant_type="authorization_code",code_verifier=ver))
    if SCOPE not in t.get("scope","").split():
        sys.exit("Google Tasks access wasn't ticked. Run login again and tick it.")
    D.mkdir(parents=True,exist_ok=True)
    TOKEN.write_text(json.dumps({"client_id":c["client_id"],"client_secret":c["client_secret"],
        "refresh_token":t["refresh_token"]}))
    print("Signed in.")

access={"t":"","until":0}
def api(url,method="GET",body=None):
    if time.time()>access["until"]:
        r=post("https://oauth2.googleapis.com/token",dict(json.loads(TOKEN.read_text()),grant_type="refresh_token"))
        access.update(t=r["access_token"],until=time.time()+r["expires_in"]-60)
    q=urllib.request.Request(url,json.dumps(body).encode() if body else None,method=method,
        headers={"Authorization":"Bearer "+access["t"],"Content-Type":"application/json"})
    with urllib.request.urlopen(q,timeout=20) as r:
        return json.load(r)

def questions():
    """Open tasks that start with "ask Claude", oldest first."""
    out,page=[],""
    while True:
        r=api(API+"?showCompleted=false&maxResults=100"+(f"&pageToken={page}" if page else ""))
        for t in r.get("items",[]):
            m=ASK.match(t.get("title",""))
            if m and t.get("status")!="completed":
                out.append((t.get("updated",""),t["id"],m[1].strip()))
        page=r.get("nextPageToken")
        if not page:
            return [(i,q) for _,i,q in sorted(out)]

def tick(i):
    api(API+"/"+urllib.parse.quote(i,safe=""),"PATCH",{"status":"completed"})

def watch():
    handled,wait=set(),POLL
    log("watching Google Tasks")
    while True:
        try:
            for i,q in questions():
                if i in handled:
                    continue
                handled.add(i)
                # Failed ones stay open in Google Tasks and are tried again after a restart
                if answer(q):
                    tick(i)
                    time.sleep(min(60,max(20,len(state["a"].split())//2)))   # reading time before the next one
            wait=POLL
        except urllib.error.HTTPError as e:
            log("Google error:",e.code,e.read().decode(errors="replace")[:300])
            wait=min(wait*2,300)
        except (OSError,ValueError,KeyError) as e:
            log("error:",type(e).__name__,e)
            wait=min(wait*2,300)
        time.sleep(wait)

if __name__=="__main__":
    a=sys.argv[1:]
    if a==["key"]:
        save_key()
    elif a==["teach"]:
        py=D/"venv/Scripts/python.exe"
        if Path(sys.prefix)!=D/"venv":     # the speech toolkit lives in its own environment
            sys.exit(subprocess.run([str(py),__file__,"teach"]).returncode)
        import ears as ears_module
        ears_module.teach(D/"models",mic_name())
    elif len(a)==2 and a[0]=="login":
        login(a[1])
    elif (len(a)==2 and a[0]=="run") or (len(a)==3 and a[0]=="ask"):
        while not (hub:=find(a[1])):
            log("can't find the Hub, retrying:",ascii(a[1]))
            if a[0]=="ask":
                sys.exit("Can't find the Hub. Try its IP address.")
            time.sleep(15)      # the network may not be up yet after signing in
        s=ThreadingHTTPServer(("0.0.0.0",PORT),H)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        if a[0]=="run":
            threading.Thread(target=stay,daemon=True).start()
            threading.Thread(target=brain.ready,daemon=True).start()
            if TOKEN.exists():
                threading.Thread(target=watch,daemon=True).start()
            hear()
            threading.Event().wait()   # keep answering Google Tasks if the models are missing
        load_ears()
        ok=answer(a[2],True)
        print(state["a"])
        time.sleep(50)   # long enough to see and hear it
        sys.exit(0 if ok else 1)
    else:
        sys.exit(__doc__)
