"""PC stats once a second, from the same Windows sources as Task Manager.
Only runs while something calls poll(). Read the latest JSON from data.
"""
import ctypes,json,threading,time
from ctypes import wintypes as W
KEYS=("cpu","mem","disk","rx","tx","gpu")
PATHS={
    "cpu":r"\Processor Information(_Total)\% Processor Utility",
    "perf":r"\Processor Information(_Total)\% Processor Performance",
    "base":r"\Processor Information(_Total)\Processor Frequency",
    "idle":r"\PhysicalDisk(*)\% Idle Time",
    "gpu":r"\GPU Engine(*)\Utilization Percentage"}
data=b"{}"
last=0
on=threading.Event()

class Val(ctypes.Structure):
    _fields_=[("st",W.DWORD),("v",ctypes.c_double)]
class Item(ctypes.Structure):
    _fields_=[("name",W.LPWSTR),("val",Val)]
class Adapter(ctypes.Structure):
    _fields_=[("h",W.UINT),("lo",W.DWORD),("hi",W.LONG),("n",W.ULONG),("p",W.BOOL)]
class Adapters(ctypes.Structure):
    _fields_=[("n",W.ULONG),("a",Adapter*16)]
class Query(ctypes.Structure):
    _fields_=[("h",W.UINT),("type",ctypes.c_int),("p",ctypes.c_void_p),("n",W.UINT)]
class Perf(ctypes.Structure):
    _fields_=[("i",W.UINT),("clocks",ctypes.c_uint64*5),("fan",W.ULONG),("power",W.ULONG),("temp",W.ULONG),("state",ctypes.c_ubyte)]

class Counters:
    def __init__(self):
        self.dll=ctypes.WinDLL("pdh")
        self.q=W.HANDLE()
        self.h={}
        self.dll.PdhOpenQueryW(None,None,ctypes.byref(self.q))
        for k,p in PATHS.items():
            h=W.HANDLE()
            if self.dll.PdhAddEnglishCounterW(self.q,p,None,ctypes.byref(h))==0:
                self.h[k]=h
        self.read()
    def read(self):
        self.dll.PdhCollectQueryData(self.q)
    def all(self,k):
        """[(instance,value)], empty if the counter is missing"""
        out=[]
        if k not in self.h:
            return out
        fmt=0x8200 # double, not capped at 100
        size,n=W.DWORD(0),W.DWORD(0)
        f=self.dll.PdhGetFormattedCounterArrayW
        f(self.h[k],fmt,ctypes.byref(size),ctypes.byref(n),None)
        if not size.value:
            return out
        buf=ctypes.create_string_buffer(size.value)
        if f(self.h[k],fmt,ctypes.byref(size),ctypes.byref(n),buf):
            return out
        a=ctypes.cast(buf,ctypes.POINTER(Item))
        for i in range(n.value):
            if a[i].val.st<2:
                out.append((a[i].name,a[i].val.v))
        return out
    def one(self,k):
        a=self.all(k)
        return a[0][1] if a else None
    def close(self):
        self.dll.PdhCloseQuery(self.q)

class Gpu:
    """Finds the real GPU and reads its temperature. Needs no admin."""
    def __init__(self):
        self.dll=ctypes.WinDLL("gdi32")
        self.h=None
        self.luid=""
        best=-1
        e=Adapters()
        if self.dll.D3DKMTEnumAdapters(ctypes.byref(e)):
            return
        for i in range(e.n):
            a=e.a[i]
            t=-1
            # Virtual monitors have no driver name
            if self.ask(a.h,8,ctypes.create_string_buffer(2080)):
                t=self.temp(a.h) or 0
            if t>best:
                self.close()
                best,self.h=t,a.h
                self.luid=f"luid_0x{a.hi&0xffffffff:08X}_0x{a.lo:08X}_"
            else:
                self.dll.D3DKMTCloseAdapter(ctypes.byref(W.UINT(a.h)))
    def ask(self,h,t,b):
        q=Query(h,t,ctypes.addressof(b),ctypes.sizeof(b))
        return self.dll.D3DKMTQueryAdapterInfo(ctypes.byref(q))==0
    def temp(self,h=None):
        p=Perf()
        h=h or self.h
        if h and self.ask(h,62,p) and p.temp:
            return round(p.temp/10)
        return None
    def load(self,items):
        """Busiest engine, which is what Task Manager shows"""
        if not self.h:
            return None
        sums={}
        for n,v in items:
            if self.luid in n:
                k=n.split(self.luid)[1]
                sums[k]=sums.get(k,0)+v
        return min(max(sums.values(),default=0),100)
    def close(self):
        if self.h:
            self.dll.D3DKMTCloseAdapter(ctypes.byref(W.UINT(self.h)))
        self.h=None

def nic(ps):
    st=ps.net_if_stats()
    for kind in ("Wi-Fi","Ethernet"):
        for n in st:
            if n.startswith(kind) and st[n].isup:
                return n,kind
    return None,"Wi-Fi"

def sample(ps):
    """Runs until nobody has polled for 40s"""
    global data
    c,g=Counters(),Gpu()
    hist={}
    for k in KEYS:
        hist[k]=[]
    net,at,i=None,0,0
    due=time.monotonic()
    try:
        while time.monotonic()-last<40:
            due+=1
            now=time.monotonic()
            if due<now:
                due=now
            time.sleep(due-now)
            c.read()
            v={}
            u=c.one("cpu")
            v["cpu"]=None if u is None else min(u,100)
            m=ps.virtual_memory()
            v["mem"]=m.percent
            v["disk"]=None
            for n,idle in c.all("idle"):
                if " C:" in n:
                    v["disk"]=min(max(100-idle,0),100)
            if i%10==0:
                name,kind=nic(ps)
            io=ps.net_io_counters(pernic=True).get(name)
            t=time.monotonic()
            v["rx"]=v["tx"]=None
            if io and net and net[0]==name:
                # A reconnect can reset the totals
                v["rx"]=max(io.bytes_recv-net[1],0)*8/(t-at)
                v["tx"]=max(io.bytes_sent-net[2],0)*8/(t-at)
            net=(name,io.bytes_recv,io.bytes_sent) if io else None
            at=t
            temp=g.temp()
            if temp is None and i%30==29:
                # The handle dies if the driver restarts
                g.close()
                g=Gpu()
            v["gpu"]=g.load(c.all("gpu"))
            for k in KEYS:
                hist[k].append(None if v[k] is None else round(v[k],1))
                del hist[k][:-60]
            perf,base=c.one("perf"),c.one("base")
            d=dict(hist)
            d["ghz"]=round(perf*base/100000,2) if perf and base else None
            d["used"]=round((m.total-m.available)/2**30,1)
            d["total"]=round(m.total/2**30,1)
            d["net"]=kind
            d["temp"]=temp
            data=json.dumps(d).encode()
            i+=1
    finally:
        c.close()
        g.close()
        data=b"{}"

def poll():
    global last
    last=time.monotonic()
    on.set()

def run():
    import psutil
    while True:
        on.wait()
        on.clear()
        try:
            sample(psutil)
        except Exception as e:
            print("pc stats failed:",e)
            time.sleep(10)
