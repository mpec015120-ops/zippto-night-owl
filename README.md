# Zippto Night Owl | Can midnight pay for itself?

Open index.html or use Streamlit Community Cloud with app.py on main. No secrets or raw data needed. GitHub Pages can serve index.html from the main branch root. Use the Streamlit link for the competition and report.pdf for the report.

## Reproduce

From the repository directory run python analysis.py path/to/1797833337810-zippto_night_owl_v1.1.zip using Python 3.12. SQLite is built in. The program reads the original CSV and JSON files, runs queries.sql and regenerates results.js. Keep the input ZIP outside the public repository. Run python -m pip install -r requirements.txt then python -m streamlit run app.py for local hosting.

## Walkthrough

1. Read queries.sql from top to bottom. Order ID is the key. Prefer app over legacy when both exist. Use stores for city and add 330 minutes only to Z timestamps. Exclude tests and use delivered rows. Link negative refund IDs after stripping -R.
2. Net GMV subtracts refunds. The specified revenue formula uses 22% of discounted GMV plus fees. The ledger stacks costs below orders with NULL IDs so count(order_id) counts only deliveries. Every enabled store incurs 56 nights of cost.
3. The experiment starts with all assignments. Moving the night condition to WHERE would drop non-buyers. Lift is the relative difference in orders per user, not customer retention.
4. The dashboard filters city metrics. SQL and experiment sections stay at network scope. Modelled break-even divides fixed cost by average variable contribution plus additional fee, rounding up. Demand could fall if fees rise.
5. Validate All cities against Q6. Select Hyderabad for Q7. Slide to ₹22 across all cities to see the model turn positive. Review the full SQL before presenting.

AI-assisted implementation. Review and adapt before attesting to independent work.

## Round 2 evaluation

Start on KPI explorer. All six metrics respond to city, time band, week and assignment. To drill into a row, set its value in the corresponding filter. Repeat counts buyers with 2+ deliveries inside the entire selected slice. The original CFO dashboard uses separate controls. Open CFO & Ask the data, then AI & trends and AI analyst for local question matching. Reports & SQL holds the answer table and the one-page memo starts report.pdf.

Run `python evaluate.py path/to/zippto.zip` from the repository with Python 3.12, pandas and numpy. This also runs analysis.py and creates metrics.dat, a compressed JSON file with aggregate cells, diagnostics and forecasts. It contains no customer records. The underlying cleaned SQL views and calendar-cost ledger are in queries.sql. See report.pdf pages 2–7 for decisions, limitations, confidence intervals and AI disclosure.

For the original night replay use `python snapshot.py path/to/zippto.zip`. For the eight-week views and embedded workbook install openpyxl and run `python insights.py path/to/zippto.zip`. Then run `python executive.py path/to/zippto.zip` for the city reports. These scripts target the supplied 16-week benchmark. The four-week demand baseline is distinct from the one-week contribution estimate.

Verification examples: all nights have 29,343 deliveries, 85.72% repeat and −₹21.52 contribution per order. Mumbai / 04–08 / week 4 / free_delivery gives 86 orders. The assignment table includes all 42,000 customers. Do not remove zero-order customers in the experiment.
