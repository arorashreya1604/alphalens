import pandas as pd
import streamlit as st

from factors import get_all_prices, load_universe, raw_factors, score

st.set_page_config(page_title="Factor scores", layout="wide")
st.title("Factor scores")
st.caption("Ranks every stock from 0 (worst) to 100 (best) against the others")

try:
    universe = load_universe()
except FileNotFoundError:
    st.error("Save the NSE list as universe.csv in your alphalens folder.")
    st.stop()

st.sidebar.header("How much each factor counts")
weights = {
    "Momentum": st.sidebar.slider("Momentum", 0, 100, 50),
    "Low volatility": st.sidebar.slider("Low volatility", 0, 100, 50),
    "Pullback": st.sidebar.slider("Pullback", 0, 100, 50),
}
if sum(weights.values()) == 0:
    st.error("Give at least one factor some weight.")
    st.stop()

try:
    prices = get_all_prices(tuple(universe.index))
except Exception as error:
    st.error(f"Prices did not load: {error}")
    st.stop()

combined, ranks = score(raw_factors(prices), weights)
table = pd.DataFrame({"Score": combined.iloc[-1], **{n: r.iloc[-1] for n, r in ranks.items()}})
table = universe.join(table, how="inner").dropna().sort_values("Score", ascending=False)

a, b, c = st.columns(3)
a.metric("Stocks scored", len(table))
b.metric("Left out, too little data", len(universe) - len(table))
c.metric("Prices up to", prices.index[-1].strftime("%d %b %Y"))

industry = st.selectbox("Industry", ["All"] + sorted(table["Industry"].unique()))
if industry != "All":
    table = table[table["Industry"] == industry]
st.dataframe(table, height=600, column_config={
    "Score": st.column_config.ProgressColumn(format="%.0f", min_value=0, max_value=100),
    **{n: st.column_config.NumberColumn(format="%.0f") for n in ranks}})
st.caption("A high score is not a buy signal. The next step tests whether these scores worked.")