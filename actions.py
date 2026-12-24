"""The only things "Hey Claude" can do on this PC. Claude has no tools: it names an action
in its answer, like [[open:spotify]], and anything not matched here is ignored."""
import ctypes,json,os,re,subprocess,time,urllib.parse,urllib.request
from pathlib import Path
CHROME=next((p for p in (Path(os.environ.get(v,""))/"Google/Chrome/Application/chrome.exe"
    for v in ("PROGRAMFILES","PROGRAMFILES(X86)","LOCALAPPDATA")) if p.exists()),None)
TAG=re.compile(r"\[\[\s*([a-z]+)\s*(?::\s*([^\[\]\n]{1,150}?))?\s*\]\]",re.I)
KEYS=dict(playpause=0xB3,next=0xB0,previous=0xB1,mute=0xAD,down=0xAE,up=0xAF)
PROMPT=(" You can also do these things on the user's PC, only when they ask for them, by starting your "
 "answer with the matching tag on its own line: "
 "[[open:spotify]] [[open:chrome]] [[open:youtube]] [[open:discord]] opens an app or site. "
 "[[youtube:words]] searches YouTube. [[spotify:words]] searches Spotify, but can't start a chosen song by itself. "
 "[[google:words]] searches Google. [[media:playpause]] [[media:next]] [[media:previous]] control what is playing. "
 "[[volume:up]] [[volume:down]] [[volume:mute]] [[volume:35]] change the PC's volume; mute switches it on and off. "
 "[[character:name]] changes your own voice and manner. [[lock]] locks the PC. [[pc]] gets the PC's current status, which you are then sent to answer from. "
 "Use several tags if several things are asked for. After the tags, say what you did in a few words. "
 "Nothing else is possible, such as files, messages, settings, closing apps or shutting down: say so, with no tag. "
 "Never mention the tags.")

def key(k,n=1):
    for _ in range(n):
        ctypes.windll.user32.keybd_event(KEYS[k],0,0,0)
        ctypes.windll.user32.keybd_event(KEYS[k],0,2,0)
        time.sleep(.01)

def chrome(url=None):
    if not CHROME:
        raise OSError("Chrome not found")
    subprocess.Popen([str(CHROME)]+([url] if url else []))

def plan(name,arg):
    """The function for one tag, or None if it isn't allowed."""
    name,arg=name.lower(),(arg or "").strip()
    low,q=arg.lower(),urllib.parse.quote(arg,safe="")
    if name=="open":
        return {"spotify":lambda:os.startfile("spotify:"),"discord":lambda:os.startfile("discord://-/"),
            "chrome":chrome,"youtube":lambda:chrome("https://www.youtube.com/")}.get(low)
    if name=="youtube" and arg:
        return lambda:chrome("https://www.youtube.com/results?search_query="+q)
    if name=="google" and arg:
        return lambda:chrome("https://www.google.com/search?q="+q)
    if name=="spotify" and arg:
        return lambda:os.startfile("spotify:search:"+q)
    if name=="media" and low in ("playpause","next","previous"):
        return lambda:key(low)
    if name=="volume":
        if low=="mute":
            return lambda:key("mute")
        if low in ("up","down"):
            return lambda:key(low,5)                    # 10%
        if re.fullmatch(r"\d{1,3}%?",low) and int(low.strip("%"))<=100:
            n=round(int(low.strip("%"))/2)              # each press is 2%
            return lambda:(key("down",50),key("up",n))
    if name=="lock" and not arg:
        return lambda:ctypes.windll.user32.LockWorkStation()
    return None

def clean(text):
    """The answer without tags, including one that is still being written."""
    return re.sub(r"\[\[?[^\]]*\]?$","",TAG.sub("",text)).lstrip()

def pc_status(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/pc",timeout=5) as r:
        d=json.load(r)
    n=lambda k:round(sum(d[k][-5:])/max(len(d[k][-5:]),1),1) if d.get(k) else None
    return (f"processor {n('cpu')}% busy at {d.get('ghz')} GHz, graphics {n('gpu')}% busy at {d.get('temp')} C, "
        f"memory {d.get('used')} of {d.get('total')} GB used, disk {n('disk')}% busy, "
        f"download {round((n('rx') or 0)/1000)} KB/s, upload {round((n('tx') or 0)/1000)} KB/s, on {d.get('net')}")
