import urllib.parse

import pandas as pd
import streamlit as st

from charts import ranked, show, side_bars
from companies import SECTORS, load_companies, pick_company, similar_companies
from data import get_prices, get_profile
from factors import get_all_prices, load_universe
from news import (big_reactions, get_news, get_quarters, get_trading, key_passages, read_pages)

st.set_page_config(page_title="Company", layout="wide")
name, symbol = pick_company()
ticker = f"{symbol}.NS"
st.title(name)
profile = get_profile(ticker)
overview, latest, concalls, reactions, industry_tab = st.tabs(
    ["About", "Latest news", "Results and concalls", "What moved the share", "Industry"])


def story_table(table):
    st.dataframe(table, hide_index=True, column_config={
        "Date": st.column_config.DateColumn(format="DD MMM YYYY", width="small"),
        "Headline": st.column_config.TextColumn(width="large"),
        "Link": st.column_config.LinkColumn(display_text="Open", width="small")})


def news_section(words, days, empty):
    try:
        stories = get_news(name, words, days)
    except Exception as error:
        st.error(f"News did not load: {error}")
        return
    if stories.empty:
        st.info(empty)
    else:
        story_table(stories)


with overview:
    if not profile:
        st.info("Yahoo has no profile for this company.")
    else:
        st.write(f"**{profile['sector']}** · {profile['industry']}")
        a, b, c = st.columns(3)
        price = get_prices(ticker, 1)
        if len(price) and profile["shares"]:
            a.metric("Market value", f"₹{price.iloc[-1] * profile['shares']:,.0f} cr")
        if profile["insiders"] is not None:
            b.metric("Held by insiders and promoters", f"{profile['insiders']:.0%}")
        if profile["institutions"] is not None:
            c.metric("Held by institutions", f"{profile['institutions']:.0%}")
        st.write(profile["about"] or "Yahoo has no description for this company.")
        st.caption("From Yahoo Finance. Check shareholding on the NSE, because Yahoo's can be out of date.")

with latest:
    st.write("Newest stories from the last 60 days that mention the company.")
    news_section("", 60, "No recent stories found.")

with concalls:
    quarters = get_quarters(ticker)
    if len(quarters) > 1:
        left, right = st.columns(2)
        with left:
            show(side_bars(quarters[["Revenue"]], ",.0f"), "Revenue each quarter (₹ crore)", height=280)
        with right:
            show(side_bars(quarters[["Net profit"]], ",.0f"), "Net profit each quarter (₹ crore)", height=280)
        year_ago = (pd.to_datetime(quarters.index[-1], format="%b %Y")
                    - pd.DateOffset(years=1)).strftime("%b %Y")
        if year_ago in quarters.index:
            change = quarters["Revenue"].iloc[-1] / quarters.loc[year_ago, "Revenue"] - 1
            st.write(f"Revenue in the quarter to {quarters.index[-1]} changed by **{change:+.1%}** "
                     "from the same quarter a year earlier.")
    st.subheader("Results and concall stories")
    news_section('(concall OR "earnings call" OR results OR guidance)', 150, "No recent stories found.")

    st.subheader("Read a concall transcript")
    code = urllib.parse.quote(symbol, safe="")
    one, two = st.columns(2)
    one.link_button("Find transcripts on Screener", f"https://www.screener.in/company/{code}/#documents")
    two.link_button("See company filings on the NSE", f"https://www.nseindia.com/get-quotes/equity?symbol={code}")
    file = st.file_uploader("Download a transcript PDF, then drop it here", type="pdf")
    if file:
        try:
            passages = key_passages(read_pages(file))
        except ImportError:
            st.error("Install the PDF reader first: python -m pip install pypdf")
            passages = None
        except Exception as error:
            st.error(f"Could not read this PDF: {error}")
            passages = None
        if passages == {}:
            st.info("No readable text found. The PDF may be a scan.")
        for topic, items in (passages or {}).items():
            st.markdown(f"**{topic}**")
            for _, page, sentence in items:
                st.text(f"Page {page}: {sentence}")
        if passages:
            st.caption("Picked by keywords, not understanding. Read the page before quoting anything.")

with reactions:
    st.write("Days in the past year when the share moved most compared with the Nifty.")
    trading, nifty = get_trading(ticker), get_prices("^NSEI", 1)
    if len(trading) < 60 or nifty.empty:
        st.info("Not enough trading history yet.")
    else:
        days = big_reactions(name, trading, nifty)
        st.dataframe(days, column_config={
            "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
            "Share": st.column_config.NumberColumn("Share move", format="%+.1f%%"),
            "Nifty": st.column_config.NumberColumn("Nifty move", format="%+.1f%%"),
            "Beyond Nifty": st.column_config.NumberColumn("Beyond the Nifty", format="%+.1f%%"),
            "Trading": st.column_config.NumberColumn(
                "Shares traded", format="%.1fx", help="Compared with its average over the 50 days before"),
            "What happened": st.column_config.LinkColumn(display_text="Search that week's news")})
        st.caption("Heavy trading with a big move suggests investors reacted to something. "
                   "Open the news link to find out what it was.")

with industry_tab:
    try:
        universe = load_universe()
        prices = get_all_prices(tuple(universe.index))
    except Exception as error:
        st.error(f"Industry data did not load: {error}")
        st.stop()
    if symbol in universe.index:
        industries = [universe.loc[symbol, "Industry"]]
    else:
        industries = SECTORS.get(profile.get("sector"), [])
    if not industries:
        st.info("Could not work out this company's industry.")
        st.stop()
    year = (prices.iloc[-1] / prices.iloc[-252] - 1).dropna() * 100
    by_industry = year.groupby(universe["Industry"]).agg(["median", "count"])
    by_industry = by_industry[by_industry["count"] >= 3]["median"]
    own = get_prices(ticker, 1)
    label = industries[0] if len(industries) == 1 else " / ".join(industries)
    st.subheader(label)
    group = year[universe["Industry"].reindex(year.index).isin(industries)]
    a, b, c = st.columns(3)
    if len(own) > 200:
        a.metric("This share, past year", f"{own.iloc[-1] / own.iloc[0] - 1:.1%}")
    b.metric("Typical company in the industry", f"{group.median():.1f}%")
    c.metric("Typical Nifty 200 company", f"{year.median():.1f}%")

    names = load_companies()
    similar = [s for s in similar_companies(symbol, 8) if s in year.index]
    chart = year[similar].rename(index=names)
    if len(own) > 200:
        chart[name] = (own.iloc[-1] / own.iloc[0] - 1) * 100
    if len(chart) > 1:
        show(ranked(chart, name, float("nan"), "%"), "Past year's return against similar companies", height=380)
    highlight = industries[0] if len(industries) == 1 else None
    if len(by_industry) > 1:
        show(ranked(by_industry, highlight, float("nan"), "%"), "Which industries did best over the past year",
             "The middle company's return in each Nifty 200 industry with at least three companies.",
             height=120 + 26 * len(by_industry))
    st.subheader("Industry news")
    try:
        stories = get_news(label.split(" / ")[0] + " industry", "India", 30, exact=False)
        if len(stories):
            story_table(stories)
        else:
            st.info("No recent industry stories found.")
    except Exception as error:
        st.error(f"News did not load: {error}")
