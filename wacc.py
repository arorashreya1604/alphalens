import pandas as pd


def beta(stock, market):
    """How much the share moves when the Nifty moves 1%, from weekly returns."""
    both = pd.concat([stock, market], axis=1, keys=["stock", "market"]).dropna()
    weekly = both.resample("W-FRI").last().pct_change().dropna()
    return weekly["stock"].cov(weekly["market"]) / weekly["market"].var()


def cost_of_capital(raw_beta, risk_free, premium, market_cap, debt, debt_rate, tax):
    """Weighted return that shareholders and lenders require."""
    adjusted = raw_beta * 2 / 3 + 1 / 3
    equity_cost = risk_free + adjusted * premium
    equity_weight = market_cap / (market_cap + debt)
    debt_cost = debt_rate * (1 - tax)
    return {
        "beta": adjusted,
        "equity_cost": equity_cost,
        "equity_weight": equity_weight,
        "wacc": equity_weight * equity_cost + (1 - equity_weight) * debt_cost,
    }