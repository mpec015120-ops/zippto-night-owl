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
