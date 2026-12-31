import pandas as pd


def segment_revenue(segments, growths, terminal_growth, years=10):
    """Revenue by segment. Each growth rate fades evenly to the terminal rate."""
    table = pd.DataFrame(index=pd.RangeIndex(0, years + 1, name="Year"))
    for name, start in segments.items():
        path = [start]
        for year in range(1, years + 1):
            fade = (year - 1) / (years - 1)
            g = growths[name] + (terminal_growth - growths[name]) * fade
            path.append(path[-1] * (1 + g))
        table[name] = path
    return table


def forecast(revenue, margin, depreciation, capex, working_capital, tax):
    """Free cash flow by year, from total revenue where year 0 is the last result."""
    table = pd.DataFrame({"Growth": revenue.pct_change(), "Revenue": revenue})
    table["EBITDA"] = revenue * margin
    table["Tax"] = (table["EBITDA"] - revenue * depreciation) * tax
    table["Capex"] = revenue * capex
    table["Working capital"] = revenue.diff() * working_capital
    table["Free cash flow"] = (table["EBITDA"] - table["Tax"] - table["Capex"]
                               - table["Working capital"])
    return table.iloc[1:]


def value_per_share(table, wacc, terminal_growth, debt, cash, shares):
    """Discount the cash flows and return value per share and its parts."""
    fcf = table["Free cash flow"]
    years = len(fcf)
    today = sum(fcf[year] / (1 + wacc) ** year for year in fcf.index)
    terminal = fcf.iloc[-1] * (1 + terminal_growth) / (wacc - terminal_growth)
    terminal_today = terminal / (1 + wacc) ** years
    company = today + terminal_today
    return {
        "company": company,
        "terminal_share": terminal_today / company,
        "per_share": (company - debt + cash) / shares,
    }


def extra_growth_needed(value_at, price):
    """Growth to add to every segment so the value equals the market price."""
    low, high = -0.5, 1.0
    if not value_at(low) < price < value_at(high):
        return None
    for _ in range(50):
        middle = (low + high) / 2
        if value_at(middle) < price:
            low = middle
        else:
            high = middle
    return middle