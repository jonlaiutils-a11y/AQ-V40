import baostock as bs, json, pathlib, datetime, subprocess, math, os
from zoneinfo import ZoneInfo
P=pathlib.Path('public/data'); P.mkdir(parents=True,exist_ok=True)
Q=pathlib.Path('aq-checkpoint'); Q.mkdir(exist_ok=True)
def query(r):
 if r.error_code!='0': raise RuntimeError(r.error_msg)
 a=[]
 while r.next(): a.append(r.get_row_data())
 if r.error_code!='0': raise RuntimeError(r.error_msg)
 return a
def write(p,x):
 t=p.with_suffix('.tmp'); t.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))); t.replace(p)
def git(*args): subprocess.run(['git',*args],check=True)
def commit(path,msg):
 git('add','-A',str(path))
 if subprocess.run(['git','diff','--cached','--quiet']).returncode==1:
  git('commit','-m',msg); git('push')
def valid(b,day):
 return len(b)>=60 and b[-1]['date']==day and all(x['date']<=day and all(math.isfinite(x[k]) for k in ('o','h','l','c','v')) and 0<x['l']<=min(x['o'],x['c'])<=max(x['o'],x['c'])<=x['h'] and x['v']>=0 for x in b) and all(a['date']<z['date'] for a,z in zip(b,b[1:]))
def fetch(c,start,day):
 a=query(bs.query_history_k_data_plus(c,'date,open,high,low,close,volume,tradestatus',start_date=start,end_date=day,frequency='d',adjustflag='2'))
 return [dict(date=d,o=float(o),h=float(h),l=float(l),c=float(cl),v=float(v)) for d,o,h,l,cl,v,s in a if s=='1' and all((o,h,l,cl,v))]
def main():
 today=datetime.datetime.now(ZoneInfo('Asia/Shanghai')).date(); start=str(today-datetime.timedelta(days=420))
 cal=query(bs.query_trade_dates(start_date=str(today-datetime.timedelta(days=30)),end_date=str(today)))
 dates=[x[0] for x in cal if x[1]=='1' and x[0]<str(today)]
 if not dates: raise RuntimeError('no completed session')
 day=dates[-1]; print('target',day,flush=True)
 universe=query(bs.query_all_stock(day=day))
 stocks=sorted({(c,n) for c,s,n in universe if s=='1' and c.split('.')[1].startswith(('000','001','002','003','300','301','600','601','603','605','688','689')) and not n.startswith(('退','PT'))})
 if len(stocks)<1000: raise RuntimeError('universe incomplete')
 old={}
 for f in P.glob('batch-*.json'):
  for x in json.loads(f.read_text()): old[x['code']]=x
 # Only reuse same-day validated rows; full refresh on a new day preserves qfq consistency.
 done={}
 for f in Q.glob('*.json'):
  if not f.name.startswith(day+'-'): f.unlink(); continue
  for x in json.loads(f.read_text()):
   if valid(x['bars'],day): done[x['code']]=x
 rows=[]; failures=[]
 for offset in range(0,len(stocks),500):
  block=[]
  for c,n in stocks[offset:offset+500]:
   code=c.split('.')[1]; prev=done.get(code) or old.get(code)
   try:
    bars=prev['bars'] if prev and prev.get('adjustment')=='qfq' and valid(prev['bars'],day) else fetch(c,start,day)[-250:]
    if not valid(bars,day): raise ValueError('stale or insufficient')
    block.append(dict(code=code,name=n,bars=bars,adjustment='qfq',historySource='BaoStock'))
   except Exception as e: failures.append(dict(code=code,error=str(e))); print(code,str(e),flush=True)
   if (len(block)+len(failures))%100==0: print('progress',offset,len(block),len(failures),flush=True)
  rows.extend(block); write(Q/f'{day}-{offset}.json',block)
  commit(Q,f'AQ checkpoint {day} {offset+len(stocks[offset:offset+500])} [skip ci]')
  print('saved',len(rows),len(failures),flush=True)
 if len(rows)<1000 or len(rows)/len(stocks)<.8: raise RuntimeError('coverage below 80%; previous snapshot retained')
 for f in P.glob('batch-*.json'): f.unlink()
 for i in range(0,len(rows),100): write(P/f'batch-{i//100}.json',rows[i:i+100])
 write(P/'failures.json',failures)
 write(P/'manifest.json',dict(date=day,count=len(rows),universe=len(stocks),failed=len(failures),batches=(len(rows)+99)//100,source='BaoStock qfq'))
 commit(P,'Update AQ historical snapshot '+day)
if __name__=='__main__':
 login=bs.login()
 if login.error_code!='0': raise RuntimeError(login.error_msg)
 try: main()
 finally: bs.logout()
