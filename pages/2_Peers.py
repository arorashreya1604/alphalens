import pandas as pd
import streamlit as st

from charts import ranked, show
from companies import load_companies, pick_company, similar_companies
from valuation import compare, peer_values

st.set_page_config(page_title="Peers", layout="wide")
st.title("Peer comparison")
st.caption("Latest price against the last full year's results")

name, symbol = pick_company()
st.header(name)
names = load_companies()
try:
    suggested = similar_companies(symbol)
except Exception as error:
    st.warning(f"Could not suggest peers: {error}")
    suggested = []
chosen = st.multiselect("Compare with (type to add your own)", [s for s in names if s != symbol],
                        default=[s for s in suggested if s in names], key=f"peers-{symbol}",
                        format_func=lambda s: names[s])

with st.spinner("Loading peers"):
    table, inputs = compare([symbol] + chosen)
missing = [names[s] for s in [symbol] + chosen if s not in inputs]
if missing:
    st.warning("Left out because Yahoo is missing data: " + ", ".join(missing))
if symbol not in inputs or len(inputs) < 4:
    st.error("Choose at least three peers that have data.")
    st.stop()

shown = table.rename(index=names)
st.dataframe(shown.style.format({
    "Market cap": "₹{:,.0f} cr", "EV/EBITDA": "{:.1f}x", "P/E": "{:.1f}x",
    "EBITDA margin": "{:.1%}", "Net margin": "{:.1%}"}, na_rep="–"))

median, implied = peer_values(symbol, table, inputs)
price = inputs[symbol][0]
st.subheader("Value at its peers' median multiples")
columns = st.columns(3)
columns[0].metric("Market price", f"₹{price:,.0f}")
for column, (method, value) in zip(columns[1:], implied.items()):
    column.metric(f"At {median[method]:.1f}x {method}", f"₹{value:,.0f}", f"{value / price - 1:.1%}")
if not implied:
    st.info("No usable multiples. This happens when a company or its peers make losses.")

numbers = shown.drop(columns="Year end").astype(float)
left, right = st.columns(2)
for column, method, note in [
        (left, "P/E", "What buyers pay for each ₹1 of yearly profit."),
        (right, "EV/EBITDA", "The whole business compared with profit before interest, tax and depreciation.")]:
    if pd.notna(numbers.loc[name, method]) and pd.notna(median[method]):
        gap = numbers.loc[name, method] / median[method] - 1
        with column:
            show(ranked(numbers[method], name, median[method]),
                 f"{method}: {abs(gap):.0%} {'above' if gap > 0 else 'below'} the peer median", note)
show(ranked(numbers["Net margin"] * 100, name, median["Net margin"] * 100, "%"),
     "Net margin: profit kept from every ₹100 of sales",
     "Compare with the charts above. A better margin can justify a higher multiple.")
