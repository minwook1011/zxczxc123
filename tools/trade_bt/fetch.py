import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache'))
import urllib.request,re,json,os,sys,time,datetime as dt,concurrent.futures as cf
H={"User-Agent":"Mozilla/5.0","Referer":"https://m.stock.naver.com/"}
def get(u,raw=False):
    for i in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30).read(); return r if raw else json.loads(r)
        except Exception:
            time.sleep(1+i)
    return b"" if raw else []
def daily(sym,n=5000):
    t=get(f"https://fchart.stock.naver.com/sise.nhn?symbol={sym}&timeframe=day&count={n}&requestType=0",True).decode('euc-kr','replace')
    return [[m.group(1)]+[float(m.group(k)) for k in (2,3,4,5)]+[int(m.group(6))] for m in re.finditer(r'data="(\d{8})\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|(\d+)"',t)]
def flows(code,stop="20070101"):
    out={};bd=None
    for _ in range(90):
        rows=get(f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=60"+(f"&bizdate={bd}" if bd else ""))
        if not rows: break
        for r in rows:
            d=r.get('bizdate')
            if not d: continue
            def n(k):
                try: return float(str(r.get(k) or 0).replace(',','').replace('+',''))
                except: return 0.0
            out[d]=[n('foreignerPureBuyQuant'),n('organPureBuyQuant')]
        last=rows[-1].get('bizdate')
        if not last or last<stop: break
        bd=(dt.datetime.strptime(last,"%Y%m%d")-dt.timedelta(days=1)).strftime("%Y%m%d")
    return out
os.makedirs('px',exist_ok=True)
for s in ("KOSPI","KOSDAQ"):
    json.dump(daily(s,8000),open(f'px/{s}.json','w'))
th=json.load(open('themes.json',encoding='utf-8'))
codes=sorted({c for t in th.values() for c in t['codes']})
def one(c):
    p=f'px/{c}.json'
    if os.path.exists(p): return
    json.dump({'px':daily(c),'fl':flows(c)},open(p,'w'))
t0=time.time()
with cf.ThreadPoolExecutor(10) as ex:
    for k,_ in enumerate(ex.map(one,codes)):
        if k%25==0: print(k,round(time.time()-t0),flush=True)
print('done',round(time.time()-t0))
