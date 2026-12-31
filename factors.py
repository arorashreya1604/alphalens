import pandas as pd
import streamlit as st
import yfinance as yf
from store import save_for_today

def load_universe():
    """Companies in the NSE index file saved as universe.csv."""
    table = pd.read_csv("universe.csv")
    table.columns = table.columns.str.strip()
    table["Symbol"] = table["Symbol"].str.strip()
    table = table[~table["Symbol"].str.startswith("DUMMY")]
    return table.set_index("Symbol")[["Company Name", "Industry"]]


@st.cache_data(ttl=86400, show_spinner="Downloading prices. This can take a minute or two.")
@save_for_today
def get_all_prices(symbols, years=10):
    """Adjusted daily closing prices: one column for each stock."""
    raw = yf.download([f"{s}.NS" for s in symbols], period=f"{years}y",
                      auto_adjust=True, progress=False)
    if raw.empty:
        raise ValueError("Yahoo sent no prices. Wait a minute and refresh.")
    prices = raw["Close"].dropna(axis=1, how="all")
    prices.columns = prices.columns.str.removesuffix(".NS")
    if prices.shape[1] < len(symbols) / 2:
        raise ValueError("Yahoo sent less than half of the stocks. Wait and refresh.")
    return prices.ffill(limit=5)


def raw_factors(prices):
    """Three measures for every stock on every day. Higher is better."""
    daily = prices.pct_change(fill_method=None)
    return {
        "Momentum": prices.shift(21) / prices.shift(252) - 1,
        "Low volatility": -daily.rolling(252, min_periods=200).std() * 252 ** 0.5,
        "Pullback": -(prices / prices.shift(21) - 1),
    }


def score(factors, weights):
    """Rank stocks 0 to 100 on each factor each day, then take a weighted average."""
    ranks = {name: table.rank(axis=1, pct=True) * 100 for name, table in factors.items()}
    total = sum(weights.values())
    combined = sum(ranks[name] * weights[name] for name in ranks) / total
    return combined, ranks