import baostock as bs, json, pathlib, datetime, time, os
from concurrent.futures import ThreadPoolExecutor
P=pathlib.Path('public/data'); P.mkdir(exist_ok=True)
def query(r):
 if r.error_code!='0': raise RuntimeError(r.error_msg)
 a=[]
 while r.next(): a.append(r.get_row_data())
 if r.error_code!='0': raise RuntimeError(r.error_msg)
 return a
login=bs.login()
if login.error_code!='0': raise RuntimeError(login.error_msg)
today=datetime.date.today(); start=today-datetime.timedelta(days=420)
try:
 cal=query(bs.query_trade_dates(start_date=str(today-datetime.timedelta(days=30)),end_date=str(today)))
 dates=[x[0] for x in cal if x[1]=='1' and x[0]<str(today)]
 if not dates: raise RuntimeError('no completed session')
 day=dates[-1]
 universe=query(bs.query_all_stock(day=day))
 stocks=[(c,n) for c,s,n in universe if s=='1' and c.split('.')[1].startswith(('000','001','002','003','300','301','600','601','603','605','688','689')) and not n.startswith(('退','PT'))]
 if len(stocks)<1000: raise RuntimeError('universe incomplete')
 old={}
 for f in P.glob('batch-*.json'):
  for x in json.loads(f.read_text()): old[x['code']]=x
 rows=[]; failures=0
 for i,(c,n) in enumerate(stocks):
  code=c.split('.')[1]; prev=old.get(code)
  try:
   if prev and prev['bars'][-1]['date']==day: bars=prev['bars']
   else:
    a=query(bs.query_history_k_data_plus(c,'date,open,high,low,close,volume,tradestatus',start_date=str(start),end_date=day,frequency='d',adjustflag='2'))
    bars=[dict(date=d,o=float(o),h=float(h),l=float(l),c=float(cl),v=float(v)) for d,o,h,l,cl,v,s in a if s=='1' and all((o,h,l,cl,v))][-250:]
   if len(bars)<60 or bars[-1]['date']!=day: raise ValueError('stale or insufficient')
   rows.append(dict(code=code,name=n,bars=bars,adjustment='qfq',historySource='BaoStock'))
  except Exception as e: failures+=1; print(code,str(e),flush=True)
  if i%100==0: print(i,len(rows),failures,flush=True)
 if len(rows)<1000 or len(rows)/len(stocks)<.8: raise RuntimeError('coverage below 80%; previous snapshot retained')
 for f in P.glob('batch-*.json'): f.unlink()
 for i in range(0,len(rows),100): (P/f'batch-{i//100}.json').write_text(json.dumps(rows[i:i+100],ensure_ascii=False,separators=(',',':')))
 (P/'manifest.json').write_text(json.dumps(dict(date=day,count=len(rows),universe=len(stocks),failed=failures,batches=(len(rows)+99)//100,source='BaoStock qfq'),ensure_ascii=False))
finally: bs.logout()
