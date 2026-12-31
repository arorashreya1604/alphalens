import pandas as pd

from data import (CHECKED, SEGMENTS, get_balance, get_financials, get_prices, is_financial)
from dcf import forecast, segment_revenue, value_per_share
from metrics import add_ratios
from peers import implied_prices, multiples
from wacc import beta, cost_of_capital

RISK_FREE, PREMIUM, TERMINAL_GROWTH, WORKING_CAPITAL = 7.3, 7.1, 5.5, 5.0


def starting_assumptions(ticker, financials):
    """First guesses in %, from the company's own last three years."""
    recent = add_ratios(financials).iloc[-3:]

    def average(top, default):
        share = (recent[top] / recent["Revenue"]).mean() * 100
        return default if pd.isna(share) else round(share, 1)

    growth = recent["Revenue growth"].median() * 100
    tax = recent["Tax rate"].where(recent["Tax rate"].between(0.1, 0.4)).mean() * 100
    depreciation = average("Depreciation", 3.0)
    guesses = {
        "growth": 8.0 if pd.isna(growth) else round(min(max(growth, 2), 20), 1),
        "margin": average("EBITDA", None),
        "depreciation": depreciation,
        "capex": max(average("Capex", 3.5), depreciation),
        "tax": 25.2 if pd.isna(tax) else round(tax, 1),
    }
    return {**guesses, **CHECKED.get(ticker, {})}


def starting_segments(ticker, financials, assumptions):
    """Latest revenue and year 1 growth (in %) for each segment."""
    if ticker in SEGMENTS:
        history = SEGMENTS[ticker]
        return ({s: now for s, (now, before) in history.items()},
                {s: round((now / before - 1) * 100, 1) for s, (now, before) in history.items()})
    return {"Total": financials["Revenue"].iloc[-1]}, {"Total": assumptions["growth"]}


def measured_beta(ticker):
    """Beta against the Nifty, or None if there is under a year of prices."""
    stock, nifty = get_prices(ticker, 5), get_prices("^NSEI", 5)
    if len(stock) < 250 or len(nifty) < 250:
        return None
    return beta(stock, nifty)


def dcf_scenarios(ticker, financials, balance, price):
    """Cautious, middle and hopeful DCF values, with what each one assumes."""
    a = starting_assumptions(ticker, financials)
    if a["margin"] is None or a["margin"] <= 0 or is_financial(ticker):
        return {}
    segments, growths = starting_segments(ticker, financials, a)
    raw = measured_beta(ticker)
    tax = a["tax"] / 100
    base_wacc = cost_of_capital(1.0 if raw is None else raw, RISK_FREE / 100, PREMIUM / 100,
                                price * balance["shares"], balance["debt"],
                                RISK_FREE / 100 + 0.015, tax)["wacc"]
    result = {}
    for name, faster, margin_change, wacc_change in [
            ("Cautious", -4, 0.9, 0.01), ("Middle", 0, 1.0, 0.0), ("Hopeful", 4, 1.1, -0.01)]:
        wacc = max(base_wacc + wacc_change, TERMINAL_GROWTH / 100 + 0.02)
        growth = {s: (g + faster) / 100 for s, g in growths.items()}
        margin = a["margin"] / 100 * margin_change
        revenue = segment_revenue(segments, growth, TERMINAL_GROWTH / 100)
        table = forecast(revenue.sum(axis=1), margin, a["depreciation"] / 100,
                         a["capex"] / 100, WORKING_CAPITAL / 100, tax)
        value = value_per_share(table, wacc, TERMINAL_GROWTH / 100, balance["debt"],
                                balance["cash"], balance["shares"])["per_share"]
        result[name] = {"Value per share": value, "Year 1 growth": table["Growth"].iloc[0],
                        "EBITDA margin": margin, "WACC": wacc}
    return result


def compare(symbols):
    """Multiples table and raw inputs for each company with enough data."""
    rows, inputs = {}, {}
    for symbol in symbols:
        ticker = f"{symbol}.NS"
        try:
            prices, financials = get_prices(ticker, 1), get_financials(ticker)
            balance = get_balance(ticker)
        except Exception as error:
            print(f"Skipped {symbol}:", error)
            continue
        if prices.empty or financials.empty or balance["shares"] <= 0:
            continue
        inputs[symbol] = (prices.iloc[-1], financials.iloc[-1], balance)
        rows[symbol] = {"Year end": financials.index[-1], **multiples(*inputs[symbol])}
    return pd.DataFrame(rows).T, inputs


def peer_values(symbol, table, inputs):
    """Peer medians and the share prices they imply. Needs at least three peers."""
    numbers = table.drop(index=symbol).drop(columns="Year end").astype(float)
    median = numbers.median().where(numbers.count() >= 3)
    price, last_year, balance = inputs[symbol]
    values = implied_prices(last_year, balance, median["EV/EBITDA"], median["P/E"])
    return median, {k: v for k, v in values.items() if pd.notna(v) and v > 0}


def value_ranges(symbol, scenarios, table, inputs, year_prices):
    """Low, middle and high value for each method. Peers use their middle half."""
    ranges = {}
    if scenarios:
        low, middle, high = (scenarios[s]["Value per share"] for s in ["Cautious", "Middle", "Hopeful"])
        if low > 0:
            ranges["DCF"] = (low, middle, high)
    numbers = table.drop(index=symbol).drop(columns="Year end").astype(float)
    _, last_year, balance = inputs[symbol]
    for method in ["EV/EBITDA", "P/E"]:
        if numbers[method].count() < 3:
            continue
        values = []
        for point in [0.25, 0.5, 0.75]:
            at = numbers.quantile(point)
            values.append(implied_prices(last_year, balance, at["EV/EBITDA"], at["P/E"])[method])
        if all(pd.notna(v) and v > 0 for v in values):
            ranges[f"Peers' {method}"] = tuple(values)
    ranges["Past year's price"] = (year_prices.min(), None, year_prices.max())
    return ranges


def overall_view(price, dcf_value, peer_prices):
    """Combine the DCF and the peers into one plain-English view."""
    sides = {}
    if dcf_value is not None and dcf_value > 0:
        sides["DCF"] = dcf_value / price - 1
    if peer_prices:
        sides["Peers"] = sum(peer_prices.values()) / len(peer_prices) / price - 1
    if not sides:
        return "Not enough data", None, sides
    middle = sum(sides.values()) / len(sides)
    if max(sides.values()) > 0.15 and min(sides.values()) < -0.15:
        return "Mixed signals", middle, sides
    if middle > 0.2:
        return "Looks undervalued", middle, sides
    if middle < -0.2:
        return "Looks overvalued", middle, sides
    return "Around fair value", middle, sides
