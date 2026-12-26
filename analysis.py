"""Run with python analysis.py path/to/source.zip. Standard library only."""
import csv, io, json, sqlite3, sys, zipfile
from pathlib import Path

archive = zipfile.ZipFile(sys.argv[1])
db = sqlite3.connect(':memory:')
for name in ['orders','stores','experiment_assignment','cost_rider_by_hour']:
    with archive.open(name+'.csv') as file:
        reader = csv.reader(io.TextIOWrapper(file))
        fields = next(reader)
        db.execute(f"CREATE TABLE {name} ({','.join(fields)})")
        db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in fields)})",reader)
cost = json.loads(archive.read('cost_sheet.json'))
db.execute('create table costs(margin,pack,fixed)')
db.execute('insert into costs values(?,?,?)',(cost['gross_margin_on_goods'],cost['packaging_cost_per_order'],cost['night_store_cost_per_store_per_night_inr']))
setup,*queries = Path('queries.sql').read_text().split('-- Q')
db.executescript(setup)
answers = []
for q in queries:
    title, sql = q.strip().split('\n',1)
    result = db.execute(sql)
    rows = result.fetchall()
    print(title,rows)
    answers.append([title,sql,[c[0] for c in result.description],rows])
cities = db.execute("""select city,period,count(order_id),sum(variable),sum(fixed_cost),sum(gmv),sum(ontime),sum(refund) from ledger group by city,period""").fetchall()
print(db.execute("select count(*),min(ist),max(ist),sum(period='Night'),sum(refund>0) from post").fetchone())
assert sum(r[4] for r in cities)==56*2300*db.execute("select count(*) from stores where night_enabled='True'").fetchone()[0]
Path('results.js').write_text('const data = '+json.dumps(dict(answers=answers,cities=cities))+';')
