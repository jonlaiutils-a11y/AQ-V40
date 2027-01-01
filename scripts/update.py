import os,json,pathlib,datetime as dt,math,time,subprocess,urllib.request
from zoneinfo import ZoneInfo
P=pathlib.Path('public/data'); Q=pathlib.Path('aq-checkpoint/tushare'); P.mkdir(parents=True,exist_ok=True); Q.mkdir(parents=True,exist_ok=True)
TOKEN=os.environ.get('TUSHARE_TOKEN','').strip()
def api(name,params,fields):
 if not TOKEN: raise RuntimeError('缺少 TUSHARE_TOKEN，请配置有 daily、adj_factor、trade_cal、stock_basic 权限的账号')
 body=json.dumps(dict(api_name=name,token=TOKEN,params=params,fields=fields)).encode()
 with urllib.request.urlopen(urllib.request.Request('https://api.tushare.pro',data=body,headers={'Content-Type':'application/json'}),timeout=60) as r: x=json.load(r)
 if x.get('code')!=0: raise RuntimeError(name+' API rejected: '+str(x.get('msg','')).replace(TOKEN,'[redacted]'))
 d=x['data']; time.sleep(1.2); return [dict(zip(d['fields'],v)) for v in d['items']]
def write(p,x):
 t=p.with_suffix('.tmp'); t.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)); t.replace(p)
def git(*a): subprocess.run(['git',*a],check=True)
def commit(p,msg):
 git('add','-A',str(p)); r=subprocess.run(['git','diff','--cached','--quiet']).returncode
 if r==1: git('commit','-m',msg); git('push')
 elif r: raise RuntimeError('git diff failed')
def fetch_day(day):
 p=Q/(day+'.json')
 if p.exists(): return json.loads(p.read_text())
 rows=api('daily',{'trade_date':day},'ts_code,trade_date,open,high,low,close,vol')
 factors=api('adj_factor',{'trade_date':day},'ts_code,trade_date,adj_factor')
 if len(rows)<1000 or len(rows)>=6000 or len(factors)>=6000: raise RuntimeError('daily coverage or API row limit: '+day)
 f={x['ts_code']:float(x['adj_factor']) for x in factors if x['trade_date']==day and x['adj_factor'] is not None}
 out={}
 for x in rows:
  c=x['ts_code']; a=f.get(c,0)
  if x['trade_date']!=day or not math.isfinite(a) or a<=0: continue
  o,h,l,cl,v=(float(x[k]) for k in ('open','high','low','close','vol'))
  if all(map(math.isfinite,(o,h,l,cl,v))) and 0<l<=min(o,cl)<=max(o,cl)<=h and v>=0: out[c]=[o,h,l,cl,v*100,a]
 if len(out)<.95*len(rows): raise RuntimeError('adjustment coverage insufficient '+day)
 write(p,out); return out
def main():
 today=dt.datetime.now(ZoneInfo('Asia/Shanghai')).date(); fmt=lambda d:d.strftime('%Y%m%d')
 cal=api('trade_cal',{'exchange':'SSE','start_date':fmt(today-dt.timedelta(days=420)),'end_date':fmt(today)},'cal_date,is_open')
 days=sorted(x['cal_date'] for x in cal if int(x['is_open'])==1 and x['cal_date']<fmt(today))[-250:]
 if len(days)<60: raise RuntimeError('calendar incomplete')
 day=days[-1]; print('target',day)
 universe=api('stock_basic',{'exchange':'','list_status':'L'},'ts_code,name,list_date')
 prefixes=('000','001','002','003','300','301','600','601','603','605','688','689')
 stocks={x['ts_code']:x['name'] for x in universe if x['ts_code'].split('.')[0].startswith(prefixes) and x['list_date']<=day}
 if len(stocks)<1000: raise RuntimeError('universe incomplete')
 hist={c:[] for c in stocks}
 for i,d in enumerate(days):
  for c,a in fetch_day(d).items():
   if c in hist: hist[c].append((d,a))
  if (i+1)%10==0 or i+1==len(days): commit(Q,'AQ daily checkpoint '+d+' [skip ci]'); print('sessions',i+1,len(days),flush=True)
 rows=[]; failures=[]
 for c,seq in hist.items():
  if len(seq)<60 or seq[-1][0]!=day: failures.append(dict(code=c.split('.')[0],error='stale or insufficient')); continue
  base=seq[-1][1][5]; bars=[]
  for d,a in seq:
   o,h,l,cl,v,f=a; bars.append(dict(date=f'{d[:4]}-{d[4:6]}-{d[6:]}',o=o*f/base,h=h*f/base,l=l*f/base,c=cl*f/base,v=v))
  rows.append(dict(code=c.split('.')[0],name=stocks[c],bars=bars,adjustment='qfq',historySource='Tushare daily + adj_factor'))
 if len(rows)<1000 or len(rows)<.8*len(stocks): raise RuntimeError('coverage below 80%; previous snapshot retained')
 for p in P.glob('batch-*.json'): p.unlink()
 for i in range(0,len(rows),100): write(P/f'batch-{i//100}.json',rows[i:i+100])
 write(P/'failures.json',failures); write(P/'manifest.json',dict(date=rows[0]['bars'][-1]['date'],count=len(rows),universe=len(stocks),failed=len(failures),batches=(len(rows)+99)//100,source='Tushare qfq'))
 commit(P,'Update AQ historical snapshot '+day)
if __name__=='__main__': main()
