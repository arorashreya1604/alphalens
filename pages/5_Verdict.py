import pandas as pd
import streamlit as st

from charts import show, value_ranges as range_chart
from companies import load_companies, pick_company, similar_companies
from data import get_financials, get_prices, is_financial
from metrics import add_ratios
from valuation import (compare, dcf_scenarios, overall_view, peer_values,
                       value_ranges)

st.set_page_config(page_title="Verdict", layout="wide")
st.title("Verdict")
name, symbol = pick_company()
ticker = f"{symbol}.NS"
st.header(name)

try:
    suggested = similar_companies(symbol)
except Exception as error:
    st.warning(f"Could not find peers: {error}")
    suggested = []
with st.spinner("Valuing the company and its peers"):
    table, inputs = compare([symbol] + suggested)
if symbol not in inputs:
    st.error("Yahoo is missing prices, results or share count for this company.")
    st.stop()

price, last_year, balance = inputs[symbol]
financials = get_financials(ticker)
scenarios = dcf_scenarios(ticker, financials, balance, price)
dcf_value = scenarios["Middle"]["Value per share"] if scenarios else None
median, peer_prices = peer_values(symbol, table, inputs) if len(inputs) > 3 else (None, {})
view, middle, sides = overall_view(price, dcf_value, peer_prices)

message = f"**{view}** at ₹{price:,.0f}"
{"Looks undervalued": st.success, "Looks overvalued": st.error}.get(view, st.info)(message)

columns = st.columns(3)
columns[0].metric("Market price", f"₹{price:,.0f}")
for column, (side, gap) in zip(columns[1:], sides.items()):
    column.metric(f"{side} value", f"₹{price * (1 + gap):,.0f}", f"{gap:.1%}")

ranges = value_ranges(symbol, scenarios, table, inputs, get_prices(ticker, 1))
show(range_chart(ranges, price), "What each method says the share is worth",
     "Bars left of the dotted line suggest the price is too high. Bars to its right suggest it is low. "
     "The white mark is the middle estimate.", height=110 + 65 * len(ranges))

st.subheader("Why")
ratios = add_ratios(financials)
growth, margins = ratios["Revenue growth"].dropna(), ratios["Net margin"].dropna()
if view == "Mixed signals":
    st.write("- The DCF and the peers point in opposite directions, so there is no clear answer.")
if len(sides) == 1:
    st.write(f"- This rests on one method only ({next(iter(sides))}), so treat it with extra care.")
if is_financial(ticker):
    st.write("- The DCF is skipped because it does not suit banks, insurers and lenders.")
elif dcf_value is not None and dcf_value <= 0:
    st.write("- The DCF gives no positive value, so it is left out. Heavy investment or debt can cause this.")
if len(growth):
    st.write(f"- Revenue growth was {growth.iloc[-1]:.1%} in the year to {growth.index[-1]}.")
if len(margins) > 1:
    st.write(f"- Net margin went from {margins.iloc[0]:.1%} ({margins.index[0]}) "
             f"to {margins.iloc[-1]:.1%} ({margins.index[-1]}).")
if median is not None and pd.notna(median["P/E"]) and last_year["Net profit"] > 0:
    own = price * balance["shares"] / last_year["Net profit"]
    st.write(f"- It trades at {own:.1f}x profit, against a median of {median['P/E']:.1f}x for its peers.")
elif last_year["Net profit"] <= 0:
    st.write("- It made a loss last year, so P/E cannot be used.")
if len(inputs) > 1:
    names = load_companies()
    st.write("- Peers used: " + ", ".join(names.get(s, s) for s in inputs if s != symbol))

if scenarios:
    st.subheader("The three DCF cases")
    result = pd.DataFrame(scenarios).T
    st.dataframe(result.style.format({"Value per share": "₹{:,.0f}", "Year 1 growth": "{:.1%}",
                                      "EBITDA margin": "{:.1%}", "WACC": "{:.1%}"}))

st.warning("This is a rule-based estimate from automatic assumptions, not a price prediction or "
           "investment advice. Yahoo data can be wrong or include one-off profits. Check the "
           "assumptions on the DCF page and the peers on the Peers page before relying on it.")
