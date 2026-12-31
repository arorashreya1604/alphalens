import pandas as pd
import streamlit as st

from charts import MAIN, QUIET, SECOND, bars, lines, show
from companies import pick_company
from data import get_financials, get_prices, get_profile
from metrics import add_ratios, summarise

st.set_page_config(page_title="AlphaLens", layout="wide")
st.title("AlphaLens")
st.caption("Equity research and valuation for Indian stocks")

name, symbol = pick_company()
ticker = f"{symbol}.NS"
years = st.sidebar.slider("Years of history", 1, 10, 5)

profile = get_profile(ticker)
st.header(name)
if profile:
    st.write(f"{profile['sector']} · {profile['industry']}")

prices = get_prices(ticker, years)
if len(prices) < 30:
    st.error("Not enough price data. Check your internet or the ticker.")
    st.stop()

m = summarise(prices)
a, b, c, d = st.columns(4)
a.metric("Adjusted price", f"₹{m['price']:,.0f}")
b.metric("Annual return", f"{m['cagr']:.1%}")
c.metric("Volatility", f"{m['volatility']:.1%}")
d.metric("Worst fall", f"{m['max_drawdown']:.1%}")

history = pd.DataFrame({"Price": prices, "200-day average": prices.rolling(200).mean()})
show(lines(history, [MAIN, QUIET], ",.0f", prefix="₹"), "Share price",
     "Above the grey line means the price is higher than its average of the last 200 trading days.")

nifty = get_prices("^NSEI", years)
both = pd.DataFrame({name: prices, "Nifty 50": nifty}).dropna()
if len(both) > 30:
    growth = both / both.iloc[0] * 100
    ahead = growth[name].iloc[-1] - growth["Nifty 50"].iloc[-1]
    show(lines(growth, [MAIN, SECOND], ",.0f", prefix="₹", labels=False),
         f"₹100 invested became ₹{growth[name].iloc[-1]:,.0f}, "
         f"{'more' if ahead > 0 else 'less'} than the Nifty's ₹{growth['Nifty 50'].iloc[-1]:,.0f}",
         "The Nifty line leaves out dividends, which makes it look slightly worse.", legend=True)

st.header("Financial performance")
financials = get_financials(ticker)
if financials.empty:
    st.warning("Yahoo has no yearly financials for this company.")
else:
    table = add_ratios(financials)[["Revenue", "EBITDA", "Net profit", "Revenue growth",
                                    "EBITDA margin", "Net margin"]]
    left, right = st.columns(2)
    with left:
        show(bars(table["Revenue"], ",.0f"), "Revenue (₹ crore)", height=280)
    with right:
        show(bars(table["Net profit"], ",.0f"), "Net profit (₹ crore)", height=280)
    margins = table[["EBITDA margin", "Net margin"]].dropna(axis=1, how="all") * 100
    if len(margins) > 1 and len(margins.columns):
        show(lines(margins, [MAIN, SECOND], ".0f", suffix="%"),
             "Profit kept from every ₹100 of sales",
             "EBITDA margin is before tax, interest and depreciation. Net margin is after everything.",
             height=280)
    st.dataframe(table.T.style.format("{:,.0f}", subset=(["Revenue", "EBITDA", "Net profit"], slice(None)), na_rep="–")
                 .format("{:.1%}", subset=(["Revenue growth", "EBITDA margin", "Net margin"], slice(None)), na_rep="–"))
