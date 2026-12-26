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

@st.fragment
def downloads():
    # This selector only changes the CSV. Fragment reruns preserve the dashboard.
    pdf, excel, scope, export = st.columns([1.2, 1.1, 1.25, 1], vertical_alignment="center")
    pdf.download_button("CFO memo + PDF", Path("report.pdf").read_bytes(),
                        "report.pdf", "application/pdf", on_click="ignore")
    excel.download_button("Excel · all cities", workbook, "Zippto.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          on_click="ignore")
    market = scope.selectbox("CSV scope", list(payload["scopes"]), label_visibility="visible")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Scope", "Week IST", "Night orders", "Net GMV INR", "Contribution INR",
                     "On time %", "New buyers", "Next week returns", "Retention %"])
    for week in payload["scopes"][market]["w"]:
        writer.writerow([market, *week[:8]])
    export.download_button("Weekly CSV", buf.getvalue(), f"Zippto-{market}.csv",
                           "text/csv", on_click="ignore")

downloads()
html = html.replace('<script src="results.js"></script>',
                    '<script>' + Path("results.js").read_text(encoding="utf8") + '</script>')
html = html.replace('<a href="report.pdf">CFO memo + report ↗</a>', '')
html = html.replace("</style>", "#csv,#xlsx{display:none}</style>")
components.html(html, height=900, scrolling=True)
