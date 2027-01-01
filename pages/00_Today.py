import pandas as pd
import streamlit as st

from companies import load_companies
from factors import load_universe
from ideas import BAD, CHECK, GOOD, assess, find_ideas, get_market, last_finished_day
from news import get_news

st.set_page_config(page_title="Today", layout="wide")
st.title("What should I research today?")

try:
    market = get_market(tuple(load_universe().index), str(last_finished_day().date()))
except Exception as error:
    st.error(f"The market scan did not load: {error}")
    st.stop()
names = load_companies()
ideas = find_ideas(market)
st.caption(f"Nifty 200 shares where something unusual happened in the five sessions to "
           f"{market.index[-1]:%d %b %Y}. Most unusual first.")
if ideas.empty:
    st.info("Nothing unusual happened this week. That is a fine reason to do nothing.")
    st.stop()

shown = ideas.assign(Company=ideas["Symbol"].map(lambda s: names.get(s, s)))
st.dataframe(shown[["Company", "Price", "Why look"]], hide_index=True, column_config={
    "Price": st.column_config.NumberColumn(format="₹%.0f", width="small"),
    "Company": st.column_config.TextColumn(width="medium"),
    "Why look": st.column_config.TextColumn(width="large")})

symbol = st.selectbox("Look closer at", list(ideas["Symbol"]), format_func=lambda s: names.get(s, s))
st.session_state["company"] = symbol
st.header(names.get(symbol, symbol))
st.write(ideas.set_index("Symbol").loc[symbol, "Why look"] + ".")

with st.spinner("Checking the company"):
    try:
        result = assess(symbol)
    except Exception as error:
        st.error(f"The checks did not load: {error}")
        st.stop()
if result is None:
    st.error("Yahoo is missing data for this company. Try another one.")
    st.stop()

st.subheader("Should I buy it?")
box = {"Stronger": st.success, "Weak": st.error}.get(result["case"], st.warning)
box(f"**Case for buying: {result['case']}** at ₹{result['price']:,.0f}. {result['why']}")
icons = {GOOD: "✅", CHECK: "🟡", BAD: "❌"}
st.dataframe(pd.DataFrame(
    [{"Question": q, "Result": f"{icons.get(r, '➖')} {r}", "Detail": d} for q, r, d in result["checks"]]),
    hide_index=True, column_config={"Detail": st.column_config.TextColumn(width="large")})

st.subheader("What is behind the move?")
try:
    stories = get_news(names.get(symbol, symbol), "", 14, 6)
    if stories.empty:
        st.info("No recent stories found.")
    else:
        st.dataframe(stories, hide_index=True, column_config={
            "Date": st.column_config.DateColumn(format="DD MMM YYYY", width="small"),
            "Headline": st.column_config.TextColumn(width="large"),
            "Link": st.column_config.LinkColumn(display_text="Open", width="small")})
except Exception as error:
    st.error(f"News did not load: {error}")

st.subheader("Answer these before deciding")
st.markdown("""
1. What caused the move, and does it change what the business will earn in three years?
2. Which assumption on the DCF page matters most, and do I believe it?
3. What would prove me wrong, and would I notice?
4. Could I hold it if it fell 30%?
""")
one, two, three = st.columns(3)
one.page_link("pages/0_Company.py", label="Open Company")
two.page_link("pages/1_DCF.py", label="Open DCF")
three.page_link("pages/5_Verdict.py", label="Open Verdict")
st.warning("The list shows unusual activity, not shares expected to rise. The checks are simple rules on "
           "Yahoo data and have not been shown to predict returns. This is a research aid, not investment advice.")
