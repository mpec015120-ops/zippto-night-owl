"""Run python snapshot.py dataset.zip beside analysis.py. Publish only monitor.json."""
import json
from pathlib import Path
from analysis import db

# One row per city per five-minute bin. No customer or order IDs are exported.
day = db.execute("select max(date(ist)) from post where period='Night'").fetchone()[0]
bins = db.execute("""
select city, (strftime('%H',ist)*60+strftime('%M',ist))/5 slot,
       count(*),round(sum(gmv-refund),2),sum(ontime),round(sum(variable),4)
from post where period='Night' and date(ist)=?
group by city,slot order by slot,city
""",(day,)).fetchall()
fixed = dict(db.execute("""select city,sum(fixed) from stores cross join costs
                           where night_enabled='True' group by city"""))
snapshot = dict(date=day, slots=48, fixed=fixed, bins=bins)
Path('monitor.json').write_text(json.dumps(snapshot,separators=(',',':')))
print(day, sum(row[2] for row in bins), 'night deliveries')
