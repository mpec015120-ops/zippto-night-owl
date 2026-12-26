"""Rebuild the CFO module via python executive.py SOURCE.zip. Uses standard library only."""
from analysis import db, cities
from math import sqrt, erfc
from pathlib import Path
import base64,json,re

def sql(q,*params):
    return db.execute(q,params).fetchall()

# Night variable contribution is decomposed into the same terms as Q6.
daily=sql("""select date(ist),city,count(*),round(sum(gmv),2),round(sum(refund),2),
round(sum(discount),2),round(sum(fee),2),sum(rider_cost_per_order),sum(ontime)
from post join cost_rider_by_hour on strftime('%H',ist)*1=hour*1
where period='Night' group by 1,2 order by 1,2""")
stores=sql("""select s.city,s.store_id,s.night_enabled='True',
sum(period='Day'),round(sum(case when period='Day' then variable else 0 end),2),
sum(period='Night'),round(sum(case when period='Night' then variable else 0 end)
-case when night_enabled='True' then 56*fixed else 0 end,2)
from stores s cross join costs left join post p using(store_id)
group by s.store_id order by 7""")
assert len(stores)==28
assert abs(sum(r[6] for r in stores)-sum(r[3]-r[4] for r in cities if r[1]=='Night'))<.2
margin,pack,fixed=sql('select * from costs')[0]
audit=sql("""select (select count(*) from orders), count(*),sum(is_test='True'),
sum(is_test='False' and status='CANCELLED'),sum(is_test='False' and status='REFUNDED'),
sum(is_test='False' and status='DELIVERED') from unique_rows""")[0]
assert sum(audit[2:])==audit[1]
# Randomization unit = assigned customer. Include non-buyers. Estimate using
# independent sample variances and a large-sample two-sided normal interval.
users=sql("""with u as (select a.experiment_group arm,a.customer_id,
count(case when period='Night' then p.order_id end) n,
sum(case when period='Night' then variable else 0 end) v,coalesce(sum(variable),0) total
from experiment_assignment a left join post p using(customer_id)
group by a.experiment_group,a.customer_id)
select arm,count(*),avg(n),avg(v),avg(total),avg(n*n),avg(v*v),avg(total*total)
from u group by 1 order by 1""")
a,b=users
tests=[]
for j in (2,3,4):
    diff=b[j]-a[j]
    se=sqrt(sum((u[j+3]-u[j]**2)/(u[1]-1) for u in users))
    tests.append([a[j],b[j],diff,diff-1.96*se,diff+1.96*se,erfc(abs(diff/se)/sqrt(2))])
print('tests',tests,'audit',audit)
def pdf(lines):
    # PDF only uses ASCII, Helvetica and vector shapes.
    cmds=['0.05 0.12 0.21 rg 0 696 595 146 re f','0.04 0.67 0.57 rg 0 690 595 6 re f']
    for i,line in enumerate(lines):
        y=796 if i==0 else 742 if i==1 else 646-(i-2)*34
        size=25 if i==1 else 14 if i in (2,8,13) else 11
        color='1 1 1' if i<2 else '0.02 0.41 0.37' if size==14 else '0.08 0.17 0.27'
        cmds.append(f'{color} rg BT /F {size} Tf 43 {y} Td ({line}) Tj ET')
    content='\n'.join(cmds)
    obj=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',f'<< /Length {len(content)} >>\nstream\n{content}\nendstream']
    body='%PDF-1.4\n'
    offsets=[]
    for i,s in enumerate(obj,1):
        offsets.append(len(body))
        body+=f'{i} 0 obj\n{s}\nendobj\n'
    pos=len(body)
    body+='xref\n0 6\n0000000000 65535 f \n'+''.join(f'{x:010} 00000 n \n' for x in offsets)
    body+=f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n'
    return base64.b64encode(body.encode()).decode()
def action(cm):
    if cm>=0:return 'Keep coverage and check that contribution stays positive.'
    if cm>=-5:return 'Test a small fee with a randomized control group.'
    if cm>=-15:return 'Test basket minimums or fee changes before wider rollout.'
    return 'Pilot fewer overlapping stores and measure lost demand.'
profiles={}
for city in ['All cities']+sorted(set(r[0] for r in stores)):
    seg=sql("""with s as (select customer_id,count(*) n from post
    where period='Night' and (?='All cities' or city=?) group by customer_id)
    select sum(n=1),sum(n between 2 and 4),sum(n>=5) from s""",city,city)[0]
    selected=[r for r in cities if r[1]=='Night' and city in ['All cities',r[0]]]
    n,v,f,g,t,r=[sum(row[k] for row in selected) for k in range(2,8)]
    cm=(v-f)/n
    lines=['ZIPPTO    /    NIGHT OWL                                      28 SEP - 22 NOV 2026   |   IST',city+'   /   Night delivery',
    '01    Contribution after store costs',f'{n:,} deliveries    |    INR {g-r:,.2f} net GMV    |    {100*t/n:.2f}% on time',
    f'Before fixed costs     INR {v:,.2f}',f'Store operating cost     INR {f:,.2f} across 56 nights',
    f'Contribution     INR {v-f:,.2f}    |    INR {cm:.2f} per delivery',
    f'Cost coverage     {100*v/f:.1f}%    |    Refunded GMV     {100*r/g:.2f}%',
    '02    Night customer frequency',f'One order     {seg[0]:,} buyers',f'Two to four orders     {seg[1]:,} buyers',f'Five or more orders     {seg[2]:,} buyers',
    f'At least two orders     {100*(1-seg[0]/sum(seg)):.2f}% of observed night buyers',
    '03    Suggested test',action(cm),'Compare contribution and service quality against unchanged coverage.',
    'Network experiment: free delivery raised night orders per assigned user by 14.85%.',
    'All-hours contribution before fixed costs fell by INR 7.47 per assigned user.',
    'Method: 22% of discounted GMV plus fees, less rider, packaging and store costs.',
    'Night = 00:00 to 04:00 IST. Only cleaned deliveries enter these metrics.']
    profiles[city]=dict(seg=seg,pdf=pdf(lines),action=action(cm))
payload=dict(daily=daily,stores=stores,tests=tests,arms=[a[1],b[1]],audit=audit,profiles=profiles,margin=margin,pack=pack,fixed=fixed)
p=Path('index.html')
html,count=re.subn(r'const cfoData=.*?;//cfo-end',lambda _: 'const cfoData='+json.dumps(payload,separators=(',',':'))+';//cfo-end',p.read_text(encoding='utf8'))
assert count==1
p.write_text(html,encoding='utf8')
