import os,json,pathlib,datetime
import tushare as ts
p=ts.pro_api(os.environ['TUSHARE_TOKEN'])
d=p.stock_basic(exchange='',list_status='L',fields='ts_code,industry')
rows={r.ts_code.split('.')[0]:r.industry for r in d.itertuples() if isinstance(r.industry,str) and r.industry.strip()}
if len(rows)<1000: raise RuntimeError('行业映射不足，拒绝覆盖')
f=pathlib.Path('public/data/industry.json');f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps({'source':'Tushare stock_basic industry','date':datetime.date.today().isoformat(),'rows':rows},ensure_ascii=False),encoding='utf-8')
