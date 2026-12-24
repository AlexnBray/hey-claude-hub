"""Listening and speaking for voice.py. Everything here runs on this PC.
Audio is only held in memory: nothing is saved or sent anywhere."""
import collections,queue,re,time
from pathlib import Path
import numpy as np
import sentencepiece
import sherpa_onnx as so
RATE=16000
STEP=1600                 # 0.1 s of sound
# Speech-to-text writes "Claude" in several ways, such as "cool" or "court" in some accents. Needing it here as well filters out false alarms
WAKE=re.compile(r"\b(?:(?:hey|hay|hi|hello|okay|ok|hake|hate)\W+(?:claude?s?|clau|claw|clawed|clawd|claus|clod|cloud|clode|clord|lord|laud|cloyd|clyde|clark|clot|klaud|klaus|klod|plod|claudia?)|(?:hey|hay)\W+(?:code|coda|cool|cole|coal|cold|court|courts|cord|chord|core|caught|called|clawd|crawled|quad|qualled|cloth|club|clue|gord|gaud)|(?:he|a|aye|eh)\W+claude?|heyclaude)\b[\s,.!?:-]*",re.I)
GAINS=1,5,20              # listen at several volumes, for near and far voices

JARVIS=re.compile(r"\b(?:(?:hey|hay|hi|hello|okay|ok|a)\W+)?(?:jarvis|jarvy|jarvus|javis|jervis|travis's|jarves|charvis|garvis|jobbers?|jarbis|jarvas)\b[\s,.!?:-]*",re.I)
# When the small detector has already heard the phrase, "hey" and any word starting like "Claude" will do
LOOSE=re.compile(r"\b(?:hey|hay|hate|hake)\W+(?!google|goo|chloe|claire|can\b|could|come|kids|guys|girls?\b|good|close|check|call\b|get|go\b|give|cut|cat|christ|question)(?:[ckgq]\w+|lord|laud)\b[\s,.!?:-]*",re.I)
taught=[None,0]          # the user's own versions, from "voice.py teach"

def learned(models):
    """Reload what "teach" saved, if it has changed."""
    f=Path(models).parent/"heard.txt"
    t=f.stat().st_mtime if f.exists() else 0
    if t!=taught[1]:
        w=[re.escape(x.strip()).replace("\\ ",r"\W+") for x in f.read_text(encoding="utf-8").splitlines() if x.strip()] if t else []
        taught[:]=[re.compile(r"\b(?:"+"|".join(w)+r")\b[\s,.!?:-]*",re.I) if w else None,t]

def question(text,loose=False):
    """What was said after the wake phrase, or None if that wasn't said."""
    for r in (WAKE,JARVIS,taught[0],LOOSE if loose else None):
        m=None
        for m in r.finditer(text) if r else ():
            pass
        if m:
            return text[m.end():].strip()
    return None

LIKE=re.compile(r"\b(?:jarvis|cl[aeou]\w*|lord|cord|court|chord)\b",re.I)     # words in an answer that could wake it

def interrupts(text,answer):
    """Whether this is someone talking over the answer, rather than the answer itself coming back through the mic."""
    said=set(re.findall(r"\w+",answer.lower()))
    for r in (WAKE,JARVIS,taught[0]):
        for m in r.finditer(text) if r else ():
            w=re.findall(r"\w+",m[0].lower())
            if len(w)>1 and w[-1] not in said:
                return True
    return False

def sentences(text):
    """Split an answer into pieces, so the first can be spoken while the rest is prepared."""
    out=[]
    for s in re.split(r"(?<=[.!?])\s+",text.strip()):
        if out and len(out[-1])<40:
            out[-1]+=" "+s
        elif s:
            out.append(s)
    return out

class HighPass:
    """Removes fan and motor hum below about 400 Hz. Speech stays clear without it."""
    def __init__(self,cut=400,taps=201):
        n=np.arange(taps)-taps//2
        h=-2*cut/RATE*np.sinc(2*cut/RATE*n)*np.blackman(taps)
        h[taps//2]+=1
        self.h,self.old=h,np.zeros(taps-1,np.float32)
    def __call__(self,b):
        x=np.concatenate([self.old,b])
        self.old=x[-len(self.old):]
        return np.convolve(x,self.h,"valid").astype(np.float32)

class Ears:
    def __init__(self,models):
        def d(n):
            return next(p for p in (Path(models)/("dl_"+n)).iterdir() if p.is_dir())
        k=d("sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2")
        a=d("sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2")
        t=d("supertonic")
        def f(p,g):
            return str(sorted(p.glob(g))[0])
        words=Path(models)/"wake.txt"
        sp=sentencepiece.SentencePieceProcessor(model_file=str(k/"bpe.model"))
        toks=[sp.encode(x,out_type=str) for x in ("HEY CLAUDE","HEY CLOUD","HEY CLAWED","HEY CLORD","HEY CORD","HEY JARVIS")]
        self.models=models
        words.write_text("".join(" ".join(x)+"\n" for x in toks),encoding="utf-8")
        self.kws=so.KeywordSpotter(tokens=str(k/"tokens.txt"),encoder=f(k,"encoder*-64.onnx"),
            decoder=f(k,"decoder*-64.onnx"),joiner=f(k,"joiner*-64.onnx"),keywords_file=str(words),
            num_threads=1,keywords_score=3,keywords_threshold=0.05)
        self.asr=so.OfflineRecognizer.from_transducer(encoder=f(a,"encoder*.onnx"),decoder=f(a,"decoder*.onnx"),
            joiner=f(a,"joiner*.onnx"),tokens=str(a/"tokens.txt"),num_threads=4,model_type="nemo_transducer")
        v=so.VadModelConfig()
        v.silero_vad.model=str(Path(models)/"dl_silero_vad.onnx"/"silero_vad.onnx")
        v.silero_vad.min_silence_duration=0.1
        v.sample_rate=RATE
        self.vad=so.VoiceActivityDetector(v,buffer_size_in_seconds=30)
        c=so.OfflineTtsConfig()
        m=c.model.supertonic
        for x in ("duration_predictor","text_encoder","vector_estimator","vocoder"):
            setattr(m,x,str(t/(x+".int8.onnx")))
        m.tts_json,m.unicode_indexer,m.voice_style=str(t/"tts.json"),str(t/"unicode_indexer.bin"),str(t/"voice.bin")
        c.model.num_threads=4
        self.tts=so.OfflineTts(c)

    def speak(self,text,voice=9):
        """One piece of text as raw 16-bit sound, with its rate."""
        g=so.GenerationConfig()
        g.sid,g.speed,g.num_steps,g.extra=voice,1.0,5,{"lang":"en"}
        a=self.tts.generate(text,g)
        s=np.asarray(a.samples,dtype=np.float32)
        s*=.9/max(abs(s).max(),.05)
        return (s*32767).astype("<i2").tobytes(),a.sample_rate

    def text(self,samples):
        samples=samples*(.5/max(abs(samples).max(),.005))
        s=self.asr.create_stream()
        s.accept_waveform(RATE,samples)
        self.asr.decode_stream(s)
        return s.result.text.strip()

    def listen(self,blocks,on_wake,on_question,on_cancel,note=lambda *a:None,answer=lambda:None):
        """Run over 0.1 s blocks of sound until "Hey Claude", then collect the question.
        Two checks listen for the phrase: a small detector that always runs, and
        speech-to-text on the first moments of each sentence. That text is thrown away.
        answer() gives the words being spoken by the Hub, if any. Then only a clear phrase counts."""
        recent=collections.deque(maxlen=25)      # the last 2.5 s, to include the phrase itself
        clean=HighPass()
        def streams():
            return [self.kws.create_stream() for _ in GAINS]
        st,heard=streams(),None
        floor,burst,still,peak=.001,0,9,0               # background level, length of this sentence, quiet before it
        for b in blocks:
            level=float(np.sqrt((clean(b)**2).mean()))     # loudness without hum
            floor=min(max(level,1e-5),floor*1.01)
            if heard is None:
                recent.append(b)
                hit=sure=False
                for g,x in zip(GAINS,st):
                    x.accept_waveform(RATE,np.clip(b*g,-1,1))
                    while self.kws.is_ready(x):
                        self.kws.decode_stream(x)
                        if self.kws.get_result(x):
                            hit=True
                            break
                talking=level>max(2*floor,.0008)
                still=0 if talking else still+1
                burst=burst+1 if burst or talking else 0
                peak=max(peak,level) if burst else 0
                # Check while someone is talking, and once more when they pause
                own=answer()
                if hit and own is not None and LIKE.search(own):     # it may have heard the answer, so read the words
                    hit=interrupts(self.text(np.concatenate(recent)),own)
                    if not hit:
                        st=streams()
                    how="over the answer"
                else:
                    how="detector"
                if not hit and (burst in (6,8,10,12,15,18,22,28,36) or (still==5 and burst>=8) or (own is not None and burst>36 and burst%10==0)):
                    t=self.text(np.concatenate(list(recent)[-burst-4:]))   # just this sentence, so it's quick
                    learned(self.models)
                    hit=sure=question(t) is not None if own is None else interrupts(t,own)
                    how="words" if own is None else "over the answer"
                    m=re.match(r"\W*(hey|hay|hi|okay|ok)\W+(\w+)",t,re.I)
                    if own is not None:
                        pass                         # the Hub's own words aren't worth logging
                    elif m and not hit:
                        note("nearly heard the wake phrase:",m[1],m[2])
                    elif still==5 and not hit:
                        note("speech heard, no wake phrase, level %.4f over %.4f"%(peak,floor))
                if still>=5:
                    burst=0
                if hit:
                    note("woke by",how)
                    heard,n,quiet,voice,top=list(recent),0,0,0,3*floor
                    loud=max(max(abs(x).max() for x in heard),.005)
                    self.vad.reset()
                    on_wake()
                continue
            heard.append(b)
            n+=1
            top=max(top,level)
            self.vad.accept_waveform(np.clip(b*(.5/loud),-1,1).astype(np.float32))
            voice=0 if self.vad.is_speech_detected() else voice+1
            # Go by loudness, and once a voice has been recognised, ignore other steady noise such as music
            if level>max(2.5*floor,.12*top) and (voice<5 or voice>=n):
                quiet=0
            else:
                quiet+=1
            # Look at each 0.8 s pause. After "Hey Claude" alone, allow 5 s for the question; 20 s in total
            late=n>=200 or (n>=50 and quiet>=8)
            if quiet==8 or late:
                t=self.text(np.concatenate(heard))
                q=question(t,loose=True)
                if q is None and sure:           # it was heard a moment ago, so drop its two words
                    q=" ".join(t.split()[2:])
                if q and re.search(r"\w",q):
                    on_question(q)
                elif q is None or late:
                    on_cancel("no question" if q is not None else "not the wake phrase: "+" ".join(t.split()[:2]))
                else:
                    continue
                heard,burst,still=None,0,9
                recent.clear()
                st=streams()

def teach(models,name=""):
    """Learn how this person says the wake phrase. Only the words are saved, no sound."""
    e=Ears(models)
    f=Path(models).parent/"heard.txt"
    new=set(f.read_text(encoding="utf-8").splitlines()) if f.exists() else set()
    common={"google","there","mate","guys","man","you","good","so","what","can","i","the","and","that","is","it","everyone","siri","alexa"}
    src=mic(lambda *a:None,name)
    print("\nSay it the way you normally would, from where you normally sit.\n")
    for phrase in ("Hey Claude","Hey Jarvis"):
        for n in range(1,6):
            print(f"  {phrase} ({n} of 5) - say it NOW...",end="",flush=True)
            b=[next(src) for _ in range(27)]
            t=e.text(np.concatenate(b))
            w=re.findall(r"[a-z']+",t.lower())
            if question(t) is not None:
                r="recognised"
            elif 2<=len(w)<=3 and w[0] in ("hey","hay","hi","a","he","hate","okay","ok","eh","i") and w[1] not in common:
                new.add(" ".join(w[:2]))
                r="learned"
            else:
                r="couldn't use that one"
            print(f'\r  {phrase} ({n} of 5): heard "{t}" - {r}'.ljust(75),flush=True)
            for _ in range(8):
                next(src)
    f.write_text("\n".join(sorted(new)),encoding="utf-8")
    print("\nDone. The running listener picks this up by itself.")

def mic(log,name=""):
    """0.1 s blocks from the microphone with this in its name, or Windows' default. Reconnects if it is unplugged."""
    import sounddevice as sd
    while True:
        q=queue.Queue(maxsize=300)
        def cb(data,frames,t,status):
            try:
                q.put_nowait(data[:,0].copy())
            except queue.Full:
                pass
        try:
            dev=next(i for i,d in enumerate(sd.query_devices()) if d["max_input_channels"]
                and name.lower() in d["name"].lower() and sd.query_hostapis(d["hostapi"])["name"]=="MME")
            with sd.InputStream(device=dev,samplerate=RATE,channels=1,dtype="float32",blocksize=STEP,callback=cb):
                log("listening for Hey Claude on",sd.query_devices(dev)["name"])
                while True:
                    yield q.get(timeout=5)
        except (StopIteration,queue.Empty,sd.PortAudioError) as e:
            log("microphone lost, retrying:",type(e).__name__,e)
            time.sleep(10)
            sd._terminate()
            sd._initialize()
