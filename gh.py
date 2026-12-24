"""Public GitHub activity, no token. Two requests every 15 minutes.
Read the latest JSON from data. A failed request keeps the last good data.
"""
import json,re,time
from urllib.error import HTTPError
from urllib.request import Request,urlopen
EVERY=900
data=b"{}"

def get(u):
    with urlopen(Request(u,headers={"User-Agent":"nest-hub-dashboard"}),timeout=20) as r:
        return r.read().decode("utf-8")

def year(user):
    s=get(f"https://github.com/users/{user}/contributions")
    days=[]
    for m in re.finditer(r"<td[^>]*data-date[^>]*>",s):
        d=re.search(r'data-date="([\d-]+)"',m[0])
        l=re.search(r'data-level="(\d)"',m[0])
        days.append((d[1],int(l[1])))
    n=re.search(r"([\d,]+)\s+contributions?\s+in the last year",s)
    if len(days)<300 or not n:
        raise ValueError("contributions page has changed")
    days.sort()
    cur=best=0
    lv=""
    for i,(d,l) in enumerate(days):
        lv+=str(l)
        if l:
            cur+=1
        elif i<len(days)-1: # today can still be added to
            cur=0
        best=max(best,cur)
    return {"total":int(n[1].replace(",","")),"cur":cur,"best":best,"from":days[0][0],"days":lv}

def commits(user):
    s=get(f"https://api.github.com/search/commits?q=author:{user}&sort=author-date&order=desc&per_page=3")
    out=[]
    for c in json.loads(s)["items"]:
        r=c["repository"]["full_name"]
        if r.lower().startswith(user.lower()+"/"):
            r=r[len(user)+1:]
        out.append({"repo":r,"msg":c["commit"]["message"].split("\n")[0][:100],"at":c["commit"]["author"]["date"]})
    return {"commits":out}

def limit(e):
    """Seconds GitHub wants us to wait, 0 if it isn't a rate limit"""
    if not isinstance(e,HTTPError) or e.code not in (403,429):
        return 0
    s=e.headers.get("Retry-After","")
    if s.isdigit():
        return int(s)
    s=e.headers.get("X-RateLimit-Reset","")
    if e.headers.get("X-RateLimit-Remaining")=="0" and s.isdigit():
        return int(s)-time.time()
    return EVERY

def run(user):
    global data
    d={}
    bad=0
    while True:
        ok=True
        wait=0
        for f in (year,commits):
            try:
                d.update(f(user))
            except Exception as e:
                print("github failed:",e)
                ok=False
                wait=max(wait,limit(e))
        if ok:
            d["at"]=time.time()
        data=json.dumps(d).encode()
        bad=0 if ok else bad+1
        # After a failure try again in 1, 2, 4, 8 then every 15 min
        t=EVERY if ok else min(30*2**min(bad,6),EVERY)
        time.sleep(max(t,wait))
