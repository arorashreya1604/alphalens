import pandas as pd
import streamlit as st

from data import get_prices, get_profile
from factors import get_all_prices, load_universe

# Peers chosen by hand for companies outside the Nifty 200 file.
PEERS = {"GILLETTE": ["HINDUNILVR", "DABUR", "MARICO", "TATACONSUM"]}

# Yahoo's sector names matched to the NSE's industry names.
SECTORS = {
    "Technology": ["Information Technology"],
    "Healthcare": ["Healthcare"],
    "Financial Services": ["Financial Services"],
    "Consumer Defensive": ["Fast Moving Consumer Goods"],
    "Consumer Cyclical": ["Automobile and Auto Components", "Consumer Durables",
                          "Consumer Services", "Textiles"],
    "Basic Materials": ["Metals & Mining", "Chemicals", "Construction Materials"],
    "Industrials": ["Capital Goods", "Services", "Construction"],
    "Energy": ["Oil Gas & Consumable Fuels"],
    "Utilities": ["Power"],
    "Real Estate": ["Realty"],
    "Communication Services": ["Telecommunication", "Media Entertainment & Publication"],
}


@st.cache_data(ttl=3600)
def load_companies():
    """Company name for every NSE symbol, from companies.csv if it is there."""
    names = {"GILLETTE": "Gillette India Limited"}
    try:
        names.update(load_universe()["Company Name"])
    except FileNotFoundError:
        pass
    try:
        table = pd.read_csv("companies.csv")
        table.columns = table.columns.str.strip()
        shares = table[table["SERIES"].str.strip().isin(["EQ", "BE", "BZ"])]
        names.update(zip(shares["SYMBOL"].str.strip(), shares["NAME OF COMPANY"].str.strip()))
    except FileNotFoundError:
        pass
    return dict(sorted(names.items(), key=lambda item: item[1].lower()))


def remember_choice():
    st.session_state["company"] = st.session_state["company_box"]


def pick_company():
    """Search box shared by every page. Returns the company's name and symbol."""
    names = load_companies()
    if st.session_state.get("company") not in names:
        st.session_state["company"] = "GILLETTE"
    st.session_state["company_box"] = st.session_state["company"]
    symbol = st.sidebar.selectbox("Type a company name", list(names), key="company_box",
                                  format_func=lambda s: f"{names[s]} ({s})",
                                  on_change=remember_choice)
    st.sidebar.caption(f"{len(names):,} companies to choose from")
    return names[symbol], symbol


@st.cache_data(ttl=86400, show_spinner="Finding similar companies")
def similar_companies(symbol, count=5):
    """Same-industry Nifty 200 companies whose shares move most like this one."""
    if symbol in PEERS:
        return PEERS[symbol]
    universe = load_universe()
    if symbol in universe.index:
        industries = [universe.loc[symbol, "Industry"]]
    else:
        industries = SECTORS.get(get_profile(f"{symbol}.NS").get("sector"), [])
    group = universe.index[universe["Industry"].isin(industries)].drop(symbol, errors="ignore")
    if len(group) <= count:
        return list(group)

    prices = get_all_prices(tuple(universe.index)).iloc[-504:]
    own = get_prices(f"{symbol}.NS", 2)
    if own.empty:
        return list(group[:count])
    prices.index = prices.index.tz_localize(None).normalize()
    own.index = own.index.tz_localize(None).normalize()
    weekly = prices.resample("W-FRI").last().pct_change(fill_method=None)
    market = weekly.mean(axis=1)
    own_weekly = own.resample("W-FRI").last().pct_change() - market
    group = [s for s in group if s in weekly.columns]
    likeness = weekly[group].sub(market, axis=0).corrwith(own_weekly)
    return list(likeness.nlargest(count).index)
