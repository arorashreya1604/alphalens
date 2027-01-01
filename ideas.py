import pandas as pd
import streamlit as st
import yfinance as yf

from companies import similar_companies
from data import get_balance, get_financials, get_prices, is_financial
from metrics import add_ratios
from store import save_for_today
from valuation import compare, dcf_scenarios, overall_view, peer_values

GOOD, CHECK, BAD, UNKNOWN = "Good", "Check", "Weak", "No data"


def last_finished_day():
    """Date of the newest session that has closed. The NSE closes at 3:30 pm."""
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    day = now.normalize() if now.hour >= 16 else now.normalize() - pd.Timedelta(days=1)
    return day.tz_localize(None)


@st.cache_data(ttl=3600, show_spinner="Scanning the Nifty 200. This can take a minute.")
@save_for_today
def get_market(symbols, last_day):
    """A year of closing prices and shares traded, up to the last finished day."""
    raw = yf.download([f"{s}.NS" for s in symbols], period="1y", auto_adjust=True, progress=False)
    if raw.empty:
        raise ValueError("Yahoo sent no prices. Wait a minute and refresh.")
    raw.index = raw.index.tz_localize(None).normalize()
    raw = raw[raw.index <= pd.Timestamp(last_day)]
    close = raw["Close"].dropna(axis=1, how="all")
    if close.shape[1] < len(symbols) / 2:
        raise ValueError("Yahoo sent less than half of the stocks. Wait and refresh.")
    volume = raw["Volume"][close.columns]
    for table in (close, volume):
        table.columns = table.columns.str.removesuffix(".NS")
    return pd.concat({"Close": close, "Volume": volume}, axis=1)


def find_ideas(market, days=5, count=10):
    """Shares where something unusual happened in the last few sessions, most unusual first."""
    close, volume = market["Close"], market["Volume"]
    moves = close.pct_change(fill_method=None)
    beyond = moves.sub(moves.median(axis=1), axis=0)
    usual_move = beyond.rolling(60, min_periods=40).std().shift(1)
    usual_volume = volume.rolling(50, min_periods=30).mean().shift(1)
    size, trading = (beyond / usual_move).iloc[-days:], (volume / usual_volume).iloc[-days:]
    high, low = close.max(), close.min()

    rows = []
    for symbol in close.columns:
        price = close[symbol].iloc[-1]
        if pd.isna(price) or size[symbol].isna().all() or close[symbol].count() < 150:
            continue
        day = size[symbol].abs().idxmax()
        strength, busy = abs(size.loc[day, symbol]), trading.loc[day, symbol]
        points, reasons = 0.0, []
        if strength >= 2.5 and busy >= 1.5:
            move = beyond.loc[day, symbol]
            reasons.append(f"{'Rose' if move > 0 else 'Fell'} {abs(move):.1%} against the market on "
                           f"{day:%d %b}, with {busy:.1f}x normal trading")
            points += strength + min(busy, 5)
        if price >= high[symbol] * 0.99:
            reasons.append("At or near its highest price in a year")
            points += 1.5
        elif price <= low[symbol] * 1.01:
            reasons.append("At or near its lowest price in a year")
            points += 1.5
        if reasons:
            rows.append({"Symbol": symbol, "Price": price, "Why look": ". ".join(reasons), "points": points})
    if not rows:
        return pd.DataFrame(columns=["Symbol", "Price", "Why look"])
    table = pd.DataFrame(rows).sort_values("points", ascending=False).head(count)
    return table.drop(columns="points").reset_index(drop=True)


def assess(symbol):
    """Five checks on one company, and how strong the case for buying is."""
    ticker = f"{symbol}.NS"
    table, inputs = compare([symbol] + similar_companies(symbol))
    if symbol not in inputs:
        return None
    price, last_year, balance = inputs[symbol]
    financials = get_financials(ticker)
    scenarios = dcf_scenarios(ticker, financials, balance, price)
    value = scenarios["Middle"]["Value per share"] if scenarios else None
    peers = peer_values(symbol, table, inputs)[1] if len(inputs) > 3 else {}
    view, _, sides = overall_view(price, value, peers)
    ratios = add_ratios(financials)
    checks = []

    detail = ", ".join(f"{side} {gap:+.0%}" for side, gap in sides.items())
    result = {"Looks undervalued": GOOD, "Looks overvalued": BAD, "Not enough data": UNKNOWN}.get(view, CHECK)
    checks.append(("Is the price reasonable?", result,
                   f"{view}. Estimated value against today's price: {detail}" if detail else view))

    growth = ratios["Revenue growth"].dropna()
    if len(growth):
        g = growth.iloc[-1]
        checks.append(("Are sales growing?", GOOD if g >= 0.08 else CHECK if g >= 0 else BAD,
                       f"{g:+.1%} in the year to {growth.index[-1]}"))
    else:
        checks.append(("Are sales growing?", UNKNOWN, "No comparable years"))

    margin = ratios["Net margin"].dropna()
    if not len(margin):
        checks.append(("Is it profitable?", UNKNOWN, "No profit figures"))
    elif margin.iloc[-1] <= 0:
        checks.append(("Is it profitable?", BAD, f"Made a loss in the year to {margin.index[-1]}"))
    else:
        falling = len(margin) > 1 and margin.iloc[-1] < margin.iloc[0] - 0.01
        checks.append(("Is it profitable?", CHECK if falling else GOOD,
                       f"Net margin {margin.iloc[-1]:.1%}, from {margin.iloc[0]:.1%} in {margin.index[0]}"))

    net_debt = balance["debt"] - balance["cash"]
    if is_financial(ticker):
        checks.append(("Is debt under control?", UNKNOWN, "Not judged for banks, insurers and lenders"))
    elif net_debt <= 0:
        checks.append(("Is debt under control?", GOOD, "It has more cash than debt"))
    elif pd.isna(last_year["EBITDA"]):
        checks.append(("Is debt under control?", UNKNOWN, "No EBITDA figure"))
    elif last_year["EBITDA"] <= 0:
        checks.append(("Is debt under control?", BAD, "It has debt but no operating profit to repay it"))
    else:
        years = net_debt / last_year["EBITDA"]
        checks.append(("Is debt under control?", GOOD if years < 1 else CHECK if years < 3 else BAD,
                       f"Debt after cash is {years:.1f}x yearly EBITDA"))

    history = get_prices(ticker, 2)
    if len(history) >= 200:
        gap = history.iloc[-1] / history.iloc[-200:].mean() - 1
        checks.append(("Is the trend with it?", GOOD if gap >= 0 else CHECK,
                       f"Price is {abs(gap):.0%} {'above' if gap >= 0 else 'below'} its 200-day average"))
    else:
        checks.append(("Is the trend with it?", UNKNOWN, "Listed too recently"))

    results = [check[1] for check in checks]
    if results[0] == BAD:
        case, why = "Weak", "The price already looks high for what the business earns."
    elif results.count(BAD) >= 2:
        case, why = "Weak", "Too many checks came back weak."
    elif results[0] == GOOD and BAD not in results and results.count(UNKNOWN) <= 1:
        case, why = "Stronger", "The price looks reasonable and nothing failed. Now find out why it is cheap."
    else:
        case, why = "Unclear", "Some checks need answers before this could be a good decision."
    return {"case": case, "why": why, "checks": checks, "price": price, "view": view}
