import pandas as pd

def summarise(prices):
    """Turn a price series into return and risk numbers."""
    daily = prices.pct_change().dropna()
    years = (prices.index[-1] - prices.index[0]).days / 365.25
    drawdown = prices / prices.cummax() - 1
    return {
        "price": prices.iloc[-1],
        "cagr": (prices.iloc[-1] / prices.iloc[0]) ** (1 / years) - 1,
        "volatility": daily.std() * 252 ** 0.5,
        "max_drawdown": drawdown.min(),
    }


def add_ratios(table):
    """Add growth and margins to the yearly financials."""
    result = table.copy()
    dates = pd.Series(pd.to_datetime(table.index, format="%b %Y"), index=table.index)
    one_year_apart = dates.diff().dt.days.between(360, 370)
    growth = result["Revenue"] / result["Revenue"].shift(1) - 1
    result["Revenue growth"] = growth.where(one_year_apart)
    result["EBITDA margin"] = result["EBITDA"] / result["Revenue"]
    result["Net margin"] = result["Net profit"] / result["Revenue"]
    return result