import time

import pandas as pd
import streamlit as st
import yfinance as yf

from store import save_for_today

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
def download_profile(ticker):
    """Sector, reporting currency and current share count (in crore)."""
    info = yf.Ticker(ticker).info
    if not info.get("sector"):
        raise ValueError(f"Yahoo has no profile for {ticker}")
    return {
        "sector": info["sector"],
        "industry": info.get("industry", ""),
        "currency": info.get("financialCurrency") or "INR",
        "shares": (info.get("sharesOutstanding") or 0) / 1e7,
        "about": info.get("longBusinessSummary", ""),
        "employees": info.get("fullTimeEmployees"),
        "insiders": info.get("heldPercentInsiders"),
        "institutions": info.get("heldPercentInstitutions"),
    }


def get_profile(ticker):
    """Company profile, or an empty one if Yahoo has none."""
    try:
        return download_profile(ticker)
    except Exception as error:
        print("Profile download failed:", error)
        return {}


def is_financial(ticker):
    """Banks, insurers and lenders need different valuation methods."""
    return get_profile(ticker).get("sector") == "Financial Services"


def to_crore(ticker):
    """What to multiply reported figures by to get ₹ crore."""
    currency = get_profile(ticker).get("currency", "INR")
    if currency == "INR":
        return 1e-7
    rate = get_prices(f"{currency}INR=X", 1)
    if rate.empty:
        raise ValueError(f"Could not convert {currency} to rupees")
    return rate.iloc[-1] * 1e-7


@st.cache_data(ttl=86400)
@save_for_today
def get_financials(ticker):
    """Yearly results in ₹ crore, oldest year first."""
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
        "Depreciation": depreciation,
        "Capex": row(cash, "Capital Expenditure").abs(),
    }).sort_index().dropna(subset=["Revenue"]) * to_crore(ticker)
    table["Tax rate"] = row(income, "Tax Provision") / row(income, "Pretax Income")
    if is_financial(ticker):
        table["EBITDA"] = float("nan")
    table.index = [date.strftime("%b %Y") for date in table.index]
    return table[table["Revenue"] > 0]


@st.cache_data(ttl=86400)
@save_for_today
def get_balance(ticker):
    """Latest debt and cash in ₹ crore, and shares in crore (0 if missing)."""
    sheet = yf.Ticker(ticker).balance_sheet

    def latest(*names):
        for name in names:
            if name in sheet.index and sheet.loc[name].notna().any():
                return float(sheet.loc[name].dropna().sort_index().iloc[-1])
        return 0.0

    rate = to_crore(ticker)
    reported = latest("Ordinary Shares Number", "Share Issued") / 1e7
    return {
        "debt": latest("Total Debt") * rate,
        "cash": latest("Cash Cash Equivalents And Short Term Investments",
                       "Cash And Cash Equivalents") * rate,
        "shares": get_profile(ticker).get("shares") or reported,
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
