import pandas as pd
import streamlit as st

from charts import INK, MAIN, lines, show, side_bars
from companies import pick_company
from data import SEGMENTS, get_balance, get_financials, get_prices, is_financial
from dcf import extra_growth_needed, forecast, segment_revenue, value_per_share
from valuation import (PREMIUM, RISK_FREE, TERMINAL_GROWTH, WORKING_CAPITAL, measured_beta,
                       starting_assumptions, starting_segments)
from wacc import cost_of_capital

st.set_page_config(page_title="DCF", layout="wide")
st.title("DCF valuation")

name, symbol = pick_company()
ticker = f"{symbol}.NS"
st.header(name)
if is_financial(ticker):
    st.warning("This kind of DCF does not suit banks, insurers or lenders, because borrowing is "
               "part of their business. Use the Peers page and look at P/E instead.")
    st.stop()
financials = get_financials(ticker)
prices = get_prices(ticker, 1)
balance = get_balance(ticker)
if financials.empty or prices.empty:
    st.error("Yahoo is missing data for this company.")
    st.stop()

start = starting_assumptions(ticker, financials)
segments, start_growths = starting_segments(ticker, financials, start)
history = SEGMENTS.get(ticker)
if start["margin"] is None:
    st.warning("Yahoo has no EBITDA for this company, so 20% is only a placeholder.")
    start["margin"] = 20.0


def percent(label, default, help_text):
    return st.sidebar.number_input(label, value=round(float(default), 1), step=0.5,
                                   help=help_text, key=f"{label}-{ticker}") / 100


st.sidebar.header("Year 1 growth (%)")
growths = {s: percent(f"{s} growth", g, "Starts from the company's recent growth")
           for s, g in start_growths.items()}

st.sidebar.header("Other assumptions (%)")
margin = percent("EBITDA margin", start["margin"], "Starts from recent years")
depreciation = percent("Depreciation, % of revenue", start["depreciation"], "Annual report")
capex = percent("Capex, % of revenue", start["capex"], "Cash flow statement")
working_capital = percent("Working capital, % of extra revenue", WORKING_CAPITAL, "Cash tied up by growth")
tax = percent("Tax rate", start["tax"], "Tax divided by profit before tax")
risk_free = percent("Risk-free rate", RISK_FREE, "India 10-year government bond yield")
premium = percent("Equity risk premium", PREMIUM, "Extra return for owning Indian shares")
wacc_change = percent("Adjust WACC by (points)", 0, "Use this to test higher or lower WACC")
terminal_growth = percent("Terminal growth", TERMINAL_GROWTH, "Growth forever after year 10")

st.subheader("Balance sheet, from Yahoo. Check it and correct it.")
x, y, z = st.columns(3)
debt = x.number_input("Debt (₹ crore)", value=round(balance["debt"], 1), key=f"debt-{ticker}")
cash = y.number_input("Cash (₹ crore)", value=round(balance["cash"], 1), key=f"cash-{ticker}")
shares = z.number_input("Shares (crore)", value=round(balance["shares"], 4),
                        format="%.4f", key=f"shares-{ticker}")

if shares <= 0:
    st.error("Enter the number of shares.")
    st.stop()
raw_beta = measured_beta(ticker)
if raw_beta is None:
    st.warning("Not enough prices to measure beta, so this uses 1.0.")
    raw_beta = 1.0
capital = cost_of_capital(raw_beta, risk_free, premium, prices.iloc[-1] * shares,
                          debt, risk_free + 0.015, tax)
wacc = capital["wacc"] + wacc_change

st.subheader("Where the WACC comes from")
p, q, r, s = st.columns(4)
p.metric("Measured beta", f"{raw_beta:.2f}")
q.metric("Adjusted beta", f"{capital['beta']:.2f}")
r.metric("Cost of equity", f"{capital['equity_cost']:.1%}")
s.metric("WACC used", f"{wacc:.1%}")

if wacc <= terminal_growth:
    st.error("WACC must be higher than terminal growth.")
    st.stop()


def run(wacc, terminal_growth, extra=0.0):
    faster = {s: g + extra for s, g in growths.items()}
    revenue = segment_revenue(segments, faster, terminal_growth)
    table = forecast(revenue.sum(axis=1), margin, depreciation, capex, working_capital, tax)
    return revenue, table, value_per_share(table, wacc, terminal_growth, debt, cash, shares)


revenue, table, result = run(wacc, terminal_growth)
price = prices.iloc[-1]
a, b, c, d = st.columns(4)
a.metric("Value per share", f"₹{result['per_share']:,.0f}")
b.metric("Market price", f"₹{price:,.0f}")
c.metric("Upside", f"{result['per_share'] / price - 1:.1%}")
d.metric("Value from after year 10", f"{result['terminal_share']:.0%}")

st.subheader("What growth does the market price need?")
steps = [point / 100 for point in range(-6, 31, 2)]
curve = pd.Series([run(wacc, terminal_growth, e)[2]["per_share"] for e in steps],
                  index=[run(wacc, terminal_growth, e)[1]["Growth"].iloc[0] * 100 for e in steps])
fig = lines(curve.to_frame("Value per share"), [MAIN], ",.0f", prefix="₹", labels=False)
fig.add_hline(y=price, line=dict(color=INK, width=1.5, dash="dot"), annotation_font_color=INK,
              annotation_text=f"Market price ₹{price:,.0f}", annotation_position="top left")
fig.add_scatter(x=[table["Growth"].iloc[0] * 100], y=[result["per_share"]], mode="markers+text",
                marker=dict(color=MAIN, size=12, line=dict(color="white", width=2)),
                text=[f"Your assumptions ₹{result['per_share']:,.0f}"], textfont=dict(color=INK),
                textposition="bottom right", hoverinfo="skip")
fig.update_xaxes(ticksuffix="%", tickformat=".0f")
show(fig, "Value per share at different growth rates",
     "Across: total revenue growth in year 1. Where the lines cross is the growth buyers are paying for.")
extra = extra_growth_needed(
    lambda e: run(wacc, terminal_growth, e)[2]["per_share"], price)
if extra is None:
    st.write("No reasonable growth rate gives the market price with these assumptions.")
else:
    needed = pd.DataFrame({
        "Last year's growth": {s: now / before - 1 for s, (now, before) in history.items()}
        if history else {"Total": float("nan")},
        "Your assumption": growths,
        "Needed for the market price": {s: g + extra for s, g in growths.items()},
    })
    st.table(needed.map(lambda v: "not added" if pd.isna(v) else f"{v:.1%}"))
    st.caption("Year 1 growth. The gap is spread equally: every segment gets the same extra points.")

upright = st.radio("Bar direction", ["Sideways", "Upright"], horizontal=True) == "Upright"
if history:
    st.subheader("Revenue by segment")
    by_year = revenue.rename(lambda year: f"Year {year}" if year else "Last year")
    show(side_bars(by_year, ",.0f", upright=upright), "Sales from each segment (₹ crore)",
         height=360 if upright else 620, legend=True)

st.subheader("Forecast (₹ crore)")
cash_flow = table["Free cash flow"].rename(lambda year: f"Year {year}")
show(side_bars(cash_flow.to_frame(), ",.0f", upright=upright), "Free cash flow each year (₹ crore)",
     "The cash left for shareholders and lenders. The DCF adds these up at today's value.", height=300 if upright else 400)
st.dataframe(table.style.format("{:,.0f}").format("{:.1%}", subset=["Growth"]))

st.subheader("Value per share if WACC and terminal growth change")
grid = {}
for g in [terminal_growth - 0.01, terminal_growth, terminal_growth + 0.01]:
    column = {}
    for w in [wacc - 0.01, wacc, wacc + 0.01]:
        column[f"WACC {w:.1%}"] = f"₹{run(w, g)[2]['per_share']:,.0f}" if w > g else "n/a"
    grid[f"Growth {g:.1%}"] = column
st.table(pd.DataFrame(grid))
