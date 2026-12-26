"""Run from the repository: python evaluate.py SOURCE.zip
Offline build requires pandas and numpy. Reuses the SQLite cleaning in analysis.py.
Outputs aggregate slices for the Streamlit app plus a statistical readout.
"""
from analysis import db,answers,archive
import pandas as pd, numpy as np, json,math,base64,zlib
from pathlib import Path
a=pd.read_csv(archive.open('experiment_assignment.csv')).set_index('customer_id')
a=a.join(pd.read_csv(archive.open('customers.csv')).set_index('customer_id'))
assert a.index.is_unique and len(a)==42000 and not a.isna().any().any()
free=(a.experiment_group=='free_delivery').to_numpy()
df=pd.read_sql_query("""select p.*,a.experiment_group arm, date(ist) dt,
1+cast((julianday(date(ist))-julianday('2026-09-28'))/7 as int) wk,
cast(strftime('%H',ist) as int) h from post p join experiment_assignment a using(customer_id)""",db)
assert len(df)==173726
df['fixed']=0.
night=df.period=='Night'
sizes=df[night].groupby(['store_id','dt']).order_id.transform('size')
df.loc[night,'fixed']=2300/sizes
# Enumerate every enabled store-night. This version has no empty cells.
grid=pd.MultiIndex.from_product([[r[0] for r in db.execute("select store_id from stores where night_enabled='True'")],pd.date_range('2026-09-28',periods=56).strftime('%Y-%m-%d')])
missing=grid.difference(df[night].groupby(['store_id','dt']).size().index)
assert len(missing)==0, 'Allocate empty cells from the calendar ledger before producing narrower slices'
assert abs(df.fixed.sum()-2060800)<.01
df['cm']=df.variable-df.fixed
df['goods']=.22*(df.gmv-df.discount)
df['rider']=df.goods+df.fee-7-df.variable
pre=pd.read_sql_query("select customer_id,count(*) n,sum(gmv) g from clean where ist<'2026-09-28' group by customer_id",db).set_index('customer_id').reindex(a.index,fill_value=0)
def metric(x,y=None,scale=1):
    # Customer-clustered delta method for ratios of totals. For user means y=1.
    x=np.asarray(x,float)*scale
    y=np.ones_like(x) if y is None else np.asarray(y,float)
    means=[];var=0
    for mask in [~free,free]:
        xx,yy=x[mask],y[mask]
        m=xx.sum()/yy.sum()
        means.append(m)
        var+=np.var((xx-m*yy)/yy.mean(),ddof=1)/len(xx)
    d=means[1]-means[0];se=math.sqrt(var)
    return [*means,d,d-1.96*se,d+1.96*se,math.erfc(abs(d/se)/math.sqrt(2)) if se else 1.]
def byuser(frame):
    return frame.groupby('customer_id').agg(n=('order_id','size'),v=('variable','sum'),g=('gmv','sum'),cm=('cm','sum')).reindex(a.index,fill_value=0)
N=byuser(df[night]);D=byuser(df[~night])
balance={'Pre orders / user':metric(pre.n),'Pre GMV / user':metric(pre.g)}
for city in sorted(a.city.unique()):balance[city+' %']=metric(a.city==city,scale=100)
effects={'Conversion %':metric(N.n>0,scale=100),'Orders / assigned':metric(N.n),'Orders / buyer':metric(N.n,N.n>0),'AOV ₹':metric(N.g,N.n),'Variable ₹ / user':metric(N.v),'Full CM ₹ / order':metric(N.cm,N.n),'All-hours variable ₹ / user':metric(N.v+D.v),'Day orders / user':metric(D.n)}
weeks=[byuser(df[night & (df.wk==i)]).n for i in range(1,9)]
weekly=[metric(x) for x in weeks]
novel=metric((sum(weeks[4:])-sum(weeks[:4]))/4)
cohort=[[int(m.sum()),pre.n[m].mean(),D.n[m].mean(),(D.n[m]-pre.n[m]).mean()] for m in [N.n>0,N.n==0]]
print('balance',balance,'effects',effects,'weekly',weekly,'novel',novel,'cohort',cohort)
# Fixed two-week moving average, recursively extended. Compare to last-week persistence.
vol=df[night].groupby('wk').size().tolist()
def predict(hist,k):
    y=hist[:]
    for _ in range(4):y.append(sum(y[-k:])/k)
    return y[-4:]
mae=[np.mean([abs(predict(vol[:i],k)[0]-vol[i]) for i in range(2,8)]) for k in (1,2)]
forecast=predict(vol,1)
print('volume',vol,forecast,mae)
cube={}
for city,c in [('All',df),*df.groupby('city')]:
 for band,b in [('All',c),*c.groupby('period'),*[(f'{h:02d}–{h+4:02d}',c[c.h.between(h,h+3)]) for h in range(4,24,4)]]:
  for wk,w in [('All',b),*b.groupby('wk')]:
   for arm,g in [('All',w),*w.groupby('arm')]:
    repeat=g.customer_id.value_counts()
    cube['|'.join(map(str,(city,band,wk,arm)))]=[len(g),round(g.gmv.sum(),2),round(g.cm.sum(),4),int((repeat>=2).sum()),len(repeat),int(g.ontime.sum()),round(g.refund.sum(),2)]
assert len(cube)==1080
assert cube['All|Night|All|All'][0]==29343
assert round(cube['All|Night|All|All'][2]/29343,2)==-21.52
assert round(100*cube['All|Night|All|All'][3]/cube['All|Night|All|All'][4],2)==85.72
economics=df.groupby(['city','period']).agg(n=('order_id','size'),gmv=('gmv','mean'),discount=('discount','mean'),goods=('goods','mean'),fee=('fee','mean'),rider=('rider','mean'),fixed=('fixed','mean'),cm=('cm','mean')).reset_index().values.tolist()
print('economics',economics)
raw=json.dumps(dict(cube=cube,effects=effects,weekly=weekly,novel=novel,forecast=forecast,vol=vol,mae=mae,cohort=cohort,balance=balance,economics=economics),separators=(',',':'))
Path('metrics.dat').write_text(base64.b64encode(zlib.compress(raw.encode(),9)).decode())
