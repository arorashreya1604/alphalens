import pandas as pd
import streamlit as st

from backtest import (future_returns, group_returns, pick_dates, rank_ic, summary,
                      top_group_after_costs)
from charts import MAIN, SECOND, bars, lines, show
from factors import get_all_prices, load_universe, raw_factors, score

st.set_page_config(page_title="Backtest", layout="wide")
st.title("Did the scores work?")
st.caption("Scores use only past prices. Shares are bought at the next day's close.")

st.sidebar.header("How much each factor counts")
weights = {name: st.sidebar.slider(name, 0, 100, 50)
           for name in ["Momentum", "Low volatility", "Pullback"]}
days = st.sidebar.selectbox("Holding period (trading days)", [10, 21, 63])
cost = st.sidebar.number_input("Cost of each trade (%)", 0.0, 2.0, 0.2, 0.05) / 100
if sum(weights.values()) == 0:
    st.error("Give at least one factor some weight.")
    st.stop()

try:
    prices = get_all_prices(tuple(load_universe().index))
except Exception as error:
    st.error(f"Prices did not load: {error}")
    st.stop()

scores, _ = score(raw_factors(prices), weights)
returns = future_returns(prices, days)
dates = pick_dates(scores, returns, days)
if len(dates) < 20:
    st.error("Not enough history for this holding period.")
    st.stop()

split = int(len(dates) * 0.7)
part = st.radio("Period", ["First 70%: choose your settings here",
                           "Last 30%: the final test, look once"], horizontal=True)
dates = dates[:split] if part.startswith("First") else dates[split:]
st.write(f"**{dates[0]:%b %Y} to {dates[-1]:%b %Y}**, {len(dates)} separate periods")

ic = rank_ic(scores, returns, dates).dropna()
t_stat = ic.mean() / (ic.std() / len(ic) ** 0.5)
a, b, c = st.columns(3)
a.metric("Rank IC", f"{ic.mean():.3f}")
b.metric("t-statistic", f"{t_stat:.1f}", help="Above 2 means luck is an unlikely explanation")
c.metric("Periods with a positive IC", f"{(ic > 0).mean():.0%}")

groups = group_returns(scores, returns, dates).mean()
groups.index = ["Lowest scores", "2", "3", "4", "Highest scores"]
gap = groups.iloc[-1] - groups.iloc[0]
show(bars(groups * 100, ".2f", suffix="%"),
     f"The highest-scored stocks earned {'more' if gap > 0 else 'less'} than the lowest-scored",
     f"Average return over the next {days} trading days, before costs. "
     "If the scores worked, the bars would rise from left to right.", height=300)

yearly = ic.groupby(ic.index.year).mean()
show(bars(yearly, ".3f"), f"The scores helped in {(yearly > 0).sum()} of {len(yearly)} years",
     "Average Rank IC each year. Above zero means higher scores went with better returns.", height=280)

compare = pd.DataFrame({
    "Top fifth, after costs": top_group_after_costs(scores, returns, dates, cost),
    "All stocks equally, no costs": returns.loc[dates].where(scores.loc[dates].notna()).mean(axis=1),
})
grown = (1 + compare).cumprod() * 100
show(lines(grown, [MAIN, SECOND], ",.0f", prefix="₹", labels=False),
     f"₹100 became ₹{grown.iloc[-1, 0]:,.0f} with the scores and "
     f"₹{grown.iloc[-1, 1]:,.0f} by holding everything", legend=True)
st.dataframe(pd.DataFrame({name: summary(compare[name], days) for name in compare})
             .T.style.format("{:.1%}"))
st.warning("These are today's Nifty 200 companies. Those that shrank or failed are missing, "
           "so past returns look better than they really were.")
