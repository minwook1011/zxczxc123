import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache'))
import urllib.request,json,glob,ast,os,concurrent.futures as cf
H={'User-Agent':'Mozilla/5.0'}
def old(sym):
    t=urllib.request.urlopen(urllib.request.Request(f'https://fchart.stock.naver.com/siseJson.nhn?symbol={sym}&requestType=1&startTime=20060101&endTime=20140925&timeframe=day',headers=H),timeout=60).read().decode('utf-8','replace')
    rows=ast.literal_eval(t.strip())[1:]
    return [[r[0],float(r[1]),float(r[2]),float(r[3]),float(r[4]),int(r[5])] for r in rows if r[4]]
def one(p):
    sym=os.path.basename(p)[:-5]; j=json.load(open(p))
    px=j if isinstance(j,list) else j['px']
    if px and px[0][0]<'20140101': return
    try: o=old(sym)
    except Exception as e: print('fail',sym,e); return
    o=[r for r in o if r[0]<px[0][0]] if px else o
    px=o+px
    if isinstance(j,list): json.dump(px,open(p,'w'))
    else: j['px']=px; json.dump(j,open(p,'w'))
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(one,glob.glob('px/*.json')))
print(json.load(open('px/KOSDAQ.json'))[0])
