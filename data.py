import time
import pandas as pd
import streamlit as st
import yfinance as yf
from store import save_for_today
STOCKS = {
    "Gillette India": "GILLETTE.NS",
    "Tata Consumer": "TATACONSUM.NS",
    "Hindustan Unilever": "HINDUNILVR.NS",
    "Dabur": "DABUR.NS",
    "Marico": "MARICO.NS",
}

@st.cache_data(ttl=3600)
@save_for_today
def download_prices(ticker, years):
    """Ask Yahoo for prices, trying three times before giving up."""
    for attempt in range(3):
        raw = yf.Ticker(ticker).history(period=f"{years}y", auto_adjust=True)
        if not raw.empty:
            return raw["Close"].dropna()
        time.sleep(2)
    raise ValueError(f"Yahoo sent no prices for {ticker}")

def get_prices(ticker, years):
    """Daily closing prices, adjusted for splits, bonuses and dividends."""
    try:
        return download_prices(ticker, years)
    except Exception as error:
        print("Price download failed:", error)
        return pd.Series(dtype=float)

@st.cache_data(ttl=86400)
@save_for_today
def get_financials(ticker):
    """Annual revenue, EBITDA and net profit in ₹ crore, oldest year first."""
    stock = yf.Ticker(ticker)
    income = stock.income_stmt
    if income.empty:
        return pd.DataFrame()
    cash = stock.cashflow

    def row(statement, *names):
        """First of these rows that has data, or blanks if none do."""
        for name in names:
            if name in statement.index and statement.loc[name].notna().any():
                return statement.loc[name].astype(float).reindex(income.columns)
        return pd.Series(float("nan"), index=income.columns)

    depreciation = row(income, "Reconciled Depreciation").fillna(
        row(cash, "Depreciation And Amortization", "Depreciation"))
    ebitda = row(income, "Operating Income") + depreciation

    table = pd.DataFrame({
        "Revenue": row(income, "Total Revenue"),
        "EBITDA": ebitda.fillna(row(income, "EBITDA")),
        "Net profit": row(income, "Net Income"),
    }).sort_index().dropna(subset=["Revenue"]) / 1e7
    table.index = [date.strftime("%b %Y") for date in table.index]
    return table



@st.cache_data(ttl=86400)
@save_for_today
def get_balance(ticker):
    """Latest debt and cash in ₹ crore, and shares in crore (0 if missing)."""
    sheet = yf.Ticker(ticker).balance_sheet

    def latest(*names):
        for name in names:
            if name in sheet.index and sheet.loc[name].notna().any():
                return float(sheet.loc[name].dropna().sort_index().iloc[-1]) / 1e7
        return 0.0

    return {
        "debt": latest("Total Debt"),
        "cash": latest("Cash Cash Equivalents And Short Term Investments",
                       "Cash And Cash Equivalents"),
        "shares": latest("Ordinary Shares Number", "Share Issued"),
    }


# Typed in from company filings, ₹ crore: (last 12 months, 12 months before that).
# Gillette: year to Mar 2026, against Apr 2024 to Mar 2025 so both cover 12 months.
SEGMENTS = {
    "GILLETTE.NS": {
        "Grooming": (2543.15, 2383.79),
        "Oral Care": (556.38, 496.38),
    },
}

# Checked against the annual report, in %. Capex is set equal to depreciation.
CHECKED = {
    "GILLETTE.NS": {"margin": 30.4, "depreciation": 2.5, "capex": 2.5, "tax": 25.7},
}