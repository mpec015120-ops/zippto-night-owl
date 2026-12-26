from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Zippto | Night Owl", layout="wide")
st.download_button("Download CFO memo and report", Path("report.pdf").read_bytes(), "report.pdf")
html = Path("index.html").read_text(encoding="utf8")
html = html.replace('<script src="results.js"></script>', '<script>'+Path("results.js").read_text()+'</script>')
html = html.replace('<a href="report.pdf">CFO memo + report ↗</a>', '')
components.html(html, height=900, scrolling=True)
