"""Rebuild analytics with python insights.py SOURCE.zip (requires openpyxl).
Run from the project root. The original benchmark is 28 Sep to 22 Nov 2026.
Only grouped metrics are embedded. No transaction or customer IDs are exported.
"""
import base64, io, json, re
from pathlib import Path
from datetime import date,timedelta
from statistics import mean
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font
from analysis import db,cities,answers

start=date(2026,9,28)
db.executescript("""
CREATE TABLE visits AS SELECT *,cast((julianday(date(ist))-julianday('2026-09-28'))/7 AS int) wk,
cast(strftime('%H',ist) as int) hr FROM post WHERE period='Night';
CREATE INDEX visits_city ON visits(city,wk);
""")
book=Workbook()
book.remove(book.active)
def sheet(name,columns):
    s=book.create_sheet(name)
    s.append(columns.split('|'))
    return s
weekly=sheet('Weekly','Scope|Week starting IST|Orders|Net GMV INR|Contribution INR|On time %|First night buyers|Returned next week|Retention %')
hourly=sheet('Hourly','Scope|Week starting IST|Hour IST|Orders|Contribution INR|INR per order')
fc=sheet('Forecast','Scope|Week starting IST|Contribution estimate INR|Rolling MAE INR|Model')
qa=sheet('12 answers','Question|Fields|Result|SQLite query')
for title,sql,fields,rows in answers:
    qa.append([title,', '.join(fields),' / '.join(' | '.join(map(str,row)) for row in rows),sql])
def predict(y):
    # Shrink the linear slope to reduce sensitivity to eight noisy observations.
    mid=(len(y)-1)/2
    slope=sum((i-mid)*v for i,v in enumerate(y))/(sum((i-mid)**2 for i in range(len(y)))+12)
    return [mean(y[-3:]),mean(y)+slope*(len(y)-mid)]
def forecast(y):
    # Select on weeks 4–6, reserve 7–8 for out-of-sample evaluation.
    def err(m,idx):
        return mean(abs(predict(y[:i])[m]-y[i]) for i in idx)
    m=min(range(2),key=lambda k:err(k,range(3,6)))
    return [round(predict(y)[m],2),round(err(m,range(6,8)),2),['3-week average','Regularized trend'][m]]
out={}
for scope in ['All cities']+[c for c,p,*_ in cities if p=='Night']:
    mask="(?='All cities' OR city=?)"
    args=(scope,scope)
    bill=sum(r[4] for r in cities if r[1]=='Night' and scope in ['All cities',r[0]])/8
    rows=db.execute(f"""SELECT wk,count(*),sum(gmv-refund),sum(variable),avg(ontime)*100
        FROM visits WHERE {mask} GROUP BY wk ORDER BY wk""",args).fetchall()
    cohorts=dict((i,[n,r if i<7 else None]) for i,n,r in db.execute(f"""
        WITH buyers AS (SELECT DISTINCT customer_id,wk FROM visits WHERE {mask}),
        firsts AS (SELECT customer_id,min(wk) first FROM buyers GROUP BY customer_id)
        SELECT first,count(*),count(b.wk) FROM firsts f LEFT JOIN buyers b
        ON f.customer_id=b.customer_id AND b.wk=f.first+1 GROUP BY first""",args))
    hours={(i,h):(n,v) for i,h,n,v in db.execute(f"""SELECT wk,hr,count(*),sum(variable)
        FROM visits WHERE {mask} GROUP BY wk,hr""",args)}
    w=[]
    for i,n,g,v,t in rows:
        day=str(start+timedelta(weeks=i))
        new,ret=cohorts.get(i,[0,None])
        rec=[day,n,round(g,2),round(v-bill,2),round(t,2),new,ret,round(100*ret/new,2) if new and ret!=None else None]
        weekly.append([scope,*rec])
        heat=[]
        for h in range(4):
            q,x=hours.get((i,h),(0,0))
            # Equal fixed-cost allocation by open hour is an exploratory assumption.
            val=round((x-bill/4)/q,2) if q else None
            heat.append([q,val])
            hourly.append([scope,day,h,q,round(x-bill/4,2),val])
        w.append([*rec,heat])
    assert len(w)==8 and sum(x[1] for x in w)==sum(r[2] for r in cities if r[1]=='Night' and scope in ['All cities',r[0]])
    assert abs(sum(x[3] for x in w)-sum(r[3]-r[4] for r in cities if r[1]=='Night' and scope in ['All cities',r[0]]))<.1
    est=forecast([x[3] for x in w])
    fc.append([scope,'2026-11-23',*est])
    out[scope]=dict(w=w,fc=est,bill=bill)
    print(scope,est,sum(x[5] for x in w),sum(x[6] or 0 for x in w))
# Retrieve three closest historical city-weeks to each scope's last week.
# Normalize by fixed cost so the all-city view is comparable with individual cities.
def features(s,row):
    return [row[1]*2300/s['bill'],(row[3]+s['bill'])/row[1],row[4]]
examples=[(c,i,features(s,r),r[3]/s['bill']) for c,s in out.items() if c!='All cities' for i,r in enumerate(s['w'][:-1])]
for scope,s in out.items():
    query=features(s,s['w'][-1])
    def distance(item):
        return sum(((a-b)/scale)**2 for a,b,scale in zip(query,item[2],[10,5,5]))
    peers=sorted(examples,key=distance)[:3]
    s['peers']=[[c,i+1,round(100*(1+ratio),1)] for c,i,x,ratio in peers]
for ws in book:
    ws.freeze_panes='B2'
    ws.auto_filter.ref=ws.dimensions
    for cell in ws[1]:
        cell.fill=PatternFill('solid',fgColor='133656')
        cell.font=Font(color='FFFFFF',bold=True)
        ws.column_dimensions[cell.column_letter].width=45 if ws==qa else 24
buf=io.BytesIO()
book.save(buf)
payload=json.dumps(dict(scopes=out,xlsx=base64.b64encode(buf.getvalue()).decode()),separators=(',',':'))
p=Path('index.html')
source=p.read_text(encoding='utf8')
source,n=re.subn(r'const insights=.*?;//snapshot-end',lambda _: 'const insights='+payload+';//snapshot-end',source)
assert n==1
p.write_text(source,encoding='utf8')
