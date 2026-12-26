"""Community Cloud host. Native downloads keep files outside the nested iframe."""
import base64
import csv
import io
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Zippto | Night Owl", layout="wide")
html = Path("index.html").read_text(encoding="utf8")
payload = json.loads(html.split("const insights=", 1)[1].split(";//snapshot-end", 1)[0])
workbook = base64.b64decode(payload["xlsx"])

profiles = json.loads(html.split("const cfoData=", 1)[1].split(";//cfo-end", 1)[0])["profiles"]

@st.fragment
def downloads():
    # This selector only changes the CSV. Fragment reruns preserve the dashboard.
    pdf, excel, scope, export, city_pdf = st.columns([1.2, 1.1, 1.35, 1, 1.2], vertical_alignment="center")
    pdf.download_button("CFO memo + PDF", Path("report.pdf").read_bytes(),
                        "report.pdf", "application/pdf", on_click="ignore")
    excel.download_button("Excel · all cities", workbook, "Zippto.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          on_click="ignore")
    market = scope.selectbox("CSV & city PDF", list(payload["scopes"]), label_visibility="visible")
    city_pdf.download_button("City PDF · 8 weeks", base64.b64decode(profiles[market]["pdf"]),
                             f"Zippto-{market}.pdf", "application/pdf", on_click="ignore")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Scope", "Week IST", "Night orders", "Net GMV INR", "Contribution INR",
                     "On time %", "New buyers", "Next week returns", "Retention %"])
    for week in payload["scopes"][market]["w"]:
        writer.writerow([market, *week[:8]])
    export.download_button("Weekly CSV", buf.getvalue(), f"Zippto-{market}.csv",
                           "text/csv", on_click="ignore")

# The public app uses aggregated cells only. Rebuild via evaluate.py.
import zlib
import pandas as pd
stats = json.loads(zlib.decompress(base64.b64decode(Path('metrics.dat').read_bytes())))
st.title("Zippto  /  Night Owl")
st.caption("28 Sep – 22 Nov 2026  ·  Delivered orders  ·  IST  ·  Night 00:00–04:00")
explore,studio,experiment,demand,documents=st.tabs(["KPI explorer","CFO & Ask the data","Experiment","4-week demand","Reports & SQL"])
domains=[['All','Bengaluru','Gurugram','Hyderabad','Mumbai'],
         ['Night','Day','All','04–08','08–12','12–16','16–20','20–24'],
         ['All']+[str(i) for i in range(1,9)],['All','control','free_delivery']]
labels=['City','Hour band','Launch week','Experiment group']
def values(selected):
    n,g,m,r,b,t,f=stats['cube']['|'.join(selected)]
    return [n,g,g/n,m/n,100*r/b,100*t/n,b,r,m,g-f]
def format_row(v):
    return [f'{v[0]:,}',f'₹{v[1]:,.2f}',f'₹{v[2]:,.2f}',f'₹{v[3]:,.2f}',f'{v[4]:.2f}%',f'{v[5]:.2f}%']
def reset_filters():
    for i in range(4):
        st.session_state['filter'+str(i)]=domains[i][0]
@st.fragment
def kpis():
    cols=st.columns(4)
    selected=[cols[i].selectbox(label,domains[i],key='filter'+str(i)) for i,label in enumerate(labels)]
    from datetime import date,timedelta
    dates='All eight weeks'
    if selected[2]!='All':
        start=date(2026,9,28)+timedelta(weeks=int(selected[2])-1)
        dates=f'{start:%d %b} – {start+timedelta(days=6):%d %b}'
    st.caption(dates+' · Day covers 04:00–24:00. Intervals exclude the end time.')
    heads=['Orders','GMV','AOV','CM / order','Repeat rate','On time']
    v=values(selected)
    for i,(k,s) in enumerate(zip(heads,format_row(v))):
        if i%3==0: group=st.columns(3)
        group[i%3].metric(k,s,border=True)
    st.caption(f'{v[7]:,} of {v[6]:,} buyers ordered at least twice in this selection. Total contribution ₹{v[8]:,.2f} · Net GMV ₹{v[9]:,.2f}.')
    options=[i for i in range(4) if selected[i]=='All' or (i==1 and selected[i]=='Day')]
    if options:
        axis=st.radio('Drill down by',[labels[i] for i in options],horizontal=True)
        i=labels.index(axis)
        levels=domains[i][1:] if i!=1 else (domains[1][3:] if selected[i]=='Day' else ['Night']+domains[1][3:])
        rows=[]
        for level in levels:
            keys=selected.copy()
            keys[i]=level
            rows.append([level]+format_row(values(keys)))
        st.dataframe(pd.DataFrame(rows,columns=[axis]+heads),hide_index=True,use_container_width=True)
        st.caption('Choose a row value in the filters above to drill further. Repeat rates are recomputed for each slice.')
    else:
        st.info('Most detailed selection. Set a filter to All to compare groups.')
    st.button('Reset filters',on_click=reset_filters)
    with st.expander('Definitions and allocation'):
        st.write('GMV is gross. AOV is GMV divided by deliveries. On time includes the promised minute. Repeat counts buyers with two or more deliveries inside the selected slice. CM uses 22% of discounted GMV plus fees less rider, packaging and allocated store cost. Each enabled store-night shares ₹2,300 across its deliveries. All 896 slots have orders. The SQL ledger charges the calendar independently of volume.')
with explore:
    kpis()
def stat_table(rows):
    return pd.DataFrame([[name,*[f'{n:.4f}' for n in r[:3]],f'{r[3]:.4f} to {r[4]:.4f}',f'{r[5]:.4f}' if r[5]>=.001 else '<0.001'] for name,r in rows.items()],columns=['Outcome','Control','Free','Change','95% interval','p'])
with experiment:
    st.subheader('More orders, no clear conversion gain')
    st.write('All 42,000 assignments enter the comparison, including zero orders. Free minus control. Conversion change is in percentage points.')
    st.dataframe(stat_table(stats['effects']),hide_index=True,use_container_width=True)
    st.caption('Variable contribution excludes shared store costs. Full CM includes observed store-night allocations. User-level normal intervals use a ratio delta method for per-order and per-buyer outcomes. These comparisons are exploratory and unadjusted.')
    st.subheader('Did the initial lift last?')
    st.line_chart(pd.DataFrame([r[:2] for r in stats['weekly']],index=range(1,9),columns=['Control','Free']),x_label='Launch week',y_label='Night orders per assigned user')
    st.write('The free-minus-control gap narrowed by 0.0119 orders per assigned user per week from weeks 1–4 to 5–8 (95% interval −0.0159 to −0.0079). This is consistent with a novelty effect. No post-waiver window is available.')
    st.subheader('Randomisation checks')
    st.write('20,902 control and 21,098 free. A 50:50 allocation check gives p ≈ 0.34. No duplicate assignments.')
    st.dataframe(stat_table(stats['balance']),hide_index=True,use_container_width=True)
with demand:
    st.subheader('Night order forecast · four weeks after the sample')
    st.write('The last observed week performed better than a two-week average in six rolling one-step checks (79 vs 99 orders mean absolute error). Use it as a flat baseline with unchanged coverage and pricing.')
    st.table(pd.DataFrame({'Week starting':['23 Nov','30 Nov','07 Dec','14 Dec'],'Forecast orders':[int(x) for x in stats['forecast']]}))
    st.caption('2026 · 14,152 projected orders in total. One-step validation cannot establish four-week accuracy. The separate forecast in AI & trends estimates contribution, not volume.')
    st.subheader('Do night buyers also order more during the day?')
    st.table(pd.DataFrame(stats['cohort'],columns=['Users','Pre orders/user','Post day orders/user','Change'],index=['Night buyers','No night orders']).round(4))
    st.write('Only 0.002 more daytime orders per user over eight weeks. These self-selected groups differed before launch. This is descriptive, not a causal effect.')
with documents:
    st.subheader('CFO memo, complete report and exports')
    downloads()
    st.markdown('[Public report](https://mpec015120-ops.github.io/zippto-night-owl/report.pdf) · [SQL source](https://github.com/mpec015120-ops/zippto-night-owl/blob/main/queries.sql)')
    for title,query,fields,rows in json.loads(Path('results.js').read_text(encoding='utf8').split('=',1)[1].strip().rstrip(';'))['answers']:
        with st.expander(title):
            st.table(pd.DataFrame(rows,columns=fields))
            st.code(query,language='sql')

html = html.replace('<script src="results.js"></script>',
                    '<script>' + Path("results.js").read_text(encoding="utf8") + '</script>')
html = html.replace('<a href="report.pdf">CFO memo + report ↗</a>', '')
html = html.replace("</style>", "#csv,#xlsx,#cityPDF{display:none}</style>")
with studio:
    st.caption("For chat select AI & trends → AI analyst. This section has independent controls.")
    components.html(html, height=960, scrolling=True)
