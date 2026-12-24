"""The voices "Hey Claude, switch to ..." can use: who speaks, how, and with what sound effect.
ElevenLabs stock voices are used if there is a key, otherwise the built-in voice with the same effect."""
import io,wave
# name: (ElevenLabs voice, model, direction for the v3 model, built-in voice, effect, manner)
CHARACTERS={
 "jarvis":("onwK4e9ZLuTAKqWW03F9","eleven_flash_v2_5","",9,"hologram",
  "an impeccably polite British artificial intelligence running the house: crisp, unflappable, dry understatement"),
 "butler":("JBFqnCBsd6RMkjVDRZzb","eleven_flash_v2_5","",9,"room",
  "a grand old country-house butler: deeply courteous, faintly weary, quietly devastating wit"),
 "villain":("N2lVS1w4EtoT3dr4eOWO","eleven_v3","[sinister, theatrical British accent] ",6,"lair",
  "a theatrical British villain who helps you as if it were all part of a magnificent scheme"),
 "duchess":("pFZP5JQG7iQjIQuC4Bku","eleven_v3","[haughty, aristocratic British accent] ",3,"room",
  "a razor-tongued dowager duchess, appalled by modern life but always correct"),
 "newsreader":("onwK4e9ZLuTAKqWW03F9","eleven_flash_v2_5","",7,"wireless",
  "a 1940s British wireless announcer, treating every answer as a momentous bulletin"),
 "robot":("JBFqnCBsd6RMkjVDRZzb","eleven_flash_v2_5","",6,"robot",
  "a literal-minded but cheerful retro robot"),
}
DEFAULT="jarvis"

def effect(kind,pcm,rate):
    """Mono 16-bit sound in, WAV with the character's effect out."""
    import numpy as np
    x=np.frombuffer(pcm[:len(pcm)//2*2],"<i2").astype(np.float32)/32768
    rng=np.random.default_rng(7)
    def band(x,lo,hi):
        f=np.fft.rfft(x)
        q=np.fft.rfftfreq(len(x),1/rate)
        return np.fft.irfft(f/(1+(lo/np.maximum(q,1))**4)/(1+(q/hi)**4),len(x)).astype(np.float32)
    def hall(x,seconds,mix):
        n=int(seconds*rate)
        h=rng.normal(0,1,n)*np.exp(-6*np.arange(n)/n)
        h[:int(.012*rate)]=0
        h/=np.sqrt((h**2).sum())
        m=len(x)+n
        k=2**int(np.ceil(np.log2(m)))
        wet=np.fft.irfft(np.fft.rfft(x,k)*np.fft.rfft(band(h,250,5000),k),k)[:m]
        return np.pad(x,(0,n))+mix*wet
    def echo(x,ms,wobble,hz):
        i=np.arange(len(x))
        return np.interp(i-(ms+wobble*np.sin(2*np.pi*hz*i/rate))*rate/1000,i,x,left=0)
    if kind=="hologram":          # doubled and slightly metallic, like a voice in the walls
        x=band(x,110,9000)
        x=x+.42*echo(x,7,.8,.6)-.3*echo(x,13,1.1,.37)+.16*echo(x,23,.5,.9)
        x=hall(x+.25*band(x,2500,8000),.35,.16)
    elif kind=="room":
        x=hall(x,.45,.2)
    elif kind=="lair":            # deeper, in a large stone hall
        i=np.arange(0,len(x)-1,.9)
        x=np.interp(i,np.arange(len(x)),x)
        x=hall(x+.3*echo(x,11,1.5,.3),1.1,.34)
    elif kind=="wireless":        # an old radio set
        x=np.tanh(4*band(x,380,2900)/max(abs(x).max(),.01))
        x=x+rng.normal(0,.012,len(x))+(rng.random(len(x))<.0004)*rng.normal(0,.35,len(x))
        x=band(x,300,3400)
    elif kind=="robot":
        t=np.arange(len(x))/rate
        x=.45*x+.75*x*np.sign(np.sin(2*np.pi*48*t))*.8+.4*echo(x,6,0,1)
        x=band(x,140,6000)
    x=.9*x/max(abs(x).max(),.01)
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((x*32767).astype("<i2").tobytes())
    return b.getvalue()
